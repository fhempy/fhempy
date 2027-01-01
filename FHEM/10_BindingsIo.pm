# $Id: 10_BindingsIo.pm 18283 2019-01-16 16:58:23Z fhempy $

package main;

use strict;
use warnings;

use Encode;
use B ();

use DevIo;
use CoProcess;

use JSON;
use Digest::MD5 qw(md5_hex);

# JSON codec in non-utf8 mode, same semantics as JSON::to_json/from_json:
# FHEM works with UTF-8 byte strings, they are passed through unchanged.
# Prefer the XS implementations, JSON::PP needs ~1ms per fhempy message.
our $json_backend;
our $json_codec;
BEGIN {
  foreach my $backend (qw(Cpanel::JSON::XS JSON::XS)) {
    if (eval "require $backend; 1") {
      $json_codec = $backend->new->allow_nonref;
      $json_backend = $backend;
      last;
    }
  }
  if (!defined($json_codec)) {
    $json_codec = JSON->new->allow_nonref;
    $json_backend = JSON->backend;
  }
}

# a string FHEM passes to fhempy as UTF-8 bytes. FHEM strings are UTF-8 bytes,
# but some are characters (attr global encoding unicode, JSON decoded by other
# modules, or bytes Perl upgraded when they were joined with such characters).
# Encoding such a string as a whole would encode its UTF-8 bytes a second time
# (an umlaut becomes two garbage characters), so runs of characters up to 0xFF
# which are valid UTF-8 stay bytes and everything else is encoded.
sub BindingsIo_toOctets($) {
  my ($str) = @_;
  return $str if (!utf8::is_utf8($str) && !$main::unicodeEncoding);
  my $out = "";
  foreach my $run ($str =~ m/([\x00-\xFF]+|[^\x00-\xFF]+)/g) {
    if ($run =~ m/[^\x00-\xFF]/) {
      $out .= Encode::encode("UTF-8", $run);
      next;
    }
    my $bytes = $run;
    utf8::downgrade($bytes);
    my $copy = $bytes;
    if ($bytes !~ m/[\x80-\xFF]/ || defined(eval { Encode::decode("UTF-8", $copy, Encode::FB_CROAK) })) {
      $out .= $bytes;
    } else {
      # Latin-1 characters
      $out .= Encode::encode("UTF-8", $run);
    }
  }
  return $out;
}

# copy of a message with all strings as UTF-8 bytes
sub BindingsIo_octetsData($);
sub BindingsIo_octetsData($) {
  my ($data) = @_;
  my $ref = ref($data);
  if ($ref eq "HASH") {
    return { map { BindingsIo_toOctets($_) => BindingsIo_octetsData($data->{$_}) } keys %$data };
  } elsif ($ref eq "ARRAY") {
    return [ map { BindingsIo_octetsData($_) } @$data ];
  } elsif ($ref eq "" && defined($data)) {
    # numbers stay numbers (a regex match would make them strings)
    return $data if (!(B::svref_2object(\$data)->FLAGS & B::SVp_POK));
    # also numbers which were written to the log or a string before, a new
    # string would get quotes in JSON (fhempy doesn't find awaitId "4")
    return $data if ($data !~ m/[^\x00-\x7F]/);
    return BindingsIo_toOctets($data);
  }
  return $data;
}

sub BindingsIo_encodeJson($) {
  my ($data) = @_;
  my $json = $json_codec->encode(BindingsIo_octetsData($data));
  # websocket text frames have to be valid UTF-8, invalid bytes from FHEM
  # (e.g. Latin-1 readings) would make fhempy close the connection
  my $octets = eval { Encode::encode("UTF-8", Encode::decode("UTF-8", $json)) };
  return $octets // Encode::encode("UTF-8", $json);
}

sub BindingsIo_decodeJson($) {
  my ($str) = @_;
  # FHEM expects UTF-8 bytes, characters with attr global encoding unicode
  $str = Encode::encode("UTF-8", $str) if utf8::is_utf8($str);
  $str = Encode::decode("UTF-8", $str) if ($main::unicodeEncoding);
  return $json_codec->decode($str);
}

use Time::HiRes qw(time);

our $init_done;
our $modules;
our ($readingFnAttributes, %defs);

my $timeouts = 0;
my $write_deep_recursion = 0;

# A peer that disappears without closing the connection (power loss, cable
# unplugged) is never noticed by TCP alone, so ping fhempy regularly and
# reconnect if nothing was received for a while.
my $keepalive_interval = 30;
my $keepalive_timeout = 90;
# After a function timeout the peer gets this long to answer a ping,
# otherwise the connection is closed. Meanwhile further commands only wait
# $suspect_timeout, so FHEM doesn't freeze. A busy fhempy (e.g. a Raspberry Pi
# under load right after the start) doesn't answer for many seconds, closing
# the connection then restarts fhempy and makes the load even worse.
my $alive_check_timeout = 30;
# within the startup phase after connecting, fhempy defines all devices
my $alive_check_startup_timeout = 90;
my $alive_check_startup_phase = 300;
# function timeout while an alive check is running
my $suspect_timeout = 500;
# FHEM and fhempy start at the same time (reboot, restart), the connection
# is refused until fhempy listens. Failed attempts within this time aren't
# errors and are logged on verbose 3, later ones on verbose 1.
my $connect_grace = 300;
# fhempy loads the module of a device after it answered Define. Meanwhile it
# answers "set ?" with an empty list, so FHEM doesn't need to ask (and wait
# for a busy fhempy) until the device sent its set list or this time passed.
my $loading_setlist_time = 120;
# fhempy sends the get list after it loaded the module of a device
my $loading_getlist_time = 120;
# The socket is non-blocking (DevIo takes it over from the non-blocking
# connect of HttpUtils). A big message (e.g. the device catalog, several
# 100 KB) doesn't fit into the socket buffer while fhempy is busy, syswrite
# then writes only a part of it. DevIo_SimpleWrite ignores that: the rest of
# the frame was missing and fhempy took everything FHEM sent afterwards as
# its payload, no reply or function reached fhempy anymore until a restart.
# BindingsIo_writeAll waits until everything is sent, at most this long.
my $write_timeout = 15;
# fhempy announces a restart (update, set restart, systemctl restart) with
# msgtype "stopping". Until the connection is back, functions aren't sent
# anymore: the peer undefines its devices and exits, a function would only
# wait into a timeout and log an error. The announcement is ignored after
# this time, a peer which doesn't exit keeps working.
my $stopping_max = 300;

# earlier defaults, also upgraded if .devStateIconDefault is missing: 1.3.0 of
# fhempy 2.x, set before the default was remembered, and 1.6.1 of fhempy 3.0.0
my %BindingsIo_knownDevStateIcons = map { $_ => 1 }
  ("574c39f1d7ab6776eeab79bb53d6e853", "24c01fb08357b280cc540c06bd38cc6e");

sub BindingsIo_Initialize {
  my ($hash) = @_;

  $hash->{parseParams} = 1;

  $hash->{DefFn}    = \&BindingsIo_Define;
  $hash->{UndefFn}  = \&BindingsIo_Undefine;
  $hash->{GetFn}    = \&BindingsIo_Get;
  $hash->{SetFn}    = \&BindingsIo_Set;
  $hash->{AttrFn}   = \&BindingsIo_Attr;
  $hash->{AttrList} = "autoUpdate:0,1 autoUpdateTime ".$readingFnAttributes;
  $hash->{NotifyFn}   = \&BindingsIo_Notify;

  $hash->{ReadFn}   = \&BindingsIo_Read;
  $hash->{ReadyFn}  = \&BindingsIo_Ready;
  $hash->{WriteFn}  = \&BindingsIo_Write;
  $hash->{FW_detailFn} = \&BindingsIo_detailFn;
  $hash->{FW_deviceOverview} = 1;

  $hash->{Clients} = "PythonModule:fhempy"; # NodeModule

  # attr <FHEMWEB> redirectTo fhempy_ha, see BindingsIo_haButton
  $main::data{FWEXT}{"/fhempy_ha"}{FUNC} = "BindingsIo_haButton";

  # an update of fhempy reloads this file without a restart of FHEM, so there
  # is no INITIALIZED for a new default devStateIcon
  InternalTimer(gettimeofday(), "BindingsIo_upgradeAllDevStateIcons", "BindingsIo_reloaded", 0) if ($init_done);

  return ;
}

sub
BindingsIo_upgradeAllDevStateIcons {
  foreach my $name (devspec2array("TYPE=BindingsIo")) {
    BindingsIo_upgradeDevStateIcon($defs{$name}) if ($defs{$name});
  }
}

