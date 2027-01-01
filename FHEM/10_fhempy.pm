
# $Id: 10_fhempy.pm 18283 2019-01-16 16:58:23Z fhempy $

package main;

use strict;
use warnings;

use JSON;
use Scalar::Util ();
use Time::HiRes qw(time clock_gettime CLOCK_PROCESS_CPUTIME_ID);

use Color;

our $init_done;
# device name -> BindingsIo while fhempy_defineOn defines the device
our %fhempy_newIODev;


sub
fhempy_Initialize($)
{
  my ($hash) = @_;

  $hash->{parseParams} = 1;

  $hash->{DefFn}    = 'fhempy_Define';
  $hash->{UndefFn}  = 'fhempy_Undefine';
  $hash->{DeleteFn} = 'fhempy_Delete';
  $hash->{GetFn}    = 'fhempy_Get';
  $hash->{SetFn}    = 'fhempy_Set';
  $hash->{AttrFn}   = 'fhempy_Attr';
  $hash->{RenameFn} = 'fhempy_Rename';
  $hash->{NotifyFn} = 'fhempy_Notify';
  $hash->{AttrList} = 'IODev disable:0,1 '.$readingFnAttributes;
  $hash->{FW_detailFn} = "fhempy_detailFn";
  $hash->{FW_summaryFn} = "fhempy_summaryFn";
  $hash->{FW_deviceOverview} = 1;

  return undef;
}

sub
fhempy_Define($$$)
{
  my ($hash, $a, $h) = @_;
  # FHEM restores DEF after a rejected modify. Keep its matching metadata too.
  my @definition_keys = qw(
    args argsh FHEMPYTYPE PYTHONTYPE .AttrList IODev NOTIFYDEV disableNotifyFn
  );
  my %previous = map { exists($hash->{$_}) ? ($_ => $hash->{$_}) : () }
    @definition_keys;
  $hash->{args} = $a;
  $hash->{argsh} = $h;
  $hash->{FHEMPYTYPE} = @$a[2];

  # keep this for 1 year to avoid upgrade issues (written on 11.10.2021)
  $hash->{PYTHONTYPE} = @$a[2];

  setDevAttrList($hash->{NAME}, ".*");
  # only modules which call fhempy_setEventDevices get events
  setDisableNotifyFn($hash, 1);
  
  # check if BindingsIo exists
  if ($init_done) {
    my $foundServer = 0;
    my @fhempyDevices = ::devspec2array(qq[i:TYPE=BindingsIo]);
    $foundServer = ::IsDevice($fhempyDevices[0]);

    if ($foundServer == 0) {
      return "Before you use fhempy please define BindingsIo once:\ndefine fhempy_local BindingsIo fhempy";
    }
  }

  Log3 $hash, 3, "fhempy v1.0.0 (".$hash->{FHEMPYTYPE}.": ".$hash->{NAME}.")";

  AssignIoPort($hash, fhempy_defaultIODev($hash));

  my $ret = IOWrite($hash, $hash, "Define", $a, $h);
  if (defined($ret) && $ret ne "") {
    # Waiting for the reply may have rebuilt FHEM's notification cache.
    setDisableNotifyFn($hash, $previous{disableNotifyFn} // 0);
    for my $key (@definition_keys) {
      if (exists($previous{$key})) {
        $hash->{$key} = $previous{$key};
      } else {
        delete $hash->{$key};
      }
    }
  }
  return $ret;
}

# IODev for a new device: the attribute, the IODev a modified device already
# uses or the BindingsIo of the fhempy server running on this FHEM host.
# Without any of them AssignIoPort picks the last defined BindingsIo.
sub
fhempy_defaultIODev($)
{
  my ($hash) = @_;
  my $name = $hash->{NAME};

  my $attrIo = AttrVal($name, "IODev", "");
  return $attrIo if ($attrIo ne "");
  return $fhempy_newIODev{$name} if (defined($fhempy_newIODev{$name}));

  my $currentIo = ref($hash->{IODev}) eq "HASH" ? $hash->{IODev}{NAME} : undef;
  return $currentIo if (defined($currentIo) && defined($defs{$currentIo}));

  my @local = grep { $defs{$_}{TYPE} eq "BindingsIo" && $defs{$_}{localBinding} }
    sort keys %defs;
  return "fhempy_local" if (grep { $_ eq "fhempy_local" } @local);
  return $local[0] if (@local);
  return "fhempy_local" if (defined($defs{fhempy_local}));
  return undef;
}

# Defines a device directly on the given BindingsIo (peer). With define and a
# later attr IODev the module would be installed and started on the local
# fhempy first. $def: like the arguments of define, "<name> fhempy <module> ..."
# Used by the module installer (www/fhempy/modules.js)
sub
fhempy_defineOn($$)
{
  my ($io, $def) = @_;

  if (!defined($defs{$io}) || $defs{$io}{TYPE} ne "BindingsIo") {
    return "$io is not a BindingsIo device, use one of: ".fhempy_IODevList();
  }
  my ($name) = split(" ", $def);
  local $fhempy_newIODev{$name} = $io;
  my $ret = CommandDefine(undef, $def);
  return $ret if ($ret);
  return CommandAttr(undef, "$name IODev $io");
}

sub
fhempy_IODevList()
{
  return join(",", sort grep { $defs{$_}{TYPE} eq "BindingsIo" } keys %defs);
}

# Attributes offered as long as fhempy didn't send the module's attributes,
# e.g. the server is offline or the module failed to load
sub
fhempy_setBaseAttrList($)
{
  my ($hash) = @_;
  setDevAttrList($hash->{NAME}, "IODev:".fhempy_IODevList()." disable:0,1 ".$readingFnAttributes);
}

# after attr IODev: start the device on the new fhempy server
sub
fhempy_changedIODev($)
{
  my ($hash) = @_;
  my $name = $hash->{NAME};
  return if (!defined($defs{$name}) || $defs{$name} != $hash);

  if (AttrVal($name, "IODev", "") eq "") {
    delete $hash->{IODev};
    AssignIoPort($hash, fhempy_defaultIODev($hash));
  }
  return if (!defined($hash->{IODev}) || IsDisabled($name));
  IOWrite($hash, $hash, "Define", $hash->{args}, $hash->{argsh});
}

sub
fhempy_Undefine($$)
{
  my ($hash, $name) = @_;

  RemoveInternalTimer($hash, "fhempy_sendRecordedEvents");
  IOWrite($hash, $hash, "Undefine", [], {});

  return undef;
}

# delete (not a restart or defmod): the Python module removes the data it
# keeps for the device, a new device with the same name starts fresh
sub
fhempy_Delete($$)
{
  my ($hash, $name) = @_;

  IOWrite($hash, $hash, "Delete", [], {}) if (defined($hash->{IODev}));

  return undef;
}

sub
fhempy_Get($$$)
{
  my ($hash, $a, $h) = @_;

  return IOWrite($hash, $hash, "Get", $a, $h);
}

sub
fhempy_Set($$$)
{
  my ($hash, $a, $h) = @_;

  return IOWrite($hash, $hash, "Set", $a, $h);
}

sub
fhempy_Attr($$$)
{
  my ($cmd, $name, $attrName, $attrVal) = @_;

  if ($attrName eq "IODev") {
    my $hash = $defs{$name};
    # devices are defined on their fhempy server after it connected
    return undef if (!$init_done);
    if ($cmd eq "set" && (!defined($defs{$attrVal}) || $defs{$attrVal}{TYPE} ne "BindingsIo")) {
      return "$attrVal is not a BindingsIo device, use one of: ".fhempy_IODevList();
    }
    # fhempy_defineOn: the device runs there already
    return undef if ($cmd eq "set" && ($fhempy_newIODev{$name} // "") eq $attrVal);
    my $ret = IOWrite($hash, $hash, "Undefine", [], {});
    return $ret if (defined($ret) && $ret ne "");
    InternalTimer(gettimeofday(), "fhempy_changedIODev", $hash, 0);
    return undef;
  }

  return IOWrite($defs{$name}, $defs{$name}, "Attr", [$cmd, $name, $attrName, $attrVal], {});
}

sub
fhempy_Rename($$$)
{
  my ($oldname, $newname) = @_;

  return IOWrite($defs{$oldname}, $defs{$oldname}, "Rename", [$oldname, $newname], {});
}

# Called by Python modules (e.g. matter_bridge) to receive the events of
# other FHEM devices. $devspec is a comma separated list of device names,
# an empty $devspec stops the events.
sub
fhempy_setEventDevices($$)
{
  my ($name, $devspec) = @_;
  my $hash = $defs{$name};
  return "Unknown device $name" if (!defined($hash));

  if (!defined($devspec) || $devspec eq "") {
    setDisableNotifyFn($hash, 1);
    return undef;
  }
  if ($hash->{".eventStats"}) {
    # the doctor counts the events of all devices: only what is sent changes
    $hash->{".eventStatsNotifyDev"} = $devspec;
    $hash->{".eventStatsForward"} = { map { $_ => 1 } devspec2array($devspec) };
    return undef;
  }
  setDisableNotifyFn($hash, 0);
  setNotifyDev($hash, $devspec);
  return undef;
}

# Called by Python modules after fhempy_setEventDevices: only events matching
# the regexp $filter ("device:reading: value") are sent, collected for a short
# time and only the newest value of each device:reading. This keeps FHEM free
# from sending every event of frequently changing readings (e.g. power).
# An empty $filter sends every event at once again.
sub
fhempy_setEventFilter($$)
{
  my ($name, $filter) = @_;
  my $hash = $defs{$name};
  return "Unknown device $name" if (!defined($hash));

  RemoveInternalTimer($hash, "fhempy_sendFilteredEvents");
  delete $hash->{".filterTimer"};
  delete $hash->{".filteredEvents"};
  if (!defined($filter) || $filter eq "") {
    delete $hash->{".eventFilter"};
    return undef;
  }
  my $re = eval { qr/$filter/ };
  return "Invalid regexp $filter: $@" if (!defined($re));
  $hash->{".eventFilter"} = $re;
  return undef;
}

sub
fhempy_filterEvents($$$)
{
  my ($hash, $dev, $events) = @_;
  my $devName = $dev->{NAME};
  my $re = $hash->{".eventFilter"};
  my $queue = $hash->{".filteredEvents"} //= { order => [], events => {} };
  foreach my $event (@{$events}) {
    next if (!defined($event) || "$devName:$event" !~ $re);
    my ($reading) = split(/: /, $event, 2);
    my $key = "$devName:$reading";
    push(@{$queue->{order}}, $key) if (!exists($queue->{events}{$key}));
    $queue->{events}{$key} = [$devName, $event];
  }
  if (@{$queue->{order}} && !$hash->{".filterTimer"}) {
    $hash->{".filterTimer"} = 1;
    InternalTimer(gettimeofday() + 0.3, "fhempy_sendFilteredEvents", $hash, 0);
  }
  return undef;
}

sub
fhempy_sendFilteredEvents($)
{
  my ($hash) = @_;
  delete $hash->{".filterTimer"};
  my $queue = delete $hash->{".filteredEvents"};
  return undef if (!defined($queue) || !@{$queue->{order}});

  my $iohash = $hash->{IODev};
  return undef if (!defined($iohash) || !DevIo_IsOpen($iohash));
  my @events = map { $queue->{events}{$_} } @{$queue->{order}};
  IOWrite($hash, $hash, "eventlist", [\@events], {});
  return undef;
}

# Called by Python modules (e.g. timeline) to receive the events of all FHEM
# devices. They are collected and sent once per second as one message, events
# matching $skip ("device:reading: value") are only counted per device.
# $enable 0 stops the events.
sub
fhempy_setEventRecorder($$;$)
{
  my ($name, $enable, $skip) = @_;
  my $hash = $defs{$name};
  return "Unknown device $name" if (!defined($hash));

  my $skipRe;
  if ($enable && defined($skip) && $skip ne "") {
    $skipRe = eval { qr/$skip/ };
    return "Invalid regexp $skip: $@" if (!defined($skipRe));
  }
  my $shared = fhempy_sharedRecord($hash);
  delete $shared->{recorders}{$name};
  delete $shared->{skipped}{$name};
  if (!$enable) {
    delete $hash->{".eventRecorder"};
    delete $hash->{".eventSkip"};
    setDisableNotifyFn($hash, 1);
    fhempy_dropSharedRecord($hash) if (!%{$shared->{recorders}} && !%{$shared->{sets}});
    return undef;
  }

  $hash->{".eventRecorder"} = 1;
  $hash->{".eventSkip"} = $skipRe;
  $shared->{recorders}{$name} = 1;
  # without NOTIFYDEV FHEM calls NotifyFn for the events of all devices
  setNotifyDev($hash, undef);
  setDisableNotifyFn($hash, 0);
  return undef;
}

# Events recorded for all recorder devices (timeline, habits) of one fhempy
# connection: each event is stored, encoded and sent once, with the names of
# the recorders which skip it. Kept in the BindingsIo device.
#   recorders => {name => 1}, events => [[time, device, event, skippedBy?]],
#   skipped => {recorder => {device => count}}, sets => {recorder => [...]},
#   seen => {device => trigger}
sub
fhempy_sharedRecord($)
{
  my ($hash) = @_;
  my $io = $hash->{IODev};
  # without IODev (not defined yet) a record of the device itself
  my $owner = defined($io) ? $io : $hash;
  return $owner->{".sharedRecord"} //=
    { recorders => {}, events => [], skipped => {}, sets => {}, seen => {} };
}

sub
fhempy_dropSharedRecord($)
{
  my ($hash) = @_;
  my $owner = $hash->{IODev} // $hash;
  RemoveInternalTimer($owner, "fhempy_sendSharedRecord");
  delete $owner->{".sharedRecord"};
  delete $owner->{".sharedRecordTimer"};
  return undef;
}

sub
fhempy_recordEvents($$$)
{
  my ($hash, $dev, $events) = @_;
  my $devName = $dev->{NAME};
  my $shared = fhempy_sharedRecord($hash);
  # FHEM calls the NotifyFn of every recorder for one trigger: the first
  # one records the events for all of them
  my $trigger = "$dev:" . ($dev->{eventCount} // "$dev->{CHANGED}");
  return undef if (($shared->{seen}{$devName} // "") eq $trigger);
  $shared->{seen}{$devName} = $trigger;

  my @recorders = grep { $_ ne $devName && $defs{$_} && $defs{$_}{".eventRecorder"} }
                  sort keys %{$shared->{recorders}};
  return undef if (!@recorders);
  my $queue = $shared->{events};
  my $now = sprintf("%.3f", time());
  foreach my $event (@{$events}) {
    next if (!defined($event));
    my @skippedBy;
    foreach my $r (@recorders) {
      my $skipRe = $defs{$r}{".eventSkip"};
      push(@skippedBy, $r) if (defined($skipRe) && "$devName:$event" =~ $skipRe);
    }
    if (@skippedBy == @recorders || @{$queue} >= 10000) {
      $shared->{skipped}{$_}{$devName}++ foreach (@recorders);
      next;
    }
    $shared->{skipped}{$_}{$devName}++ foreach (@skippedBy);
    push(@{$queue}, @skippedBy ? [$now, $devName, $event, join(",", @skippedBy)]
                               : [$now, $devName, $event]);
  }
  fhempy_scheduleSharedRecord($hash);
  return undef;
}

sub
fhempy_scheduleSharedRecord($;$)
{
  my ($hash, $delay) = @_;
  my $owner = $hash->{IODev} // $hash;
  return undef if ($owner->{".sharedRecordTimer"});
  $owner->{".sharedRecordTimer"} = 1;
  InternalTimer(gettimeofday() + ($delay // 1), "fhempy_sendSharedRecord", $owner, 0);
  return undef;
}

# events per message, encoding thousands of events at once (e.g. many MQTT
# messages after a restart of zigbee2mqtt) blocked FHEM for >250ms on a Pi
my $fhempy_recordChunk = 500;

# kept for callers of older versions: sends the record of the connection
sub
fhempy_sendRecordedEvents($)
{
  my ($hash) = @_;
  return fhempy_sendSharedRecord($hash->{IODev} // $hash);
}

sub
fhempy_sendSharedRecord($)
{
  my ($owner) = @_;
  delete $owner->{".sharedRecordTimer"};
  my $shared = $owner->{".sharedRecord"};
  return undef if (!$shared);
  my $events = $shared->{events};
  my $skipped = $shared->{skipped};
  my $sets = $shared->{sets};
  return undef if (!@{$events} && !%{$skipped} && !%{$sets});

  # one of the recorders sends the message (IOWrite needs a device)
  my ($sender) = grep { $defs{$_} } sort(keys %{$shared->{recorders}}, keys %{$sets});
  if (!defined($sender)) {
    @{$events} = ();
    %{$skipped} = ();
    %{$sets} = ();
    return undef;
  }
  my $hash = $defs{$sender};
  my $iohash = $hash->{IODev};
  # fhempy is offline, the events are lost
  if (!defined($iohash) || !DevIo_IsOpen($iohash)) {
    @{$events} = ();
    %{$skipped} = ();
    %{$sets} = ();
    return undef;
  }
  my @chunk = splice(@{$events}, 0, $fhempy_recordChunk);
  $shared->{skipped} = {};
  $shared->{sets} = {};
  my @names = grep { $defs{$_} } sort keys %{$shared->{recorders}};
  # the rest follows right after FHEM handled other devices meanwhile
  fhempy_scheduleSharedRecord($hash, 0) if (@{$events});
  IOWrite($hash, $hash, "recorded", [\@chunk, $skipped, $sets, \@names], {});
  return undef;
}

# --- set recorder (habits): who issued a set command ---
# FHEM calls DoSet for every set command, also for set commands of modules
# which call CommandSet or DoSet directly. CommandSet stores the client
# (FHEMWEB, telnet, ...) in $hash->{CL}, DOIF, notify, at and other modules
# send their commands without a client.
our %fhempy_setRecorders;
our $fhempy_origDoSet;
# set by BindingsIo while it runs a command of a fhempy device
our $BindingsIo_commandFrom;

sub
fhempy_hookDoSet()
{
  return if ($fhempy_origDoSet);
  $fhempy_origDoSet = \&main::DoSet;
  no warnings 'redefine';
  # by name, a reload of this module changes the hook as well
  *main::DoSet = sub(@) { return fhempy_DoSet(@_); };
  return;
}

sub
fhempy_DoSet(@)
{
  my @a = @_;
  if (%fhempy_setRecorders && defined($a[0]) && defined($a[1]) && $a[1] ne "?") {
    eval { fhempy_recordSet(\@a); 1 }
      or Log3 undef, 4, "fhempy: failed to record set @a: $@";
  }
  return $fhempy_origDoSet->(@a);
}

# (source, detail, by, trigger) of a set command:
# ("user", client TYPE, FHEMWEB name, client address), ("fhempy", fhempy
# device, fhempy device, "") or ("auto", module TYPE, device of the module
# e.g. the DOIF, trigger "device: event" or "timer")
sub
fhempy_setSource($)
{
  my ($hash) = @_;
  my $cl = $hash->{CL};
  if (ref($cl) eq "HASH") {
    return ("user", $cl->{TYPE} // "", $cl->{SNAME} // $cl->{NAME} // "",
            $cl->{PEER} // "");
  }
  my ($source, $detail, $by);
  my $trigger = "";
  for (my $i = 1; $i < 60; $i++) {
    my @frame;
    my @args;
    {
      # caller from package DB fills @DB::args with the arguments of the frame
      package DB;
      @frame = caller($i);
      @args = @DB::args if (@frame);
    }
    last if (!@frame);
    my $sub = $frame[3] // "";
    if (defined($source)) {
      # what started the module: an event (DoTrigger) or a timer
      if ($sub eq "main::DoTrigger" && defined($args[0]) && !ref($args[0])) {
        my $dev = $args[0];
        my $changed = $defs{$dev} ? $defs{$dev}{CHANGED} : undef;
        my $event = ref($changed) eq "ARRAY" && @{$changed} ? $changed->[0] : "";
        $trigger = substr("$dev: " . ($event // ""), 0, 120);
        last;
      }
      if ($sub eq "main::HandleTimeout") {
        $trigger = "timer";
        last;
      }
      next;
    }
    next if ($sub !~ /^main::([A-Za-z0-9]+)_/);
    my $type = $1;
    next if (!$modules{$type});
    next if ($sub =~ /^main::fhempy_(DoSet|recordSet|setSource)$/);
    if ($type eq "BindingsIo") {
      my $from = $BindingsIo_commandFrom // "";
      return ("fhempy", $from, $from, "");
    }
    $source = "auto";
    $detail = $type;
    foreach my $arg (@args) {
      if (ref($arg) eq "HASH" && ($arg->{TYPE} // "") eq $type
          && defined($arg->{NAME})) {
        $by = $arg->{NAME};
        last;
      }
    }
  }
  return ("auto", $detail // "", $by // "", $trigger) if (defined($source));
  return ("auto", "", "", "");
}

sub
fhempy_recordSet($)
{
  my ($a) = @_;
  my $dev = $a->[0];
  return if (!defined($defs{$dev}));
  my ($source, $detail, $by, $trigger) = fhempy_setSource($defs{$dev});
  my $now = sprintf("%.3f", time());
  my $args = join(" ", map { $_ // "" } @{$a}[1..$#{$a}]);
  foreach my $name (keys %fhempy_setRecorders) {
    my $hash = $defs{$name};
    if (!defined($hash)) {
      delete $fhempy_setRecorders{$name};
      next;
    }
    next if ($name eq $dev);
    my $queue = fhempy_sharedRecord($hash)->{sets}{$name} //= [];
    next if (@{$queue} >= 2000);
    push(@{$queue}, [$now, $dev, $args, $source, $detail, $by, $trigger]);
    fhempy_scheduleSharedRecord($hash);
  }
  return;
}

# Called by Python modules (habits) to receive all set commands together
# with the events of fhempy_setEventRecorder: [time, device, args, source,
# detail, by, trigger], source is user (detail: client TYPE), fhempy (detail:
# fhempy device) or auto (detail: TYPE of the module, e.g. DOIF, notify, at),
# see fhempy_setSource
sub
fhempy_setSetRecorder($$)
{
  my ($name, $enable) = @_;
  my $hash = $defs{$name};
  return "Unknown device $name" if (!defined($hash));
  fhempy_hookDoSet();
  if ($enable) {
    $fhempy_setRecorders{$name} = 1;
  } else {
    delete $fhempy_setRecorders{$name};
    delete fhempy_sharedRecord($hash)->{sets}{$name};
  }
  return undef;
}

sub
fhempy_habitsMentions($$)
{
  my ($text, $name) = @_;
  return $text =~ /(?<![\w.])\Q$name\E(?![\w.])/;
}

# Automations (notify, DOIF, at, watchdog, ...) which already react on the
# event of $trigger ("" for time rules) and change $target, comma separated.
# $time (HH:MM) for time rules: automations mentioning a time near it.
sub
fhempy_habitsCovered($$$;$)
{
  my ($trigger, $event, $target, $time) = @_;
  my @found;
  my $minutes;
  if (defined($time) && $time =~ /^(\d\d):(\d\d)$/) {
    $minutes = $1 * 60 + $2;
  }
  foreach my $d (sort keys %defs) {
    my $h = $defs{$d};
    next if ($d eq $trigger || $d eq $target || $h->{TEMPORARY});
    my $def = $h->{DEF} // "";
    next if ($def eq "" || !fhempy_habitsMentions($def, $target));
    next if (IsDisabled($d));
    if (defined($minutes)) {
      foreach my $hm ($def =~ /\b(\d\d?:\d\d)(?::\d\d)?\b/g) {
        my ($hh, $mm) = split(":", $hm);
        my $diff = abs($hh * 60 + $mm - $minutes);
        $diff = 1440 - $diff if ($diff > 720);
        if ($diff <= 30) {
          push(@found, $d);
          last;
        }
      }
      next;
    }
    my $re = $h->{REGEXP};
    if (($h->{TYPE} // "") eq "notify" && defined($re)) {
      my $hit = eval { "$trigger:$event" =~ m/^$re$/s || $trigger =~ m/^$re$/s };
      push(@found, $d) if ($hit);
      next;
    }
    push(@found, $d) if (fhempy_habitsMentions($def, $trigger));
  }
  return join(",", @found);
}

# set commands of a device without their options, for physical changes
sub
fhempy_habitsSetCommands($)
{
  my ($name) = @_;
  return "" if (!defined($defs{$name}));
  my $list = getAllSets($name) // "";
  return join(" ", map { (split(":", $_))[0] } split(" ", $list));
}

# TYPE, genericDeviceType, FHEMPYTYPE, alias, set commands and rooms of
# all devices for the habits learner
sub
fhempy_habitsDevices(;$)
{
  my ($only) = @_;
  my %result;
  foreach my $d ($only ? ($only) : keys %defs) {
    my $h = $defs{$d};
    next if (!defined($h) || $h->{TEMPORARY} || defined($h->{SNIPPET}));
    my $type = $h->{TYPE} // "";
    # automations and FHEM infrastructure are never switched by people,
    # fhempy devices would ask fhempy while it waits for this answer
    my $sets = ($type =~ /^(notify|at|DOIF|watchdog|FileLog|DbLog|FHEMWEB|telnet|Global|SVG|weblink|fhempy|BindingsIo|PythonModule|PythonBinding)$/)
      ? "" : (eval { fhempy_habitsSetCommands($d) } // "");
    $result{$d} = [$h->{TYPE} // "", AttrVal($d, "genericDeviceType", ""),
                   $h->{FHEMPYTYPE} // "", AttrVal($d, "alias", ""), $sets,
                   AttrVal($d, "room", "")];
  }
  return \%result;
}

# current readings of all devices as context for the habits learner:
# {device: {reading: value}}, only short values
sub
fhempy_habitsSnapshot($)
{
  my ($skip) = @_;
  my $skipRe = eval { qr/$skip/ } if (defined($skip) && $skip ne "");
  my %result;
  foreach my $d (keys %defs) {
    my $h = $defs{$d};
    next if ($h->{TEMPORARY} || !$h->{READINGS});
    foreach my $r (keys %{$h->{READINGS}}) {
      my $v = $h->{READINGS}{$r}{VAL};
      next if (!defined($v) || length($v) > 40);
      next if ($skipRe && "$d:$r: $v" =~ $skipRe);
      $result{$d}{$r} = $v;
    }
  }
  return \%result;
}

sub
fhempy_Notify($$)
{
  my ($hash, $dev) = @_;

  return undef if (IsDisabled($hash->{NAME}));

  my $events = deviceEvents($dev, 1);
  return undef if (!$events);
  if ($hash->{".eventStats"}) {
    # counting window of the doctor: only its own devices go to fhempy
    return undef if (!fhempy_countEvents($hash, $dev, $events));
  }
  return fhempy_recordEvents($hash, $dev, $events) if ($hash->{".eventRecorder"});
  return fhempy_filterEvents($hash, $dev, $events) if ($hash->{".eventFilter"});

  my $iohash = $hash->{IODev};
  return undef if (!defined($iohash) || !DevIo_IsOpen($iohash));

  # fhempy passes each event to all listeners of the device, no matter which
  # fhempy device asked for it: send the events of one trigger only once per
  # fhempy connection, not once per listening fhempy device
  return undef if (fhempy_eventsSent($iohash, $dev));

  foreach my $event (@{$events}) {
    next if (!defined($event));
    # NAME of the message is the device which created the event
    IOWrite($hash, $dev, "event", [$event], {});
  }

  return undef;
}

# Called by the doctor: counts how many events each reading of each device
# creates and how many of them repeat the last value (they could be left out
# with event-on-change-reading). Meanwhile FHEM calls the NotifyFn of $name
# for all devices, events of the devices it listened to before are still sent
# to fhempy. Counting stops by itself after $seconds unless it is called
# again, $seconds 0 stops it now. Counted so far is kept.
sub
fhempy_setEventStats($$)
{
  my ($name, $seconds) = @_;
  my $hash = $defs{$name};
  return "Unknown device $name" if (!defined($hash));

  RemoveInternalTimer($hash, "fhempy_stopEventStats");
  if (!$seconds) {
    fhempy_stopEventStats($hash);
    return undef;
  }
  if (!$hash->{".eventStats"}) {
    my $before = $hash->{NOTIFYDEV} // "";
    $hash->{".eventStatsNotifyDev"} = $before;
    $hash->{".eventStatsForward"} = { map { $_ => 1 } devspec2array($before) }
      if ($before ne "" && !$hash->{disableNotifyFn});
    $hash->{".eventStatsForward"} //= {};
  }
  if (!$hash->{".eventStats"}) {
    $hash->{".eventStats"} = {};
    $hash->{".eventStatsStart"} = gettimeofday();
    $hash->{".eventBursts"} = {};
    setNotifyDev($hash, undef);
    setDisableNotifyFn($hash, 0);
  }
  # stops by itself, also if fhempy is gone
  InternalTimer(gettimeofday() + $seconds, "fhempy_stopEventStats", $hash, 0);
  return undef;
}

sub
fhempy_stopEventStats($)
{
  my ($hash) = @_;
  return undef if (!$hash->{".eventStats"});
  my $forward = delete $hash->{".eventStatsForward"} // {};
  my $before = delete $hash->{".eventStatsNotifyDev"} // "";
  delete $hash->{".eventStats"};
  delete $hash->{".eventStatsStart"};
  delete $hash->{".eventBursts"};
  if (%$forward) {
    setNotifyDev($hash, $before);
  } else {
    setDisableNotifyFn($hash, 1);
  }
  return undef;
}

# 1 if the events have to be sent to fhempy as before
sub
fhempy_countEvents($$$)
{
  my ($hash, $dev, $events) = @_;
  my $devName = $dev->{NAME};
  my $forward = $hash->{".eventStatsForward"}{$devName} ? 1 : 0;
  return $forward if ($devName eq "global" || $dev->{TEMPORARY});
  my $now = gettimeofday();
  fhempy_countBurst($hash->{".eventBursts"}{$devName} //= {}, scalar(@{$events}), $now);
  my $stats = ($hash->{".eventStats"}{$devName} //= {});
  foreach my $event (@{$events}) {
    next if (!defined($event));
    my ($reading, $value) = split(/: /, $event, 2);
    next if (!defined($value));
    # [events, repeated last value, last value]
    my $entry = ($stats->{$reading} //= [0, 0, undef]);
    $entry->[0]++;
    $entry->[1]++ if (defined($entry->[2]) && $entry->[2] eq $value);
    $entry->[2] = $value;
  }
  return $forward;
}

# Many events of a device in one go (less than a second between them) are a
# burst, which keeps FHEM busy for a moment. Counted with the seconds since
# the last one (up to 2 minutes), so the doctor finds devices which send
# everything every few seconds.
sub
fhempy_countBurst($$$)
{
  my ($burst, $count, $now) = @_;
  if (!defined($burst->{last}) || $now - $burst->{last} > 1 || $now < $burst->{last}) {
    $burst->{start} = $now;
    $burst->{now} = 0;
  }
  $burst->{last} = $now;
  my $before = $burst->{now};
  $burst->{now} += $count;
  # events of one burst from which on it counts
  my $min = 10;
  return undef if ($burst->{now} < $min);
  if ($before >= $min) {
    $burst->{events} += $count;
    return undef;
  }
  $burst->{events} += $burst->{now};
  $burst->{bursts}++;
  if (defined($burst->{previous})) {
    my $interval = int($burst->{start} - $burst->{previous} + 0.5);
    $burst->{intervals}{$interval}++ if ($interval >= 0 && $interval <= 120);
  }
  $burst->{previous} = $burst->{start};
  return undef;
}

# counted so far: {seconds => ..., devices => {device => {reading => [events, repeated]}},
# bursts => {device => {bursts => ..., events => ..., intervals => {seconds => count}}}},
# $reset starts counting again (the last values are kept)
sub
fhempy_eventStats($;$)
{
  my ($name, $reset) = @_;
  my $hash = $defs{$name};
  return undef if (!defined($hash) || !$hash->{".eventStats"});
  my %devices;
  my $now = gettimeofday();
  foreach my $d (keys %{$hash->{".eventStats"}}) {
    my $readings = $hash->{".eventStats"}{$d};
    if ($reset && !$defs{$d}) {
      delete $hash->{".eventStats"}{$d};
    }
    my %counted;
    foreach my $r (keys %$readings) {
      my $entry = $readings->{$r};
      next if (!$entry->[0]);
      $counted{$r} = [$entry->[0], $entry->[1]];
      @$entry[0, 1] = (0, 0) if ($reset);
    }
    $devices{$d} = \%counted if (%counted);
  }
  my %bursts;
  foreach my $d (keys %{$hash->{".eventBursts"}}) {
    my $burst = $hash->{".eventBursts"}{$d};
    if ($burst->{bursts}) {
      $bursts{$d} = { bursts => $burst->{bursts}, events => $burst->{events},
                      intervals => { %{$burst->{intervals} // {}} } };
      delete @$burst{qw(bursts events intervals)} if ($reset);
    }
    delete $hash->{".eventBursts"}{$d} if ($reset && !$defs{$d});
  }
  my $seconds = $now - $hash->{".eventStatsStart"};
  $hash->{".eventStatsStart"} = $now if ($reset);
  return { seconds => $seconds, devices => \%devices, bursts => \%bursts };
}

# Called by the doctor: finds out for $seconds what causes load spikes in FHEM
# (more than 45 % of a core within 100 ms, enough for the ondemand governor
# to raise the clock). Meanwhile CallFn, DoTrigger and HandleTimeout of
# fhem.pl are wrapped (a few microseconds per call), afterwards the original
# functions are back and the reading spikes_measured of $name tells it.
# A spike belongs to the device which started it: its timer or, for data from
# an IO device or a network connection, the first device with an event.
our (%fhempy_spikes, %fhempy_spikesOrig);
my $fhempy_spikeWindow = 0.1;
my $fhempy_spikeLimit = 0.45;

sub
fhempy_measureSpikes($$)
{
  my ($name, $seconds) = @_;
  return "Unknown device $name" if (!defined($defs{$name}));
  return "running" if ($fhempy_spikes{active});
  my $cpu = eval { clock_gettime(CLOCK_PROCESS_CPUTIME_ID) };
  return "CPU time not available" if (!defined($cpu) || $cpu < 0);
  # left behind when somebody else wrapped the functions during the last one
  fhempy_spikeRestore();
  my $now = Time::HiRes::time();
  %fhempy_spikes = (active => 1, name => $name, until => $now + $seconds, pid => $$,
                    start => $now, window => $now, cpu0 => $cpu, last => $cpu,
                    origin => "", fixed => 0, worker => "", spikes => 0, web => 0,
                    causes => {}, byOrigin => {}, byWorker => {});
  my %wrappers = (CallFn => \&fhempy_spikeCallFn, DoTrigger => \&fhempy_spikeDoTrigger,
                  HandleTimeout => \&fhempy_spikeHandleTimeout);
  no strict "refs";
  no warnings qw(redefine prototype);
  foreach my $fn (keys %wrappers) {
    # each wrapper keeps its own original: one which is still called after
    # its measurement must never reach itself through a later one
    my $orig = $fhempy_spikesOrig{$fn} = \&{"main::$fn"};
    my $wrapper = $wrappers{$fn};
    my $new = sub { return $wrapper->($orig, \@_) };
    &Scalar::Util::set_prototype($new, prototype($orig));
    $fhempy_spikes{wrapper}{$fn} = $new;
    *{"main::$fn"} = $new;
  }
  # ends it also when the wrapper of HandleTimeout was replaced
  InternalTimer($now + $seconds + 5, sub {
    fhempy_spikeFinish() if (fhempy_spikesActive() && $fhempy_spikes{start} == $now);
  }, undef);
  return undef;
}

# back to the original functions, except where somebody else wrapped them
# once more: that wrapper stays and only passes on
sub
fhempy_spikeRestore()
{
  my $wrapper = $fhempy_spikes{wrapper} // {};
  no strict "refs";
  no warnings qw(redefine prototype);
  foreach my $fn (keys %$wrapper) {
    *{"main::$fn"} = $fhempy_spikesOrig{$fn} if (\&{"main::$fn"} == $wrapper->{$fn});
  }
}

# result of the last measurement: {seconds, cpu (% of a core), spikes, web
# (spikes because of open pages), causes => {device => {spikes, ms, workers =>
# {device => ms}}}}, "" is FHEM itself
sub
fhempy_spikeResult()
{
  return $fhempy_spikes{result};
}

sub
fhempy_spikesActive()
{
  return $fhempy_spikes{active} && $$ == $fhempy_spikes{pid};
}

# charges the CPU time since the last call to what ran until now
sub
fhempy_spikeTick()
{
  my $s = \%fhempy_spikes;
  my $cpu = clock_gettime(CLOCK_PROCESS_CPUTIME_ID);
  my $used = $cpu - $s->{last};
  $s->{last} = $cpu;
  $s->{byOrigin}{$s->{origin}}{$s->{worker}} += $used;
  my $now = Time::HiRes::time();
  my $wall = $now - $s->{window};
  return if ($wall >= 0 && $wall < $fhempy_spikeWindow);

  my ($sum, $web, %origins) = (0, 0);
  foreach my $origin (keys %{$s->{byOrigin}}) {
    foreach my $worker (keys %{$s->{byOrigin}{$origin}}) {
      my $time = $s->{byOrigin}{$origin}{$worker};
      $sum += $time;
      if ($origin eq "FHEMWEB" || $worker eq "FHEMWEB") {
        $web += $time;
      } else {
        $origins{$origin} += $time;
      }
    }
  }
  # the window may end long after the work: what follows is only waiting
  my $limit = $fhempy_spikeLimit * $fhempy_spikeWindow;
  if ($sum >= $limit) {
    $s->{spikes}++;
    if ($sum - $web < $limit) {
      # only because of an open page
      $s->{web}++;
    } else {
      my ($cause) = sort { $origins{$b} <=> $origins{$a} } grep { $_ ne "" } keys %origins;
      $cause = "" if (!defined($cause) || $origins{$cause} < $sum / 4);
      my $c = ($s->{causes}{$cause} //= { spikes => 0, ms => 0, workers => {} });
      $c->{spikes}++;
      $c->{ms} += $sum * 1000;
      my $workers = $s->{byOrigin}{$cause};
      $c->{workers}{$_} += $workers->{$_} * 1000 foreach (keys %$workers);
    }
  }
  $s->{byOrigin} = {};
  $s->{window} = $now;
}

sub
fhempy_spikeRun($$$$$)
{
  my ($origin, $worker, $fn, $want, $args) = @_;
  fhempy_spikeTick();
  my @ret;
  {
    # back to the caller also when FHEM code dies
    local $fhempy_spikes{origin} = $origin;
    local $fhempy_spikes{worker} = $worker;
    if ($want) { @ret = $fn->(@$args) } else { $ret[0] = $fn->(@$args) }
    fhempy_spikeTick() if (fhempy_spikesActive());
  }
  return $want ? @ret : $ret[0];
}

# connections and IO devices only pass on data of other devices
sub
fhempy_spikeOrigin($)
{
  my ($hash) = @_;
  my $type = $hash->{TYPE} // "";
  return "FHEMWEB" if ($type eq "FHEMWEB");
  return "" if ($hash->{TEMPORARY} || $hash->{Clients} || $type eq "BindingsIo" ||
                ($modules{$type} && $modules{$type}{Clients}));
  return $hash->{NAME} // "";
}

sub
fhempy_spikeCallFn
{
  my ($orig, $args) = @_;
  my ($d, $n) = @$args;
  return $orig->(@$args) if (!fhempy_spikesActive() || !defined($d) || !$defs{$d} || !$defs{$d}{TYPE} ||
                         !$modules{$defs{$d}{TYPE}}{$n});
  my $origin = $fhempy_spikes{origin};
  $origin = fhempy_spikeOrigin($defs{$d}) if ($origin eq "");
  my $worker = $defs{$d}{TYPE} eq "FHEMWEB" ? "FHEMWEB" : $defs{$d}{TEMPORARY} ? "" : $d;
  return fhempy_spikeRun($origin, $worker, $orig, wantarray, $args);
}

sub
fhempy_spikeDoTrigger
{
  my ($orig, $args) = @_;
  my ($d) = @$args;
  return $orig->(@$args) if (!fhempy_spikesActive() || !defined($d) || !$defs{$d});
  my $origin = $fhempy_spikes{origin} ne "" ? $fhempy_spikes{origin} : $defs{$d}{TEMPORARY} ? "" : $d;
  return fhempy_spikeRun($origin, "", $orig, wantarray, $args);
}

sub
fhempy_spikeHandleTimeout
{
  my ($orig, $args) = @_;
  return $orig->(@$args) if (!fhempy_spikesActive());
  my $now = Time::HiRes::time();
  if ($now >= $fhempy_spikes{until}) {
    fhempy_spikeFinish();
    return $orig->(@$args);
  }
  my @wrapped;
  fhempy_spikeWrapTimer($now, \@wrapped);
  my @ret = wantarray ? $orig->(@$args) : scalar($orig->(@$args));
  $_->[0]{FN} = $_->[1] foreach (@wrapped);
  return wantarray ? @ret : $ret[0];
}

# Several timers can be due at once, each one belongs to its own device. Only
# the very next one is wrapped, so RemoveInternalTimer still finds the others.
sub
fhempy_spikeWrapTimer($$)
{
  my ($now, $wrapped) = @_;
  our @intAtA;
  my $at = $intAtA[0];
  return if (!$at || !$at->{FN} || !$at->{TRIGGERTIME} || $at->{TRIGGERTIME} > $now);
  my $arg = $at->{ARG};
  my $dev;
  if (ref($arg)) {
    $dev = eval { $arg->{NAME} // $arg->{hash}{NAME} };
  } elsif (defined($arg) && $arg =~ /^(?:\w+:)?([\w.]+)/) {
    $dev = $1;
  }
  my $hash = defined($dev) ? $defs{$dev} : undef;
  my $origin = $hash ? fhempy_spikeOrigin($hash) : "";
  my $fn = $at->{FN};
  push(@$wrapped, [$at, $fn]);
  $at->{FN} = sub {
    no strict "refs";
    my @args = @_;
    fhempy_spikeRun($origin, $origin, sub { &{$fn}(@args) }, 0, []);
    fhempy_spikeWrapTimer($now, $wrapped) if (fhempy_spikesActive());
  };
}

sub
fhempy_spikeFinish()
{
  fhempy_spikeTick();
  my $s = \%fhempy_spikes;
  $s->{active} = 0;
  fhempy_spikeRestore();
  my $seconds = Time::HiRes::time() - $s->{start};
  $s->{result} = { seconds => $seconds, spikes => $s->{spikes}, web => $s->{web}, causes => $s->{causes},
                   cpu => ($s->{last} - $s->{cpu0}) / $seconds * 100 };
  my $hash = $defs{$s->{name}};
  readingsSingleUpdate($hash, "spikes_measured", $s->{spikes}, 1) if ($hash);
}

# What the doctor needs to know before it leaves out repeated events of
# readings of the devices in $list (comma separated): their event attributes,
# current values and the devices FHEM calls with their events (NotifyFn),
# with what tells which events those use (DEF, REGEXP).
sub
fhempy_eventUsers($)
{
  my ($list) = @_;
  createNtfyHash() if (!%ntfyHash);
  my (%devices, %users);
  foreach my $device (split(",", $list // "")) {
    my $hash = $defs{$device};
    next if (!defined($hash));
    my $listeners = defined($ntfyHash{$device}) ? $ntfyHash{$device} : $ntfyHash{"*"};
    my @names = grep { $_ ne $device && defined($defs{$_}) } @{$listeners // []};
    foreach my $u (@names) {
      next if ($users{$u});
      my $uh = $defs{$u};
      my %regexps = map { $_ => $uh->{$_} } grep { /^REGEXP/ && !ref($uh->{$_}) } keys %$uh;
      $users{$u} = { NAME => $u, TYPE => $uh->{TYPE} // "",
                     NOTIFYDEV => $uh->{NOTIFYDEV} // "",
                     DEF => substr($uh->{DEF} // "", 0, 20000), REGEXP => \%regexps };
    }
    my %values = map { $_ => $hash->{READINGS}{$_}{VAL} } keys %{$hash->{READINGS} // {}};
    $devices{$device} = { NAME => $device, TYPE => $hash->{TYPE} // "",
                          eocr => AttrVal($device, "event-on-change-reading", ""),
                          eour => AttrVal($device, "event-on-update-reading", ""),
                          readings => \%values, users => \@names };
  }
  return { devices => \%devices, users => \%users };
}

# FHEM counts the triggers of each device (eventCount) and calls the
# NotifyFn of all listeners for one trigger: 1 if the events of this trigger
# were sent over $iohash already
sub
fhempy_eventsSent($$)
{
  my ($iohash, $dev) = @_;
  return 0 if (!defined($dev->{eventCount}));
  # the address of the hash: a device defined again starts counting at 1
  my $trigger = "$dev:$dev->{eventCount}";
  my $sent = $iohash->{".eventsSent"} //= {};
  my $name = $dev->{NAME};
  return 1 if (($sent->{$name} // "") eq $trigger);
  $sent->{$name} = $trigger;
  return 0;
}

sub
fhempy_DelayedShutdownFn($)
{
  my ($hash) = @_;

  return IOWrite($hash, $hash, "DelayedShutdown", [], {});
}

sub
fhempy_Shutdown($)
{
  my ($hash) = @_;

  return IOWrite($hash, $hash, "Shutdown", [], {});
}

sub
fhempy_detailFn($$$)
{
  my ($FW_wname, $d, $room, $pageHash) = @_; # pageHash is set for summaryFn.
  my $hash = $defs{$d};
  # without this the attribute list only shows .*
  fhempy_setBaseAttrList($hash) if ($init_done && ($hash->{".AttrList"} // ".*") eq ".*");
  my $page = IOWrite($hash, $hash, "FW_detailFn", [$FW_wname, $d, $room, $pageHash], {});
  my $io = $hash->{IODev};
  return $page if (($page // "") ne "" || !$io || !DevIo_IsOpen($io));
  return fhempy_detailLater($d);
}

# fhempy didn't answer in time, e.g. because it still installs the module of a
# new device. Every fhempy device has a page: it is loaded as soon as possible,
# with longer and longer pauses because FHEM waits for each answer.
sub
fhempy_detailLater($)
{
  my ($name) = @_;
  $name =~ s/[^A-Za-z0-9._]//g;
  my $id = "fhempyPage_".($name =~ s/\./-/gr);
  my ($wait, $failed) = AttrVal("global", "language", "EN") eq "DE" ?
    ("Die Seite wird vorbereitet &hellip;", "fhempy antwortet gerade nicht. Bitte die Seite sp&auml;ter neu laden.") :
    ("The page is being prepared &hellip;", "fhempy doesn't answer at the moment. Please reload the page later.");
  return "<div id=\"$id\" class=\"fhempyPageLater\">$wait</div><script>(function(){".
         "var pauses=[1,2,4,8,15,15,15,15,15],box=function(){return jQuery(\"#$id\")};".
         "function next(){setTimeout(ask,pauses.shift()*1000)}".
         "function ask(){if(!box().length)return;".
         "FW_cmd(FW_root+\"?cmd=\"+encodeURIComponent('{fhempy_detailAgain(\"$name\")}')+\"&XHR=1\",function(r){".
         "if(String(r||\"\").trim())box().removeClass(\"fhempyPageLater\").html(r);".
         "else if(pauses.length)next();".
         "else box().removeClass(\"fhempyPageLater\").html(\"$failed\")})}".
         "next()})()</script>";
}

sub
fhempy_detailAgain($)
{
  my ($name) = @_;
  my $hash = $defs{$name};
  return "" if (!$hash || $hash->{TYPE} ne "fhempy");
  return IOWrite($hash, $hash, "FW_detailFn", [$FW_wname, $name, undef, undef], {}) // "";
}

# In a room of its own (e.g. Timeline, Automations) the page is shown on the
# whole page instead of its device row. In rooms with other devices (fhempy,
# Everything, ...) and for all other fhempy devices the usual row (undef).
sub
fhempy_summaryFn($$$$)
{
  my ($FW_wname, $d, $room, $pageHash) = @_;
  my $hash = $defs{$d};
  my $type = $hash ? ($hash->{FHEMPYTYPE} // '') : '';
  return undef if (!$room || $room eq 'all' ||
                   ($type ne 'timeline' && $type ne 'heating_control' && $type ne 'doif_editor' &&
                    $type ne 'radio'));
  foreach my $other (keys %defs) {
    next if ($other eq $d || $defs{$other}{TEMPORARY} || defined($defs{$other}{SNIPPET}));
    return undef if ((','.AttrVal($other, 'room', '').',') =~ /,\Q$room\E,/);
  }
  my $name = $d;
  $name =~ s/[^A-Za-z0-9._]//g;
  # heating control: its page (without readings and attributes) is loaded
  # from fhempy, the page draws itself
  # (FHEMWEB knows its csrfToken when the page is ready, not before)
  return "<div id=\"fhcRoom\"></div><script>jQuery(function(){".
         "FW_cmd(FW_root+\"?cmd=\"+encodeURIComponent(\"get $name page\")+\"&XHR=1\",".
         "function(r){jQuery(\"#fhcRoom\").html(r)})})</script>"
    if ($type eq 'heating_control');
  # Automations and internet radio: the page replaces the device row, like
  # the timeline
  return "<div id=\"fhempyRegelnRoom\"></div><script>(function(){".
         "var m=jQuery(\"#fhempyRegelnRoom\"),row=m.closest(\"tr\"),".
         "page=row.parents(\"table\").last(),".
         "c=jQuery(\"<div></div>\").insertBefore(page.length?page:m);".
         "row.hide();var b=row.closest(\"table.block\");".
         "if(b.length&&!b.find(\"tr:visible\").length)".
         "b.closest(\"tr\").hide().prev(\"tr.devTypeTr\").hide();".
         "jQuery(function(){FW_cmd(FW_root+\"?cmd=\"+encodeURIComponent(\"get $name page\")+\"&XHR=1\",".
         "function(r){c.html(r)})})})()</script>"
    if ($type eq 'doif_editor' || $type eq 'radio');
  return "<div id=\"fhempyTimelineRoom\"></div><script>".
         "jQuery.getScript(FW_root+\"/fhempy/timeline.js\",".
         "function(){fhempyTimelineRoom(\"$name\")})</script>";
}

# Notification to the phones of the fhempy module push, for notify/DOIF:
# {fhempy_push("Washing machine is done")}, optional title and phone names
sub
fhempy_push($;$$)
{
  my ($text, $title, $to) = @_;
  my ($dev) = grep { ($defs{$_}{TYPE} // '') eq 'fhempy' &&
                     ($defs{$_}{FHEMPYTYPE} // '') eq 'push' } sort keys %defs;
  if (!$dev) {
    my $msg = "fhempy_push: create the device first: define push fhempy push";
    Log3 undef, 2, $msg;
    return $msg;
  }
  my $options = '';
  foreach my $opt (['title', $title], ['to', $to]) {
    my ($key, $value) = @$opt;
    next if (!defined($value) || $value eq '');
    $value =~ s/"/'/g;
    $value =~ s/[\r\n]+/ /g;
    $options .= " $key=\"$value\"";
  }
  $text //= '';
  $text =~ s/[\r\n]+/ /g;
  return CommandSet(undef, "$dev message$options $text");
}

1;

=pod
=item summary    Interface for Python modules
=item summary_DE Schnittstelle fuer Python Module
=begin html

<a name="fhempy"></a>
<h3>fhempy</h3>
<ul>
  This module provides the interface for python modules.<br><br>
  <a href="https://github.com/fhempy/fhempy#readme">Click here for online README</a>
</ul><br>

=end html
=cut