sub BindingsIo_Define {
  my ( $hash, $a ) = @_;
 
  my $name = $hash->{NAME};
  Log3 $name, 3, q[BindingsIo v1.0.1];

  my $bindingType = $a->[3] // $a->[2];

  $hash->{args} = $a;
  # $hash->{argsh} = $h; // Todo: Delete other code references

  my $port = 0;
  my $localServer = 1;
  
  # Support legacy define via Python instead of fhempy statement
  $bindingType = ($bindingType eq q[Python]) ? q[fhempy] : $bindingType;

  if ($#{$a} == 3 && $bindingType eq q[fhempy])  {
    $hash->{DeviceName} = qq{ws:$a->[2]};
    $localServer = 0;
    $hash->{localBinding} = 0;
  } elsif ($#{$a} == 2 && ($bindingType eq q[fhempy]) )   {
    $hash->{DeviceName} = q[ws:127.0.0.1:15733];
    $hash->{localBinding} = 1;
  } elsif ($#{$a} < 2) {  
    return q[to few parameters given for define];
  } else {  
    return q[unsupported parameters given for define];
  }

  ( undef, $hash->{IP},$hash->{PORT} ) = split ':', $hash->{DeviceName};


  if ( $hash->{IP} !~ m/^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/ )
  {
     my $ip= gethostbyname($hash->{IP});
     if (defined $ip ) { $hash->{IP} =  inet_ntoa($ip) };
     Log3 $name, 3, qq[found IP $hash->{IP}];
  }
  my @BindingsIoDevices = devspec2array(qq[i:TYPE=BindingsIo:FILTER=i:IP=$hash->{IP}:FILTER=i:PORT=$hash->{PORT}]); 
  if ( IsDevice($BindingsIoDevices[1]) )  
  {
    Log3 $name, 5, qq[found hostname $BindingsIoDevices[0] defined];
    return qq[Device $BindingsIoDevices[0] with IP=$hash->{IP} is already defined and using the same port, aborting define];
  }
  
  
  $hash->{devioLoglevel} = 0;
  $hash->{nextOpenDelay} = 10;
  $hash->{BindingType} = $bindingType;
  # JSON::PP (pure Perl fallback of JSON) needs ~1ms to decode a fhempy message, JSON::XS a few us
  $hash->{JSON_BACKEND} = $json_backend;
  if ($hash->{JSON_BACKEND} =~ m/PP/) {
    Log3 $name, 2, qq[BindingsIo ($name): Neither Cpanel::JSON::XS nor JSON::XS is installed, fhempy messages are decoded much slower. Install it with: sudo apt install libcpanel-json-xs-perl (or libjson-xs-perl)];
  }
  $hash->{messages} = ();
  @{$hash->{messages}{0}} = ();
  $hash->{messages_count} = {};
  # send binary data via websocket
  $hash->{binary} = 1;

  if ($init_done && $localServer == 1) {
    my $foundServer = 0;

    # FHEM only knows modules which existed when it started, load the ones
    # a fresh installation (update without restart) just downloaded
    foreach my $module ($bindingType."Server", $bindingType) {
      CommandReload(undef, "10_$module") if (!$modules{$module} && -r "$attr{global}{modpath}/FHEM/10_$module.pm");
    }

    # use devspec2array to find existing fhempy server device
    my @fhempyDevices;
    @fhempyDevices = ::devspec2array(qq[i:TYPE=$bindingType(Binding|Server)]);
    $foundServer = ::IsDevice($fhempyDevices[0]);

    if ($foundServer == 0) 
    {
      CommandDefine(undef, $bindingType.'server_'.$hash->{PORT}.' '.$bindingType.qq[Server $port]);
      InternalTimer(gettimeofday()+3, 'BindingsIo_connectDev', $hash, 0);
    }
  } elsif ($init_done && $localServer == 0)  {
    InternalTimer(gettimeofday()+3, 'BindingsIo_connectDev', $hash, 0);
  }

  # show the installation progress until fhempy answers the first time
  if ($localServer == 1 && ReadingsVal($name, "version", "") eq "") {
    readingsSingleUpdate($hash, 'state', 'Installing fhempy...', 1);
    InternalTimer(gettimeofday()+2, 'BindingsIo_installing', $hash, 0);
  }

  # defaults only for a new device, the user may change or delete them later
  # (also with defmod/modify). While FHEM starts, Define runs before the attr
  # lines of fhem.cfg.
  if ($init_done && !defined($hash->{OLDDEF})) {
    CommandAttr(undef, qq[$name room fhempy]) if (AttrVal($name, q[room], q[]) eq q[]);
    CommandAttr(undef, qq[$name icon file_json-ld2]) if (AttrVal($name, q[icon], q[]) eq q[]);
    CommandAttr(undef, qq[$name group fhempy]) if (AttrVal($name, q[group], q[]) eq q[]);
    BindingsIo_setDefaultDevStateIcon($hash) if (AttrVal($name, q[devStateIcon], q[]) eq q[]);
  }

  return undef;
}

sub
BindingsIo_defaultDevStateIcon() {
  return '{ BindingsIo_stateHtml($name) }';
}

# Material Symbols (rounded), Apache License 2.0
my %BindingsIo_icons = (
  update  => "M469-327q-5-2-10-7L308-485q-9-9.27-8.5-21.64.5-12.36 9.11-21.36 9.39-9 21.89-9t21.5 9l98 99v-341q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v341l99-99q8.8-9 20.9-8.5 12.1.5 21.49 9.5 8.61 9 8.61 21.5t-9 21.5L501-334q-5 5-10.13 7-5.14 2-11 2-5.87 0-10.87-2ZM220-160q-24 0-42-18t-18-42v-113q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v113h520v-113q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v113q0 24-18 42t-42 18H220Z",
  restart => "M418-126q-111-21-184.5-109T160-439q0-71 30-134t85-107q8-6 19-5.5t19 8.5q10 10 9 23t-13 23q-42 35-65.5 85.5T220-439q0 94 58 163.5T425-186q11 2 18.5 11t7.5 20q0 14-10 22.5t-23 6.5Zm126 0q-13 2-23-6.5T511-155q0-11 7.5-20t18.5-11q90-20 147-89.5T741-439q0-109-75.5-184.5T481-699h-20l39 39q8 8 8 21t-8 21q-9 9-22 9t-21-9l-91-90q-5-5-7-10t-2-11q0-6 2-11t7-10l91-91q8-8 21-8t22 8q8 9 8 22t-8 21l-39 39h20q134 0 227 93.5T801-439q0 116-73 204T544-126Z",
  add     => "M450-450H230q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h220v-220q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v220h220q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H510v220q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63-8.5-8.62-8.5-21.37v-220Z",
  error   => "M503.5-289.48q9.5-9.48 9.5-23.5t-9.48-23.52q-9.48-9.5-23.5-9.5t-23.52 9.48q-9.5 9.48-9.5 23.5t9.48 23.52q9.48 9.5 23.5 9.5t23.52-9.48Zm1-152.15q8.5-8.62 8.5-21.37v-193q0-12.75-8.68-21.38-8.67-8.62-21.5-8.62-12.82 0-21.32 8.62-8.5 8.63-8.5 21.38v193q0 12.75 8.68 21.37 8.67 8.63 21.5 8.63 12.82 0 21.32-8.63ZM480.27-80q-82.74 0-155.5-31.5Q252-143 197.5-197.5t-86-127.34Q80-397.68 80-480.5t31.5-155.66Q143-709 197.5-763t127.34-85.5Q397.68-880 480.5-880t155.66 31.5Q709-817 763-763t85.5 127Q880-563 880-480.27q0 82.74-31.5 155.5Q817-252 763-197.68q-54 54.31-127 86Q563-80 480.27-80Zm.23-60Q622-140 721-239.5t99-241Q820-622 721.19-721T480-820q-141 0-240.5 98.81T140-480q0 141 99.5 240.5t241 99.5Zm-.5-340Z",
);

# Buttons in the style of Material Design 3. Fresh UI sets the colours (--md-*)
# and the font size, the values behind them are for the classic look.
# f18 colours links with !important and gives them a stroke, so the colours
# are set on the span inside of the link.
my $BindingsIo_css = <<'CSS';
.fhpy{display:inline-flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:2px;vertical-align:middle;line-height:20px;font-size:var(--fs-m,14px);white-space:nowrap}
.fhpy .fhpy-st{display:inline-flex;align-items:center;gap:8px;margin-right:4px;white-space:normal}
.fhpy .fhpy-dot{flex:none;width:8px;height:8px;border-radius:50%;background:var(--ok,#1f8a4c)}
.fhpy .fhpy-st.fhpy-bad{padding:4px 12px 4px 8px;border-radius:8px;font-weight:500;background:var(--md-error-container,#ffdad6);color:var(--md-on-error-container,#93000a)}
.fhpy a.fhpy-b{display:inline-flex;margin:0;font-size:var(--fs-m,14px);height:auto;border-radius:16px;text-decoration:none;cursor:pointer;-webkit-tap-highlight-color:transparent}
.fhpy a.fhpy-b>span{position:relative;font-size:var(--fs-m,14px);display:inline-flex;align-items:center;justify-content:center;gap:6px;box-sizing:border-box;min-width:32px;height:32px;border-radius:16px;font-weight:500;stroke:none;color:var(--md-on-surface-variant,currentColor)}
.fhpy a.fhpy-b>span:after{content:"";position:absolute;inset:-6px -2px}
.fhpy a.fhpy-b>span:before{content:"";position:absolute;inset:0;border-radius:inherit;background:currentColor;opacity:0;transition:opacity .15s}
.fhpy a.fhpy-b:hover>span:before{opacity:.08}
.fhpy a.fhpy-b:active>span:before{opacity:.14}
.fhpy a.fhpy-b:focus-visible{outline:2px solid var(--md-primary,#415f91);outline-offset:2px}
.fhpy a.fhpy-t>span,.fhpy a.fhpy-f>span{padding:0 12px 0 8px}
.fhpy a.fhpy-t>span{background:var(--md-secondary-container,#d6e3ff);color:var(--md-on-secondary-container,#284777)}
.fhpy a.fhpy-f{margin-left:4px}
.fhpy a.fhpy-f>span{background:var(--md-primary,#415f91);color:var(--md-on-primary,#fff)}
.fhpy .fhpy-i{display:block;flex:none;width:20px;height:20px;margin:0}
.fhpy .fhpy-f .fhpy-i,.fhpy .fhpy-t .fhpy-i{width:18px;height:18px}
.fhpy .fhpy-spin{fill:none;animation:fhpySpin 1.2s linear infinite}
@keyframes fhpySpin{to{transform:rotate(360deg)}}
.fhpy .fhpy-short,.fhth .fhth-dsi .fhpy-long{display:none}
.fhth .fhth-dsi .fhpy-short{display:inline}
@media (max-width:760px){.fhpy .fhpy-long{display:none}.fhpy .fhpy-short{display:inline}}
CSS
$BindingsIo_css =~ s/\n//g;

sub
BindingsIo_icon($) {
  my ($icon) = @_;
  return "<svg class=\"fhpy-i fhpy-spin\" viewBox=\"0 0 24 24\" fill=\"none\" aria-hidden=\"true\">"
    ."<circle cx=\"12\" cy=\"12\" r=\"9\" stroke=\"currentColor\" stroke-width=\"2.5\" stroke-linecap=\"round\" stroke-dasharray=\"40 57\"/></svg>"
    if ($icon eq "spin");
  return "<svg class=\"fhpy-i\" viewBox=\"0 -960 960 960\" fill=\"currentColor\" aria-hidden=\"true\"><path d=\"$BindingsIo_icons{$icon}\"/></svg>";
}

sub
BindingsIo_escapeHtml($) {
  my ($text) = @_;
  my %entity = ("&" => "&amp;", "<" => "&lt;", ">" => "&gt;", "\"" => "&quot;");
  $text =~ s/([&<>"])/$entity{$1}/g;
  return $text;
}

# the text in the language of FHEM
sub
BindingsIo_text($$) {
  my ($en, $de) = @_;
  return AttrVal("global", "language", "EN") eq "DE" ? $de : $en;
}

# class: "" icon only, "fhpy-t" tonal, "fhpy-f" filled
sub
BindingsIo_button($$$$$) {
  my ($class, $icon, $label, $title, $link) = @_;
  $title = BindingsIo_escapeHtml($title);
  return "<a class=\"fhpy-b $class\" $link title=\"$title\" aria-label=\"$title\"><span>".BindingsIo_icon($icon).$label."</span></a>";
}

# a narrow page and the lists of Fresh UI only show the short label
sub
BindingsIo_modulesButton() {
  return BindingsIo_button("fhpy-f", "add",
    "<span class=\"fhpy-long\">".BindingsIo_text("Install modules", "Module installieren")."</span>"
      ."<span class=\"fhpy-short\">".BindingsIo_text("Modules", "Module")."</span>",
    BindingsIo_text("Install fhempy modules: Matter, Zigbee2MQTT, Tuya, weather, cars...",
      "fhempy-Module installieren: Matter, Zigbee2MQTT, Tuya, Wetter, Autos..."),
    "href=\"#\" onclick=\"jQuery.getScript(FW_root+'/fhempy/modules.js',function(){fhempyModules()});return false;\"");
}

# the state of the device in FHEMWEB, called by the default devStateIcon
sub
BindingsIo_stateHtml($) {
  my ($name) = @_;
  my $state = ReadingsVal($name, "state", "disconnected");
  my $html = "<div class=\"fhpy\"><style>$BindingsIo_css</style>";

  if ($state =~ m/^Installing/) {
    my $failed = ($state =~ m/failed/);
    return $html."<span class=\"fhpy-st".($failed ? " fhpy-bad" : "")."\">".BindingsIo_icon($failed ? "error" : "spin")
      ."<span>".BindingsIo_escapeHtml($state)."</span></span></div>";
  }

  my $ver = ReadingsVal($name, "version", "-");
  my $available = ReadingsVal($name, "version_available", $ver);
  my $status = ReadingsVal($name, "update_status", "");
  my $updating = ($status =~ m/^(starting|installing)/);
  my $new = (!$updating && $available ne $ver);
  my $command = "href=\"".($main::FW_ME || "/fhem")."?cmd.dummy=set $name";

  if ($updating) {
    $html .= "<span class=\"fhpy-st\">".BindingsIo_escapeHtml($status)."</span>";
  } elsif ($state eq "disconnected") {
    $html .= "<span class=\"fhpy-st fhpy-bad\">".BindingsIo_icon("error")."<span>".BindingsIo_text("disconnected", "nicht verbunden")."</span></span>";
  } else {
    $html .= "<span class=\"fhpy-st\" title=\"".BindingsIo_text("connected", "verbunden")."\"><span class=\"fhpy-dot\"></span>"
      ."<span>".BindingsIo_escapeHtml($ver)."</span></span>";
  }

  # both commands need the connection
  if ($updating || $state ne "disconnected") {
    my $title = $updating ? $status
      : $new ? BindingsIo_text("Start update to $available", "Update auf $available starten")
      : BindingsIo_text("Update fhempy", "fhempy aktualisieren");
    $html .= BindingsIo_button($new ? "fhpy-t" : "", $updating ? "spin" : "update",
      $new ? "<span>".BindingsIo_escapeHtml($available)."</span>" : "", $title, "$command update&XHR=1\"");
    $html .= BindingsIo_button("", "restart", "", BindingsIo_text("Restart fhempy", "fhempy neu starten"), "$command restart&XHR=1\"");
  }
  $html .= BindingsIo_modulesButton() if (InternalVal($name, "localBinding", 0));
  return $html."</div>";
}

# "Add integration to my Home Assistant" buttons of web pages lead to
# my.home-assistant.io, which opens
# http://fhem:8083/_my_redirect/config_flow_start?domain=wled
# FHEMWEB doesn't know this path, with redirectTo it comes here. It opens the
# module installer, which only installs something if the user wants it.
# All other addresses go to the start page as without redirectTo.
sub
BindingsIo_haButton($) {
  my ($arg) = @_;
  my $to = $main::FW_ME;
  my ($io) = grep { InternalVal($_, "localBinding", 0) } devspec2array("TYPE=BindingsIo");
  if ($io && $arg =~ m{^/fhempy_ha/_my_redirect/([a-z_]+)/?(?:\?(.*))?$}) {
    my ($link, $query) = ($1, $2 // "");
    my $domain = $link =~ m/^(config_flow_start|integration|brand)$/
      && $query =~ m/(?:^|&)(?:domain|brand)=(\w+)/ ? $1 : "";
    # buttons of integrations for HACS
    if ($link =~ m/^(hacs|marketplace)_repository$/) {
      my ($owner) = $query =~ m/(?:^|&)owner=([\w-]+)/;
      my ($repo) = $query =~ m/(?:^|&)repository=([\w.-]+)/;
      $domain = "$owner/$repo" if ($owner && $repo);
    }
    $to .= "?detail=$io&fhempy_ha=$domain";
  }
  FW_redirect($to);
  return (undef, undef);
}

# "Install modules" button on the detail page of the local fhempy, the
# devStateIcon might be changed or deleted by the user
sub
BindingsIo_detailFn($$$$) {
  my ($FW_wname, $d, $room, $pageHash) = @_;
  return undef if ($pageHash || !InternalVal($d, "localBinding", 0));
  return "<div id=\"fhempyModulesButton\" style=\"margin:0 0 10px 0\"><div class=\"fhpy\"><style>$BindingsIo_css</style>".BindingsIo_modulesButton()."</div></div>"
    # from BindingsIo_haButton, only once: not again after a reload
    ."<script type=\"text/javascript\">(function(){var u=new URL(location.href),d=u.searchParams.get('fhempy_ha');"
    ."if(d===null)return;u.searchParams.delete('fhempy_ha');history.replaceState(history.state,'',u.href);"
    # not before FHEMWEB read its csrfToken, which it does when the page is ready
    ."jQuery(function(){jQuery.getScript(FW_root+'/fhempy/modules.js',function(){fhempyModules('',{ha:d})})});})();</script>";
}

# checksum of a devStateIcon, ignores whitespace and ;; from fhem.cfg
sub
BindingsIo_devStateIconChecksum($) {
  my ($val) = @_;
  $val =~ s/\s+//g;
  $val =~ s/;+/;/g;
  return md5_hex(encode_utf8($val));
}

sub
BindingsIo_setDefaultDevStateIcon($) {
  my ($hash) = @_;
  my $default = BindingsIo_defaultDevStateIcon();
  CommandAttr(undef, "$hash->{NAME} devStateIcon $default");
  # remember the default, so that only an unchanged default gets upgraded
  readingsSingleUpdate($hash, ".devStateIconDefault", BindingsIo_devStateIconChecksum($default), 0);
}

# upgrade the devStateIcon only if it is still the default set by fhempy,
# never touch a devStateIcon the user changed or deleted
sub
BindingsIo_upgradeDevStateIcon($) {
  my ($hash) = @_;
  my $val = AttrVal($hash->{NAME}, q[devStateIcon], q[]);
  return if ($val eq q[]);
  my $checksum = BindingsIo_devStateIconChecksum($val);
  return if ($checksum eq BindingsIo_devStateIconChecksum(BindingsIo_defaultDevStateIcon()));
  return if ($checksum ne ReadingsVal($hash->{NAME}, ".devStateIconDefault", "")
    && !$BindingsIo_knownDevStateIcons{$checksum});
  BindingsIo_setDefaultDevStateIcon($hash);
}

# Websocket frames (RFC 6455) are handled here instead of with Protocol::WebSocket,
# so fhempy doesn't need an extra Perl package from the system.
sub
BindingsIo_initFrame($) {
  my ($hash) = @_;
  $hash->{".wsBuffer"} = "";
  $hash->{".wsFragments"} = "";
  delete $hash->{".wsFragmentsOpcode"};
}

# returns a masked websocket frame (FHEM is the client) with the given opcode
sub
BindingsIo_wsFrame($$) {
  my ($opcode, $payload) = @_;
  my $len = length($payload);
  my $header = pack("C", 0x80 | $opcode);
  if ($len < 126) {
    $header .= pack("C", 0x80 | $len);
  } elsif ($len < 65536) {
    $header .= pack("Cn", 0x80 | 126, $len);
  } else {
    # 64 bit length as two 32 bit values, works with 32 bit Perl too
    $header .= pack("CNN", 0x80 | 127, int($len / 4294967296), $len % 4294967296);
  }
  my $mask = pack("C4", map { int(rand(256)) } 1..4);
  # xor of byte strings, much faster than per byte for big messages
  my $masked = $payload ^ substr($mask x (int($len / 4) + 1), 0, $len);
  return $header.$mask.$masked;
}

# Sends a websocket frame completely, see $write_timeout. Returns 1 if it
# was sent, otherwise the connection is closed: a partly sent frame would
# corrupt everything sent after it.
sub
BindingsIo_writeFrame($$$) {
  my ($hash, $opcode, $payload) = @_;
  return 0 if (!defined($hash->{TCPDev}));
  return BindingsIo_writeAll($hash, BindingsIo_wsFrame($opcode, $payload));
}

sub
BindingsIo_writeAll($$) {
  my ($hash, $data) = @_;
  my $sock = $hash->{TCPDev};
  return 0 if (!defined($sock));
  my $deadline = time + $write_timeout;
  my $error;
  while (length($data) > 0) {
    my $written = syswrite($sock, $data);
    if (defined($written)) {
      substr($data, 0, $written) = "";
      next;
    }
    if (!($!{EAGAIN} || $!{EWOULDBLOCK} || $!{EINTR})) {
      $error = "$!";
      last;
    }
    my $left = $deadline - time;
    if ($left <= 0) {
      $error = "not read for ${write_timeout}s";
      last;
    }
    my $win = "";
    vec($win, fileno($sock), 1) = 1;
    select(undef, $win, undef, $left > 1 ? 1 : $left);
  }
  return 1 if (!defined($error));
  Log3 $hash, 1, "BindingsIo ($hash->{NAME}): ERROR: couldn't send to $hash->{BindingType} ($error), closing connection";
  DevIo_Disconnected($hash);
  return 0;
}

# like DevIo_SimpleWrite of a websocket text message, but sent completely
# $msg: UTF-8 bytes of BindingsIo_encodeJson
sub
BindingsIo_SimpleWrite($$) {
  my ($hash, $msg) = @_;
  return BindingsIo_writeFrame($hash, 0x1, $msg);
}

# returns the next complete frame from the receive buffer as (opcode, payload)
# data frames are returned once all fragments arrived (opcode of the first fragment)
# returns an empty list if more data is needed
sub
BindingsIo_wsNextFrame($) {
  my ($hash) = @_;
  while (1) {
    my $buf = $hash->{".wsBuffer"};
    return () if (length($buf) < 2);
    my ($b0, $b1) = unpack("C2", $buf);
    my $fin = $b0 & 0x80;
    my $opcode = $b0 & 0x0F;
    my $masked = $b1 & 0x80;
    my $len = $b1 & 0x7F;
    my $pos = 2;
    if ($len == 126) {
      return () if (length($buf) < 4);
      $len = unpack("n", substr($buf, 2, 2));
      $pos = 4;
    } elsif ($len == 127) {
      return () if (length($buf) < 10);
      my ($hi, $lo) = unpack("NN", substr($buf, 2, 8));
      $len = $hi * 4294967296 + $lo;
      $pos = 10;
    }
    my @mask;
    if ($masked) {
      return () if (length($buf) < $pos + 4);
      @mask = unpack("C4", substr($buf, $pos, 4));
      $pos += 4;
    }
    return () if (length($buf) < $pos + $len);

    my $payload = substr($buf, $pos, $len);
    $hash->{".wsBuffer"} = substr($buf, $pos + $len);
    if ($masked) {
      my $i = 0;
      $payload = pack("C*", map { $_ ^ $mask[$i++ % 4] } unpack("C*", $payload));
    }

    # control frames (close, ping, pong) can come between fragments
    return ($opcode, $payload) if ($opcode >= 8);

    if ($opcode != 0) {
      $hash->{".wsFragmentsOpcode"} = $opcode;
      $hash->{".wsFragments"} = "";
    }
    $hash->{".wsFragments"} .= $payload;
    next if (!$fin);

    $opcode = delete $hash->{".wsFragmentsOpcode"} // 1;
    $payload = $hash->{".wsFragments"};
    $hash->{".wsFragments"} = "";
    return ($opcode, $payload);
  }
}

# shows the installation step reported by the fhempy server (reading install) as state
sub
BindingsIo_installing($) {
  my ($hash) = @_;
  my $name = $hash->{NAME};

  my @servers = devspec2array("TYPE=".$hash->{BindingType}."Server");
  my $server = IsDevice($servers[0]) ? $servers[0] : undef;

  if (ReadingsVal($name, "version", "") ne "") {
    # fhempy is running, the installation is done
    CommandDeleteReading(undef, "$server install") if (defined($server) && ReadingsVal($server, "install", "") ne "");
    if (ReadingsVal($name, "state", "") =~ m/^Installing/) {
      readingsSingleUpdate($hash, "state", DevIo_IsOpen($hash) ? "opened" : "disconnected", 1);
    }
    return undef;
  }

  my $step = defined($server) ? ReadingsVal($server, "install", "") : "";
  my $state = "Installing fhempy...";
  if ($step =~ m/^failed/) {
    $state = "Installing fhempy $step";
  } elsif ($step ne "") {
    $state = "Installing fhempy: $step";
  }
  readingsSingleUpdate($hash, "state", $state, 1) if (ReadingsVal($name, "state", "") ne $state);
  InternalTimer(gettimeofday()+2, "BindingsIo_installing", $hash, 0);
}

sub
BindingsIo_connectDev($) {
  my ($hash) = @_;
  BindingsIo_setIODevAttr($hash);
  DevIo_CloseDev($hash) if(DevIo_IsOpen($hash));
  $hash->{".connectStart"} //= time;
  # reopen 1: DevIo logs failed attempts of a first open on verbose 1
  # ("Can't connect"), BindingsIo_Callback logs them instead. Until the
  # connection is established DevIo logs "reappeared" on verbose 3.
  Log3 $hash->{NAME}, 3, "Opening $hash->{NAME} device $hash->{DeviceName}";
  $hash->{devioLoglevel} = 3;
  DevIo_OpenDev($hash, 1, "BindingsIo_doInit", "BindingsIo_Callback");
}

# verbose level of a failed connection attempt
sub
BindingsIo_connectErrorLevel($) {
  my ($hash) = @_;
  $hash->{".connectStart"} //= time;
  return (time - $hash->{".connectStart"}) < $connect_grace ? 3 : 1;
}

sub
BindingsIo_scheduleKeepAlive($) {
  my ($hash) = @_;
  RemoveInternalTimer($hash, 'BindingsIo_keepAlive');
  InternalTimer(gettimeofday()+$keepalive_interval, 'BindingsIo_keepAlive', $hash, 0);
}

sub
BindingsIo_keepAlive($) {
  my ($hash) = @_;

  return if ($hash->{STATE} eq "disconnected" || !DevIo_IsOpen($hash) || !defined($hash->{TCPDev}));

  my $silence = time - ($hash->{".lastReceived"} // $hash->{connecttime} // time);
  if ($silence > $keepalive_timeout) {
    Log3 $hash, 1, "BindingsIo ($hash->{NAME}): no data from ".$hash->{BindingType}." for ".int($silence)."s, closing connection";
    DevIo_Disconnected($hash);
    return;
  }

  # fhempy (websockets) answers with a pong, which updates .lastReceived
  BindingsIo_writeFrame($hash, 0x9, "fhem");
  BindingsIo_scheduleKeepAlive($hash);
}

sub
BindingsIo_checkAlive($) {
  my ($hash) = @_;

  return if (defined($hash->{".aliveCheckSent"}) || !defined($hash->{TCPDev}));
  $hash->{".aliveCheckSent"} = time;
  RemoveInternalTimer($hash, 'BindingsIo_aliveCheckTimeout');
  # fhempy (websockets) answers with a pong, which updates .lastReceived
  BindingsIo_writeFrame($hash, 0x9, "alive");
  InternalTimer(gettimeofday()+BindingsIo_aliveCheckSeconds($hash), 'BindingsIo_aliveCheckTimeout', $hash, 0);
}

sub
BindingsIo_aliveCheckSeconds($) {
  my ($hash) = @_;

  my $connected = time - ($hash->{connecttime} // 0);
  return $connected < $alive_check_startup_phase ? $alive_check_startup_timeout : $alive_check_timeout;
}

sub
BindingsIo_aliveCheckTimeout($) {
  my ($hash) = @_;

  my $sent = delete $hash->{".aliveCheckSent"};
  return if (!defined($sent) || $hash->{STATE} eq "disconnected" || !DevIo_IsOpen($hash));
  if (($hash->{".lastReceived"} // 0) < $sent) {
    Log3 $hash, 1, "BindingsIo ($hash->{NAME}): ".$hash->{BindingType}." didn't answer within ".int(time - $sent)."s, closing connection";
    DevIo_Disconnected($hash);
  }
}

# 1 while the peer announced a restart (msgtype stopping) and the
# connection isn't set up again
sub
BindingsIo_peerStopping($) {
  my ($hash) = @_;
  my $since = $hash->{".peerStopping"};
  return 0 if (!defined($since));
  return 1 if (time - $since < $stopping_max);
  delete $hash->{".peerStopping"};
  return 0;
}

# A busy peer right after its (re)start loads all modules and might not
# answer in time, the alive check closes the connection if it's really
# stuck. Only a timeout of a running peer is an error, and only the first
# of a series: the following ones wait for the same alive check.
sub
BindingsIo_timeoutLogLevel($) {
  my ($hash) = @_;
  return 3 if (defined($hash->{".aliveCheckSent"}));
  return 3 if (time - ($hash->{connecttime} // 0) < $alive_check_startup_phase);
  return 1;
}

sub
BindingsIo_setIODevAttr($) {
  my ($hash) = @_;

  my $fhempydev_str = BindingsIo_getIODevList($hash);

  foreach my $fhem_dev (sort keys %main::defs) {
    my $devhash = $main::defs{$fhem_dev};
    if(defined($devhash->{"FHEMPYTYPE"})) {
      my $attr_list = $devhash->{".AttrList"};
      next if (!defined($attr_list));
      # replace an IODev list set before, too
      $attr_list =~ s/(^| )IODev(:\S*)?( |$)/$1IODev:$fhempydev_str$3/;
      setDevAttrList($devhash->{NAME}, $attr_list);
    }
  }
}

sub
BindingsIo_getIODevList($) {
  my @fhempydev_list = ();
  foreach my $fhem_dev (sort keys %main::defs) {
    push(@fhempydev_list, $fhem_dev) if ($main::defs{$fhem_dev}->{TYPE} eq "BindingsIo");
  }
  my $fhempydev_str = join(",", @fhempydev_list);
  return $fhempydev_str;
}

sub
BindingsIo_doInit($) {
  my ($hash) = @_;

  $hash->{connecttime} = time;
  $hash->{".lastReceived"} = time;
  # the next connection loss starts a new grace time, DevIo logs it
  delete $hash->{".connectStart"};
  delete $hash->{devioLoglevel};
  $hash->{prev_error} = "";
  $hash->{messages} = ();
  @{$hash->{messages}{0}} = ();
  $hash->{messages_count} = {};
  $write_deep_recursion = 0;
  delete $hash->{".aliveCheckSent"};
  delete $hash->{".peerStopping"};
  delete $hash->{".updateVersionSupported"};
  delete $hash->{".installPeerSupported"};
  RemoveInternalTimer($hash, 'BindingsIo_aliveCheckTimeout');
  $hash->{".waitingIds"} = {};

  BindingsIo_initFrame($hash);
  BindingsIo_scheduleKeepAlive($hash);

  # request the version, fhempy sends it right after the connection setup
  # but HttpUtils drops data received together with the websocket handshake
  BindingsIo_Write($hash, $hash, "version", [], {});

  # initialize all devices (send Define)
  my $bindingType = uc($hash->{BindingType})."TYPE";
  foreach my $fhem_dev (sort keys %main::defs) {
    my $devhash = $main::defs{$fhem_dev};
    if(defined($devhash->{$bindingType}) && $devhash->{IODev}{NAME} eq $hash->{NAME}) {
      BindingsIo_Write($hash, $devhash, "InitDefine", $devhash->{args}, $devhash->{argsh});
    }
  }

  return undef;
}

sub
BindingsIo_Notify($)
{
  my ($hash, $dev) = @_;

  return "" if(IsDisabled($hash->{NAME})); # Return without any further action if the module is disabled

  my $devName = $dev->{NAME}; # Device that created the events

  my $events = deviceEvents($dev,1);
  return if( !$events );

  foreach my $event (@{$events}) {
    $event = "" if(!defined($event));

    if ($dev->{NAME} eq "global" && $event eq "INITIALIZED") {
      BindingsIo_upgradeDevStateIcon($hash);
      BindingsIo_scheduleAutoUpdate($hash);
      InternalTimer(gettimeofday()+5, "BindingsIo_connectDev", $hash, 0);
    } elsif ($dev->{NAME} eq "global" && $event eq "REREADCFG") {
      BindingsIo_upgradeDevStateIcon($hash);
      BindingsIo_scheduleAutoUpdate($hash);
    } elsif ($dev->{NAME} eq "global" && $event eq "UPDATE") {
      BindingsIo_Write($hash, $hash, "update", [], {});
      Log3 $hash, 1, "BindingsIo ($hash->{NAME}): ==> FHEMPY UPDATE STARTED...CHECK FHEMPY STATE FOR STATUS <==";
    } else {
      #BindingsIo_Write($hash, $dev, "event", [$event], {});
    }
  }

  return undef;
}

sub
BindingsIo_Callback($$) {
  my ($hash, $error) = @_;
  my $name = $hash->{NAME};
  if (!defined($hash->{prev_error})) {
    $hash->{prev_error} = "";
  }

  return if (!defined($error));
  my $level = BindingsIo_connectErrorLevel($hash);
  if ($level > 1) {
    Log3 $name, $level, "BindingsIo ($hash->{NAME}): $hash->{BindingType} not reachable yet, retrying: $error";
  } elsif ($hash->{prev_error} ne $error) {
    Log3 $name, 1, "BindingsIo ($hash->{NAME}): ERROR during connection setup: $error";
    $hash->{prev_error} = $error;
  }
}

sub
BindingsIo_Read($)
{
  my ($hash) = @_;
  my $name = $hash->{NAME};

  BindingsIo_readWebsocketMessage($hash, undef, 0);
  # commands left over after the 300ms limit must not wait for the next
  # websocket frame, which might only be the next ping
  BindingsIo_scheduleOtherResponses($hash);
}

sub
BindingsIo_Ready($)
{
  my ($hash) = @_;
  my $name = $hash->{NAME};

  # don't check STATE, BindingsIo_installing overwrites "disconnected" with
  # "Installing fhempy..." and the connection would never be retried
  return DevIo_OpenDev($hash, 1, "BindingsIo_doInit", "BindingsIo_Callback") if (!DevIo_IsOpen($hash));
}

# functions of 10_fhempy.pm which are events for fhempy: sent with their own
# msgtype, FHEM doesn't wait for a reply
our %BindingsIo_eventMsgtypes = map { $_ => 1 } qw(event events eventlist recorded);

sub
BindingsIo_Write($$$$$) {
  my ($hash, $devhash, $function, $a, $h) = @_;
  my $initrun = 0;
  my $waitforresponse = 1;

  if ($function eq "InitDefine") {
    $initrun = 1;
    $function = "Define";
    # sent for all devices after connect, fhempy answers Define before it
    # loads the module and doInit ignores the result, so don't block FHEM
    # with one roundtrip per device
    $waitforresponse = 0;
  } elsif ($function eq "Set") {
    if (@$a[1] eq "?" && defined($devhash) && DevIo_IsOpen($hash)) {
      return $devhash->{".set_default_response"} if (defined($devhash->{".set_default_response"}));
      # e.g. getAllSets of all devices (FHEMWEB, DOIF, dashboard) right after
      # the start: fhempy answers "" while it loads the module anyway
      return "" if (time - ($devhash->{".defineSent"} // 0) < $loading_setlist_time);
    }
  } elsif ($function eq "Get") {
    # getAllGets of all devices (FHEMWEB, catalogs of search, doif_editor)
    # was a roundtrip per fhempy device while FHEM waits
    if (defined(@$a[1]) && @$a[1] eq "?" && defined($devhash) && DevIo_IsOpen($hash)) {
      return $devhash->{".get_default_response"} if (defined($devhash->{".get_default_response"}));
      # fhempy loads the module right now and answers "" anyway, a busy
      # fhempy right after the start would block FHEM for every device
      return "" if (time - ($devhash->{".defineSent"} // 0) < $loading_getlist_time);
    }
  }
  if ($function eq "Define" && defined($devhash)) {
    # the module might be another one now, fhempy sends its get list again
    delete $devhash->{".get_default_response"};
    $devhash->{".defineSent"} = time;
  }

  # events (also the shared event record of timeline/habits, "recorded") are
  # sent without waiting for a reply
  my $isEvent = $BindingsIo_eventMsgtypes{$function} ? 1 : 0;

  if(!$isEvent && ($hash->{STATE} eq "disconnected" || !DevIo_IsOpen($hash))) {
    if ($init_done == 1 && $hash->{NAME} ne $devhash->{NAME}) {
      readingsSingleUpdate($devhash, "state", $hash->{BindingType}." server offline", 1);

      if (($devhash->{".AttrList"} // ".*") eq ".*" && defined(&fhempy_setBaseAttrList)) {
        fhempy_setBaseAttrList($devhash);
      }
      # without a message notify, DOIF and at think the command worked,
      # the set/get list of FHEMWEB (?) and attributes still work as before
      if (($function eq "Set" || $function eq "Get") && defined(@$a[1]) && @$a[1] ne "?") {
        Log3 $hash, 3, "BindingsIo ($hash->{NAME}): $devhash->{NAME} $function @$a[1] not executed, $hash->{BindingType} server offline";
        return $hash->{BindingType}." server offline, command not executed";
      }
    }
    return undef;
  }

  if (!$isEvent
      && $function ne "update" && $function ne "restart" && $function ne "version"
      && $function ne "checkUpdate" && $function ne "installPeer"
      && BindingsIo_peerStopping($hash)) {
    # the peer restarts and doesn't define devices anymore, don't wait for it
    if ($function eq "Set" || $function eq "Get") {
      my $arg = @$a[1];
      return "" if (!defined($arg) || $arg eq "?");
      Log3 $hash, 4, "BindingsIo ($hash->{NAME}): $devhash->{NAME} $function $arg not executed, $hash->{BindingType} is restarting";
      return $hash->{BindingType}." is restarting, command not executed";
    }
    return undef;
  }

  # FHEM is blocked while waiting, keep this short. fhempy answers Define
  # before it loads the module, so a long timeout isn't needed after connect.
  my $py_timeout = 3000;
  if ($function eq "Define" or $init_done == 0 or $initrun == 1) {
    # defmod runs Undefine of the old instance before fhempy answers
    $py_timeout = 30000;
  }
  if (defined($hash->{".aliveCheckSent"})) {
    # the peer didn't answer the last function, don't freeze FHEM again
    $py_timeout = $suspect_timeout;
  }

  my $waitingForId = int(rand()*100000000);
  my $bindingType = uc($hash->{BindingType})."TYPE";

  my %msg = (
    "id" => $waitingForId,
    "msgtype" => "function",
    "NAME" => $devhash->{NAME},
    "function" => $function,
    "args" => $a,
    "argsh" => $h,
    "defargs" => $devhash->{args},
    "defargsh" => $devhash->{argsh},
    # fhempy stops blocking other devices after this time (ms)
    "timeout" => $py_timeout
  );
  $msg{$bindingType} =  $devhash->{$bindingType};
  # keep this for one year (written on 11.10.2021)
  if ($bindingType eq "FHEMPYTYPE") {
    $msg{PYTHONTYPE} = $devhash->{$bindingType};
  }

  if ($function eq "update") {
    $msg{"msgtype"} = "update";
    $waitforresponse = 0;
  } elsif ($function eq "checkUpdate") {
    $msg{"msgtype"} = "checkUpdate";
    $waitforresponse = 0;
  } elsif ($function eq "restart") {
    $msg{"msgtype"} = "restart";
    $waitforresponse = 0;
  } elsif ($isEvent) {
    $msg{"msgtype"} = $function;
    $waitforresponse = 0;
  } elsif ($function eq "version") {
    $msg{"msgtype"} = "version";
    $waitforresponse = 0;
  } elsif ($function eq "installPeer") {
    $msg{"msgtype"} = "installPeer";
    $waitforresponse = 0;
  }

  my $utf8msg = BindingsIo_encodeJson(\%msg);
  # installPeer contains the password of the peer
  Log3 $hash, 4, "BindingsIo ($hash->{NAME}): <<< WS: ".($function eq "installPeer" ? "installPeer" : $utf8msg);
  if (length $utf8msg > 0) {
    BindingsIo_SimpleWrite($hash, $utf8msg);
    if ($waitforresponse == 0) {
      return undef;
    }
  }
  # replies nobody waits for (anymore) are dropped in storeMessage
  $hash->{".waitingIds"}{$waitingForId} = 1;

  $write_deep_recursion = $write_deep_recursion + 1;
  Log3 $hash, 4, "BindingsIo ($hash->{NAME}): $write_deep_recursion - start ".$hash->{BindingType}."Function: ".$devhash->{NAME}." => $function ($waitingForId)";

  my $returnval = "";
  my $t1 = time * 1000;
  while (1) {
    if (not defined(DevIo_IsOpen($hash))) {
      # expected if the peer announced its restart
      Log3 $hash, (BindingsIo_peerStopping($hash) ? 4 : 1), "BindingsIo ($hash->{NAME}): WARNING: Connection closed while waiting for function to finish ($msg{NAME} $msg{function}, id: $waitingForId)";
      last;
    }
    if (BindingsIo_peerStopping($hash)) {
      # announced while waiting, the peer doesn't answer anymore
      Log3 $hash, 4, "BindingsIo ($hash->{NAME}): $msg{NAME} $msg{function} not finished, $hash->{BindingType} is restarting (id: $waitingForId)";
      last;
    }
    my $t2 = time * 1000;
    if (($t2 - $t1) > $py_timeout) {
      $timeouts = $timeouts + 1;
      # one line (the doctor shows every error line on its own), args and
      # defargs might contain credentials
      my $level = BindingsIo_timeoutLogLevel($hash);
      Log3 $hash, $level, "BindingsIo ($hash->{NAME}): ".($level == 1 ? "ERROR: " : "")."Timeout while waiting for function to finish ($msg{NAME} $msg{function}, id: $waitingForId)";
      BindingsIo_checkAlive($hash);
      last;
    }
    
    # don't wait in select longer than the remaining timeout
    my $wait = ($py_timeout - ($t2 - $t1)) / 1000;
    $wait = 1 if ($wait > 1);
    $returnval = BindingsIo_readWebsocketMessage($hash, $devhash, $waitingForId, $wait);
    if ($returnval ne "empty" && $returnval ne "continue") {
      $timeouts = 0;
      last;
    } else {
      $returnval = "";
    }
  }
  delete $hash->{".waitingIds"}{$waitingForId};
  if (defined($hash->{messages}{$devhash->{NAME}})) {
    # a reply which arrived after the timeout
    delete $hash->{messages}{$devhash->{NAME}}{$waitingForId};
  }
  Log3 $hash, 4, "BindingsIo ($hash->{NAME}): $write_deep_recursion - end ".$hash->{BindingType}."Function: ".$devhash->{NAME}." => $function ($waitingForId) - result: ".$returnval;

  if ($returnval eq "" || $returnval eq "continue") {
    $returnval = undef;
  }

  # do not wait for others to finish within function reply
  if ($write_deep_recursion == 1) {
    BindingsIo_scheduleOtherResponses($hash);
  }

  $write_deep_recursion = $write_deep_recursion - 1;
  
  return $returnval;
}

sub
BindingsIo_handleOtherResponses($) {
  my ($hash) = @_;

  delete $hash->{".otherResponsesPending"};
  BindingsIo_checkResponse($hash, undef, 0);

  # check if there are still commands on the queue
  BindingsIo_scheduleOtherResponses($hash);
}

sub
BindingsIo_scheduleOtherResponses($) {
  my ($hash) = @_;

  return if (!defined($hash->{messages}{0}) || @{$hash->{messages}{0}} == 0);
  # one pending timer is enough, don't postpone it
  return if ($hash->{".otherResponsesPending"});
  $hash->{".otherResponsesPending"} = 1;
  InternalTimer(gettimeofday()+0.01, 'BindingsIo_handleOtherResponses', $hash, 0);
}

sub
BindingsIo_Undefine($$)
{
  my ($hash, $name) = @_;

  RemoveInternalTimer($hash);
  DevIo_CloseDev($hash);

  return undef;
}

sub
BindingsIo_Get($$$)
{
  my ($hash, $a, $h) = @_;

  return undef;
}

sub
BindingsIo_Set($$$)
{
  my ($hash, $a, $h) = @_;
  my $cmd = @$a[1];
  my $supported = $hash->{".updateVersionSupported"};
  my $versions = $supported ? ($hash->{helper}{version_options} // "") : "";
  my $list = "update:latest".($versions ne "" ? ",$versions" : "")." checkUpdate:noArg restart:noArg defaultDevStateIcon:noArg";
  # peers are installed from the fhempy running next to FHEM
  my $installPeer = $hash->{localBinding} && $hash->{".installPeerSupported"};
  $list .= " installPeer" if ($installPeer);

  if ($cmd eq 'update') {
    return "Usage: set $hash->{NAME} update [latest|version]" if (@$a > 3 || keys %$h);
    my @args = @$a > 2 && $a->[2] ne "latest" ? ($a->[2]) : ();
    return "The connected fhempy version does not support version selection; update fhempy first."
      if (@args && !$supported);
    # immediate feedback in FHEMWEB, fhempy reports the progress afterwards
    readingsSingleUpdate($hash, "update_status", "starting", 1);
    return BindingsIo_Write($hash, $hash, "update", \@args, {});
  } elsif ($cmd eq 'checkUpdate') {
    return "Usage: set $hash->{NAME} checkUpdate" if (@$a != 2 || keys %$h);
    return "The connected fhempy version does not support checkUpdate; update fhempy first."
      if (!$supported);
    return BindingsIo_Write($hash, $hash, "checkUpdate", [], {});
  } elsif ($cmd eq 'restart') {
    return BindingsIo_Write($hash, $hash, "restart", [], {});
  } elsif ($cmd eq 'defaultDevStateIcon') {
    BindingsIo_setDefaultDevStateIcon($hash);
    return undef;
  } elsif ($cmd eq 'installPeer' && $installPeer) {
    my @args = @$a[2..$#$a];
    return "Usage: set $hash->{NAME} installPeer <host> <user> <password>"
      if (keys %$h || !(@args == 3 || (@args == 2 && $args[0] =~ m/@/)));
    readingsSingleUpdate($hash, "peer_install", "$args[0]: starting", 1);
    return BindingsIo_Write($hash, $hash, "installPeer", \@args, {});
  }

  return "Unknown argument $cmd, choose one of $list";
}

sub
BindingsIo_Attr($$$)
{
  my ($cmd, $name, $attrName, $attrVal) = @_;

  if ($attrName eq "autoUpdateTime" && $cmd eq "set") {
    return "autoUpdateTime must be HH:MM, e.g. 03:00"
      if ($attrVal !~ /^([01]?\d|2[0-3]):[0-5]\d$/);
  }
  if ($attrName eq "autoUpdate" || $attrName eq "autoUpdateTime") {
    # the attribute is set after this function
    InternalTimer(gettimeofday(), "BindingsIo_scheduleAutoUpdate", $defs{$name}, 0) if ($init_done);
  }

  return undef;
}

# next time of the autoUpdate window (attribute autoUpdateTime, default 03:00)
sub BindingsIo_nextAutoUpdateTime {
  my ($hash, $now) = @_;
  my ($hour, $min) = split(/:/, AttrVal($hash->{NAME}, "autoUpdateTime", "03:00"));
  my @lt = localtime($now);
  # on days with a daylight saving change the window might be one hour off
  my $target = $now - ($lt[2] * 3600 + $lt[1] * 60 + $lt[0]) + $hour * 3600 + $min * 60;
  $target += 86400 if ($target <= $now);
  return $target;
}

sub BindingsIo_scheduleAutoUpdate {
  my ($hash) = @_;
  RemoveInternalTimer($hash, "BindingsIo_autoUpdate");
  return if (!AttrVal($hash->{NAME}, "autoUpdate", 0));
  InternalTimer(BindingsIo_nextAutoUpdateTime($hash, time()), "BindingsIo_autoUpdate", $hash, 0);
}

# install a newer fhempy release automatically (attribute autoUpdate)
sub BindingsIo_autoUpdate {
  my ($hash) = @_;
  my $name = $hash->{NAME};

  return if (!AttrVal($name, "autoUpdate", 0));
  # run again tomorrow, fhempy checks for new versions every twelve hours
  BindingsIo_scheduleAutoUpdate($hash);
  return if (!$hash->{".updateVersionSupported"});
  my $available = ReadingsVal($name, "version_available", "");
  return if ($available eq "" || $available eq ReadingsVal($name, "version", ""));
  return if (ReadingsVal($name, "update_status", "") =~ /^(starting|installing)/);
  # every version is tried only once, a failing update must not restart fhempy again and again
  return if (ReadingsVal($name, ".autoUpdateVersion", "") eq $available);
  readingsSingleUpdate($hash, ".autoUpdateVersion", $available, 0);

  Log3 $hash, 3, "BindingsIo ($name): autoUpdate installs fhempy $available";
  readingsSingleUpdate($hash, "update_status", "starting", 1);
  return BindingsIo_Write($hash, $hash, "update", [$available], {});
}

sub
BindingsIo_DelayedShutdownFn($)
{
  my ($hash) = @_;

  DevIo_CloseDev($hash);

  return undef;
}

sub
BindingsIo_Shutdown($)
{
  my ($hash) = @_;

  DevIo_CloseDev($hash);

  return undef;
}

sub BindingsIo_storeMessage($$) {
  my ($hash, $response) = @_;
  Log3 $hash, 5, "BindingsIo_storeMessage: ".$response;

  my $json = eval { BindingsIo_decodeJson($response) };
  if ($@ || ref($json) ne "HASH") {
    Log3 $hash, 1, "BindingsIo ($hash->{NAME}): ERROR JSON: " . ($@ || "no JSON object");
    Log3 $hash, 1, "BindingsIo ($hash->{NAME}): received JSON was: " . $response;
    return "error";
  }

  if (($json->{msgtype} // "") eq "stopping") {
    # handled right away, BindingsIo_Write might wait for a reply right now
    $hash->{".peerStopping"} = time;
    Log3 $hash, 3, "BindingsIo ($hash->{NAME}): $hash->{BindingType} is restarting, functions aren't sent until it's connected again";
    return undef;
  }

  if (defined($json->{id})) {
    # messages from functions, only keep replies BindingsIo_Write waits for
    if (!$hash->{".waitingIds"}{$json->{id}}) {
      Log3 $hash, 5, "BindingsIo ($hash->{NAME}): nobody waits for reply $json->{id}";
      return undef;
    }
    $hash->{messages}{$json->{NAME}}{$json->{id}} = $json;
  } else {
    # messages without hash NAME
    push (@{$hash->{messages}{0}}, $json);
    if (defined($json->{NAME})) {
      $hash->{messages_count}{$json->{NAME}}++;
    }
  }
  return undef;
}

sub BindingsIo_checkResponseByAllNames($) {
  my ($hash) = @_;

  Log3 $hash, 5, "BindingsIo_checkResponseByAllNames size ".@{$hash->{messages}{0}};
  # run maximum 50ms, the rest is handled by a timer after FHEM has served
  # other devices, so a burst of commands doesn't freeze FHEM
  my $start_time = time * 1000;
  while (my $msg = shift @{$hash->{messages}{0}}) {
    if (defined($msg->{NAME}) && defined($hash->{messages_count}{$msg->{NAME}})) {
      $hash->{messages_count}{$msg->{NAME}}--;
      delete $hash->{messages_count}{$msg->{NAME}} if ($hash->{messages_count}{$msg->{NAME}} <= 0);
    }
    BindingsIo_processCommand($hash, $msg);
    if ((time * 1000 - $start_time) > 50) {
      return;
    }
  }
  $hash->{messages_count} = {} if (@{$hash->{messages}{0}} == 0);
  Log3 $hash, 5, "BindingsIo_checkResponseByAllNames size ".@{$hash->{messages}{0}};
}

sub BindingsIo_checkResponseByName($$) {
  my ($hash, $devhash) = @_;
  
  return if (!defined($devhash) || !defined($devhash->{NAME}));
  my $devname = $devhash->{NAME};
  return if (!$hash->{messages_count}{$devname});

  my @temp = ();
  while (my $msg = shift @{$hash->{messages}{0}}) {
    # e.g. version messages have no NAME
    if (defined($msg->{NAME}) && $msg->{NAME} eq $devname) {
      $hash->{messages_count}{$devname}--;
      BindingsIo_processCommand($hash, $msg);
      # processCommand can trigger notifies which call BindingsIo again,
      # the nested call may already have processed or reset the counter
      if (!$hash->{messages_count}{$devname} || $hash->{messages_count}{$devname} <= 0) {
        delete $hash->{messages_count}{$devname};
        last;
      }
    } else {
      push @temp, $msg;
    }
  }
  if (@temp) {
    unshift @{$hash->{messages}{0}}, @temp;
  }
  $hash->{messages_count} = {} if (@{$hash->{messages}{0}} == 0);
}

sub BindingsIo_checkResponse($$$) {
  # check if waitingForId is in the hash
  # if it is not in the hash, check if there is a message with the same NAME
  # hash strcuture:
  #   messages
  #     NAME
  #       ID
  # TODO CHECK STRUCTURE AGAIN, KEEP ORDER AS RECEIVED FOR ALL MSGS
  #   messages[0] for all other messages like version, hash_update
  my ($hash, $devhash, $waitingForId) = @_;

  if ($waitingForId != 0) {
    # check if there is a message with this id
    if (defined($hash->{messages}{$devhash->{NAME}}) && defined($hash->{messages}{$devhash->{NAME}}{$waitingForId})) {
      my $json = $hash->{messages}{$devhash->{NAME}}{$waitingForId};
      delete $hash->{messages}{$devhash->{NAME}}{$waitingForId};
      if ($json->{error}) {
        return $json->{error};
      }
      foreach my $key (keys %$json) {
        next if ($key eq "msgtype" or $key eq "finished" or $key eq "ws" or $key eq "returnval" or $key 
          eq "function" or $key eq "defargs" or $key eq "defargsh" or $key eq "args" or $key eq "argsh" or $key eq "id");
        $devhash->{$key} = $json->{$key};
      }
      return $json->{returnval};
    }
    BindingsIo_checkResponseByName($hash, $devhash);
  } else {
    BindingsIo_checkResponseByAllNames($hash);
  }
  
  return "continue";
}

sub BindingsIo_processCommand($$) {
  my ($hash, $json) = @_;

  if (!defined($json)) {
    Log3 $hash, 3, "BindingsIo($hash->{NAME}): ERROR processCommand got empty message to process";
    return;
  }

  if ($json->{msgtype} eq "update_hash") {
    my $devname = $json->{NAME};
    my $devhash = $defs{$devname};
    foreach my $key (keys %$json) {
      next if ($key eq "msgtype" or $key eq "update_hash" or $key eq "ws" or $key eq "returnval" or $key 
        eq "function" or $key eq "defargs" or $key eq "defargsh" or $key eq "args" or $key eq "argsh" or $key eq "id");
      $devhash->{$key} = $json->{$key};
    }
  } elsif ($json->{msgtype} eq "version") {
    if (exists $json->{version}) {
      $hash->{".updateVersionSupported"} = $json->{update_version_supported} // 0;
      $hash->{".installPeerSupported"} = $json->{install_peer_supported} // 0;
      if ($hash->{".updateVersionSupported"} && (!exists $hash->{helper}{version_options}
          || ReadingsVal($hash->{NAME}, "version", "") ne $json->{version})) {
        $hash->{helper}{version_options} = $json->{version};
      }
    }
    if (exists $json->{version_options}) {
      $hash->{helper}{version_options} = $json->{version_options};
    }
    # a new connection means no update is running (anymore)
    if (exists $json->{version} && ReadingsVal($hash->{NAME}, "update_status", "") =~ /^(starting|installing)/) {
      readingsSingleUpdate($hash, "update_status", "finished, fhempy ".$json->{version}." running", 1);
    }
    # leftover of the release party in fhempy 1.0.x - 2.3.0
    readingsDelete($hash, "release_party") if (exists $hash->{READINGS}{release_party});
    foreach my $key (keys %$json) {
      if ($key eq "msgtype" || $key eq "update_version_supported" || $key eq "version_options") {
        next;
      }
      readingsSingleUpdate($hash, $key, $json->{$key}, 1);
    }
    BindingsIo_installing($hash) if ($hash->{localBinding});
  } elsif ($json->{msgtype} eq "set_update") {
    my $devname = $json->{NAME};
    my $devhash = $defs{$devname};
    $devhash->{".set_default_response"} = $json->{set_default_response};
  } elsif ($json->{msgtype} eq "get_update") {
    my $devhash = $defs{$json->{NAME} // ""};
    $devhash->{".get_default_response"} = $json->{get_default_response} if (defined($devhash));
  } elsif ($json->{msgtype} eq "command") {
    my $ret = 0;
    my %res;
    my $structured = ref($json->{readings}) eq "ARRAY";
    my $op = $json->{op};
    my $command = defined($op) ? "op $op" : $structured ? "readings update" : $json->{command} // "";
    # set proper IODev list for easier handling
    if (!$structured && !defined($op) && $command =~ /^setDevAttrList/) {
        my $liststr = BindingsIo_getIODevList($hash);
        $json->{command} =~ s/IODev/IODev:$liststr/;
        $command = $json->{command};
    }
    local $SIG{__WARN__} = sub {
        my $message = shift;
        Log3 $hash, 1, "BindingsIo ($hash->{NAME}): ".$message." => COMMAND: ".$command;
        foreach my $key (keys %$json) {
          Log3 $hash, 1, "BindingsIo ($hash->{NAME}):    ".$key." = ".($json->{$key} // "");
        }
    };
    # readings updates of protocol 3 come without awaitId, fhempy doesn't
    # wait for their reply
    my $noreply = $json->{noreply};
    my $awaitId = $json->{awaitId} // 0;
    Log3 $hash, 4, "BindingsIo($hash->{NAME}): processCommand ($awaitId): ".$command;
    # set commands of fhempy devices are attributed to them (habits)
    local $main::BindingsIo_commandFrom = $json->{NAME};
    if (defined($op)) {
      # typed operation, its arguments are data
      $ret = eval { BindingsIo_op($hash, $json) };
    } elsif ($structured) {
      # no Perl code to compile, eval of a string costs most of the time
      $ret = eval { BindingsIo_readings($json) };
    } else {
      # Perl code: only modules which have no operation for it
      $ret = eval $json->{command};
    }
    # a new number for the reply: JSON::XS encodes a number which was part of a
    # string before (log line above) as string, fhempy then misses the reply
    if ($@) {
      Log3 $hash, 1, "BindingsIo ($hash->{NAME}): ERROR failed (".$command."): ".$@;
      %res = (
        awaitId => int($awaitId),
        error => 1,
        errorText => $@,
        result => $ret
      );
    } else {
      %res = (
        awaitId => int($awaitId),
        error => 0,
        result => $ret
      );
    }
    return if ($noreply);
    my $utf8msg = BindingsIo_encodeJson(\%res);
    Log3 $hash, 4, "BindingsIo ($hash->{NAME}): <<< WS: ".$utf8msg;
    if (length $utf8msg > 0) {
      BindingsIo_SimpleWrite($hash, $utf8msg);
    }
  }
}

# readings update of fhempy without Perl code: NAME, trigger and
# readings => [[reading, value, changed (undef: default), ifchanged], ...]
# fhempy checks with defined(&BindingsIo_readings) if it may send these
sub BindingsIo_readings($) {
  my ($json) = @_;
  my $devhash = $defs{$json->{NAME} // ""};
  return undef if (!defined($devhash));
  readingsBeginUpdate($devhash);
  foreach my $entry (@{$json->{readings}}) {
    next if (ref($entry) ne "ARRAY");
    my ($reading, $value, $changed, $ifchanged) = @$entry;
    next if (!defined($reading) || $reading eq "");
    $value //= "";
    if ($ifchanged) {
      readingsBulkUpdateIfChanged($devhash, $reading, $value);
    } elsif (defined($changed)) {
      readingsBulkUpdate($devhash, $reading, $value, $changed);
    } else {
      readingsBulkUpdate($devhash, $reading, $value);
    }
  }
  return readingsEndUpdate($devhash, $json->{trigger} ? 1 : 0);
}

# Protocol of the structured commands fhempy may send instead of Perl code:
# 1 = readings lists (BindingsIo_readings), 2 = operations ("op" + "args"),
# 3 = readings lists with "noreply" (no reply, fhempy doesn't wait for it).
# fhempy asks for it once after connecting.
sub BindingsIo_protocol() {
  return 3;
}

sub BindingsIo_attrList($$) {
  my ($hash, $list) = @_;
  # same IODev list as for Perl setDevAttrList commands of fhempy
  my $iodevs = BindingsIo_getIODevList($hash);
  $list =~ s/IODev/IODev:$iodevs/;
  return $list." ".$readingFnAttributes;
}

sub BindingsIo_findDevice($) {
  my ($args) = @_;
  foreach my $fhem_dev (sort keys %main::defs) {
    my $d = $main::defs{$fhem_dev};
    next if (!defined($d->{$args->{typeinternal} // ""})
      || $d->{$args->{typeinternal}} ne ($args->{typevalue} // ""));
    next if (!defined($d->{$args->{internal} // ""})
      || $d->{$args->{internal}} ne ($args->{value} // ""));
    return $d->{NAME};
  }
  return 0;
}

sub BindingsIo_runJavascript($) {
  my ($args) = @_;
  return "" if (!defined(&FW_directNotify));
  foreach my $fw (devspec2array("TYPE=FHEMWEB:FILTER=TEMPORARY!=1")) {
    if (defined($args->{detail}) && $args->{detail} ne "") {
      FW_directNotify("FILTER=".$args->{detail}, "#FHEMWEB:$fw", $args->{js} // "", "");
    } else {
      FW_directNotify("#FHEMWEB:$fw", $args->{js} // "", "");
    }
  }
  return "";
}

sub BindingsIo_fhempyCall($@) {
  my ($fn, @args) = @_;
  # 10_fhempy.pm might be older than this module
  return "old" if (!defined(&{"main::$fn"}));
  no strict 'refs';
  return &{"main::$fn"}(@args) // "ok";
}

# Operations of fhempy, all values are data and never compiled as Perl code:
# op => sub($hash, $args, $json), the return value is the result of the command
my %BindingsIo_ops = (
  readings_val => sub { ReadingsVal($_[1]->{name}, $_[1]->{reading}, $_[1]->{default}) },
  attr_val => sub { AttrVal($_[1]->{name}, $_[1]->{attr}, $_[1]->{default}) },
  internal_val => sub { InternalVal($_[1]->{name}, $_[1]->{internal}, $_[1]->{default}) },
  init_done => sub { $init_done },
  unique_id => sub { getUniqueId() },
  device_info => sub {
    my ($hash, $args) = @_;
    my $name = $args->{name} // "";
    if (defined($args->{dev_attr_list})) {
      setDevAttrList($name, BindingsIo_attrList($hash, $args->{dev_attr_list}));
    }
    my %attr;
    foreach my $attr (keys %{$args->{attrs} // {}}) {
      $attr{$attr} = AttrVal($name, $attr, $args->{attrs}{$attr});
    }
    return {init_done => $init_done, attr => \%attr};
  },
  set_dev_attr_list => sub {
    setDevAttrList($_[1]->{name}, BindingsIo_attrList($_[0], $_[1]->{list} // ""))
  },
  add_dev_attr_list => sub { addToDevAttrList($_[1]->{name}, $_[1]->{list}) },
  attr => sub { CommandAttr(undef, $_[1]->{def}) },
  delete_attr => sub { CommandDeleteAttr(undef, $_[1]->{def}) },
  delete_reading => sub { CommandDeleteReading(undef, $_[1]->{def}) },
  define => sub { CommandDefine(undef, $_[1]->{def}) },
  list => sub { CommandList(undef, $_[1]->{def}) },
  find_device => sub { BindingsIo_findDevice($_[1]) },
  run_javascript => sub { BindingsIo_runJavascript($_[1]) },
  event_devices => sub {
    BindingsIo_fhempyCall("fhempy_setEventDevices", $_[2]->{NAME}, $_[1]->{devspec} // "")
  },
  event_filter => sub {
    BindingsIo_fhempyCall("fhempy_setEventFilter", $_[2]->{NAME}, $_[1]->{regexp} // "")
  },
  set_recorder => sub {
    BindingsIo_fhempyCall("fhempy_setSetRecorder", $_[2]->{NAME}, $_[1]->{enable} ? 1 : 0)
  },
  event_recorder => sub {
    BindingsIo_fhempyCall("fhempy_setEventRecorder", $_[2]->{NAME},
      $_[1]->{enable} ? 1 : 0, $_[1]->{skip} // "")
  },
);

sub BindingsIo_op($$) {
  my ($hash, $json) = @_;
  my $fn = $BindingsIo_ops{$json->{op}};
  die "unknown operation $json->{op}\n" if (!defined($fn));
  my $args = ref($json->{args}) eq "HASH" ? $json->{args} : {};
  return $fn->($hash, $args, $json);
}

# will be removed from DevIo, therefore it's copied here
sub BindingsIo_SimpleReadWithTimeout($$) {
  my ($hash, $timeout) = @_;

  if (!defined($hash->{FD})) {
    # connection closed
    return "connectionclosed";
  }
  my $rin = "";
  vec($rin, $hash->{FD}, 1) = 1;
  my $nfound = select($rin, undef, undef, $timeout);
  if ($nfound > 0) {
    delete $hash->{WEBSOCKET};
    my $buf = DevIo_SimpleRead($hash);
    $hash->{WEBSOCKET} = 1;
    if (!defined($buf)) {
      # connection closed
      return "connectionclosed";
    } else {
      $hash->{".lastReceived"} = time;
      # the peer is alive, a pending alive check has been answered
      delete $hash->{".aliveCheckSent"};
      return $buf;
    }
  }
  return undef;
}

sub BindingsIo_readWebsocketMessage {
  my ($hash, $devhash, $waitingForId, $wait) = @_;
  my $ret = "";

  # read message from websocket
  my $response = BindingsIo_SimpleReadWithTimeout($hash, $wait // 1);

  if (defined($response) && $response eq "connectionclosed") {
    # handle connection closed
    Log3 $hash, 5, "BindingsIo ($hash->{NAME}): DevIo_SimpleRead WithTimeout - connection seems to be closed";
    return "Websocket connection closed unexpected";
  }

  if (defined($response) && $response ne "") {
    $hash->{".wsBuffer"} .= $response;
    while (my ($opcode, $r) = BindingsIo_wsNextFrame($hash)) {
      if ($opcode == 0xA) {
        # answer to our keepalive ping, receiving it is all we need
        next;
      } elsif ($opcode == 0x9) {
        BindingsIo_writeFrame($hash, 0xA, $r);
      } elsif ($opcode == 0x8) {
        Log3 $hash, 3, "BindingsIo ($hash->{NAME}): ".$hash->{BindingType}." closed the connection";
        BindingsIo_writeFrame($hash, 0x8, substr($r, 0, 2));
        DevIo_Disconnected($hash);
        return "Websocket connection closed unexpected";
      } elsif ($r eq "") {
        next;
      } else {
        Log3 $hash, 4, "BindingsIo ($hash->{NAME}): >>> WS: ".$r;
        BindingsIo_storeMessage($hash, $r);
      }
    }
  }

  $ret = BindingsIo_checkResponse($hash, $devhash, $waitingForId);
  if ($ret ne "continue") {
    return $ret;
  }
  
  Log3 $hash, 5, "BindingsIo ($hash->{NAME}): Waiting for id ".$waitingForId;
  
  return "continue";
}

1;

=pod
=item summary    BindingsIo provides language neutral module interface
=item summary_DE BindingsIo stellt eine sprachneutrale Modulschnittstelle zur Verfuegung
=begin html

<a id="BindingsIo"></a>
<h3>BindingsIo</h3>
<ul>
  BindingsIo is used to provide language neutral module interface.<br><br>

  <a id="BindingsIo-define"></a>
  <b>Define</b>
  <ul>
  define pybinding BindingsIo fhempy
  </ul>

  <br>

  <a id="BindingsIo-set"></a>
  <b>Set</b>
  <ul>
    <a id="BindingsIo-set-checkUpdate"></a>
    <li><code>checkUpdate</code><br>
      check PyPI (The Python Package Index) now without installing anything.<br>
      Checks also run on connection to FHEM and every twelve hours.<br>
      The reading <code>update_check</code> reports checking, ok or the error;
      its timestamp shows when the last check finished.<br>
      Failed checks preserve the last result.
    </li>

    <br>

    <a id="BindingsIo-set-update"></a>
    <li><code>update [latest|version]</code><br>
      install the newest available package when no version or <code>latest</code>
      is given. The installer resolves this afresh, independently of the last check.<br>
      An explicit version (for example <code>2.1.4</code>) installs only that version,
      with no fallback to a newer one. The installed version is also allowed.<br>
      Older versions are never offered in the dropdown, but can be requested explicitly at
      the command line.<br>
      The reading <code>update_status</code> reports progress and installation errors.
      While the update runs, the default devStateIcon shows the progress.<br>
      fhempy restarts after a successful installation.<br>
      fhempy installs the FHEM modules (10_BindingsIo.pm, 10_fhempy.pm, ...) of the new version
      and reloads them in FHEM, FHEM update and shutdown restart are not needed.
      The files are taken from the GitHub release of the version, also when fhempy runs on
      another host. A failure is reported in <code>update_status</code>.
    </li>

    <br>

    <a id="BindingsIo-set-installPeer"></a>
    <li><code>installPeer &lt;host&gt; &lt;user&gt; &lt;password&gt;</code><br>
      install fhempy on another computer (peer) via SSH, e.g. a Raspberry Pi close to your
      Bluetooth devices. Only available on the local fhempy (fhempy_local).<br>
      The peer needs SSH enabled (Raspberry Pi Imager settings) and a user with sudo rights.
      host is the host name (e.g. <code>raspberrypi.local</code>) or the IP address.<br>
      fhempy installs the system packages for the Bluetooth modules, Python, fhempy and a
      systemd service on the peer and creates <code>fhempy_peer_&lt;IP&gt;</code> afterwards.
      The reading <code>peer_install</code> shows the progress.<br>
      The SSH host key of the peer is trusted on first use and checked on later
      installations (.fhempy/peer_installer/known_hosts).<br>
      The password is used for this installation only, it's neither stored nor logged by
      fhempy (FHEM itself logs every command with global verbose 5).
    </li>

    <br>

    <a id="BindingsIo-set-defaultDevStateIcon"></a>
    <li><code>defaultDevStateIcon</code><br>
      reset the devStateIcon attribute to the fhempy default.<br>
      On the local fhempy the default shows the button <b>+ Install modules</b>, it opens a
      window with all fhempy modules. <i>Set up</i> asks for the parameters a module needs
      and defines the device. The same button is shown on the detail page of the local fhempy
      device.<br>
      The default is set once when the device is created and updated together with fhempy
      as long as it is unchanged. A changed or deleted devStateIcon stays as it is.
    </li>

    <br>

    <a id="BindingsIo-set-restart"></a>
    <li><code>restart</code><br>
      restart fhempy
    </li>
  </ul>

  <br>

  <a id="BindingsIo-attr"></a>
  <b>Attributes</b>
  <ul>
    <a id="BindingsIo-attr-autoUpdate"></a>
    <li><code>autoUpdate 0|1</code><br>
      1 installs a newer fhempy release automatically, including the FHEM modules,
      once a day at <code>autoUpdateTime</code>. fhempy checks for updates on connection
      to FHEM and every twelve hours and restarts after the installation.
      Every version is tried only once. Default: 0
    </li>
    <a id="BindingsIo-attr-autoUpdateTime"></a>
    <li><code>autoUpdateTime HH:MM</code><br>
      time of day for <code>autoUpdate</code>, choose a time when a short fhempy restart
      doesn't matter. Default: 03:00
    </li>
  </ul>

  <br>

  The update dropdown offers the installed version
  and newer stable PyPI releases compatible with the running Python version.<br>
  Withdrawn releases are excluded. Refresh the detail page after a check to see
  the new choices. Custom pip/uv indexes still apply to installation.

</ul><br>

=end html
=cut
