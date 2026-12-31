"""The way of the web pages through FHEMWEB.

FHEMWEB hands connections to /fhempy_pages/<device>/... over to the proxy of
fhempy (proxy.py). So every page works wherever FHEMWEB works: at home, with
remote_access, a VPN or an own reverse proxy, without another port.

The ReadFn of FHEMWEB is wrapped: it looks at the first bytes of a request
without taking them. Requests for a page are passed on byte by byte in both
directions (web sockets and uploads too), everything else is left to FHEMWEB.
FHEM never waits for a page: all sockets are non-blocking, and a slow side
stops the reading from the other one.

The proxy checks the secret session in the address, FHEMWEB's login isn't asked
here: isolated pages have no cookies of FHEMWEB.
"""

from .. import fhem

PATH = "/fhempy_pages"

# A page which leaves its path (location = "/login") ends at FHEMWEB, which
# knows no such address. Inside the viewer it gets this page instead of a
# redirect to /fhem, the viewer opens the right address then.
_LOST = (
    "<!DOCTYPE html><title>FHEM</title><script>"
    'if(window.parent!==window)parent.postMessage({fhempyPage:"lost",'
    'path:location.pathname+location.search+location.hash},"*");'
    'else location.replace("/@WEB@");</script>'
)

_PERL = r"""
package fhempyPages;
use strict; use warnings; no warnings qw(redefine once);
use IO::Socket::INET; use Socket qw(MSG_PEEK); use Errno qw(EWOULDBLOCK EAGAIN EINTR);
our (%target, $orig, $nr);
our $limit = 524288;

sub Read {
  my ($hash) = @_;
  my $done = eval { Request($hash) };
  main::Log3("fhempyPages", 1, "fhempyPages: $@") if ($@);
  return if ($done);
  no strict 'refs';
  return &{$orig}(@_);
}

sub Peek {
  my ($hash) = @_;
  my ($c, $buf) = ($hash->{CD}, '');
  if ($hash->{SSL}) {
    my $ret = $c->peek($buf, 4096);
    return undef if (!defined($ret) && ($! == EWOULDBLOCK || $! == EAGAIN));
    return defined($ret) ? $buf : '';
  }
  return defined(recv($c, $buf, 4096, MSG_PEEK)) ? $buf : '';
}

sub Request {
  my ($hash) = @_;
  return 0 if (!%target || $hash->{SERVERSOCKET} || !$hash->{CD} || !$hash->{SNAME}
    || $hash->{websocket} || $hash->{inform} || $hash->{HDR} || length($hash->{BUF} // ''));
  my $head = Peek($hash);
  return 1 if (!defined($head));
  if ($head =~ m,^[A-Z]+ @PATH@/([\w.]+)/,) {
    my $t = $target{$1};
    return Answer($hash, '404 Not Found', 'text/plain', 'Not found') if (!$t);
    my $u = IO::Socket::INET->new(PeerAddr => $t->[0], PeerPort => $t->[1], Proto => 'tcp', Timeout => 2);
    return Answer($hash, '502 Bad Gateway', 'text/plain', 'fhempy is not reachable') if (!$u);
    Start($hash, $u);
    return 1;
  }
  return 0 if ($head !~ m,^GET (/[^\s?]*)\S* HTTP/1,);
  my $path = $1;
  my $web = main::AttrVal($hash->{SNAME}, 'webname', 'fhem');
  return 0 if ($path =~ m,^/(\Q$web\E(/|$)|favicon\.ico|manifest\.json|robots\.txt|\.well-known/),);
  return 0 if (main::AttrVal($hash->{SNAME}, 'redirectTo', '') ne '');
  return 0 if ($head !~ m,^Accept:[^\r\n]*text/html,mi || $head =~ m,^Upgrade:,mi);
  my $frame = $head =~ m,^Sec-Fetch-Dest:\s*i?frame,mi;
  return 0 if (!$frame && ($path eq '/' || $head =~ m,^Sec-Fetch-Dest:,mi));
  my $lost = @LOST@;
  $lost =~ s/\@WEB\@/$web/;
  return Answer($hash, '200 OK', 'text/html', $lost);
}

sub Answer {
  my ($hash, $code, $type, $text) = @_;
  sysread($hash->{CD}, my $buf, 65536);
  main::TcpServer_WriteBlocking($hash, "HTTP/1.1 $code\r\nContent-Type: $type; charset=utf-8\r\n"
    . "Cache-Control: no-store\r\nConnection: close\r\nContent-Length: " . length($text) . "\r\n\r\n$text");
  main::TcpServer_Close($hash, 1, 1);
  return 1;
}

# the connection leaves FHEMWEB and belongs to the tunnel from now on
sub Start {
  my ($hash, $u) = @_;
  my $name = $hash->{NAME};
  my $c = delete($hash->{CD});
  delete($hash->{FD});
  delete($main::selectlist{$name});
  delete($main::defs{$name});
  delete($main::attr{$name});
  $c->blocking(0);
  $u->blocking(0);
  my $t = { id => ++$nr, sock => { c => $c, u => $u }, buf => { c => '', u => '' }, ssl => $hash->{SSL} };
  Watch($t);
  FromSide($t, 'c');
}

# read from a side unless the other one has too much to write, write while
# there is something to write
sub Watch {
  my ($t) = @_;
  foreach my $s ('c', 'u') {
    my $o = $s eq 'c' ? 'u' : 'c';
    my $key = "fhempyPages.$t->{id}.$s";
    Entry($t, $s, "$key.r", 'directReadFn', \&FromSide, !$t->{closed} && !$t->{eof} && length($t->{buf}{$o}) < $limit);
    Entry($t, $s, "$key.w", 'directWriteFn', \&ToSide, !$t->{closed} && length($t->{buf}{$s}));
  }
}

sub Entry {
  my ($t, $s, $key, $kind, $fn, $on) = @_;
  if (!$on) {
    my $e = delete($main::selectlist{$key});
    delete($e->{FD}) if ($e);
  } elsif (!$main::selectlist{$key}) {
    $main::selectlist{$key} = { NAME => $key, FD => $t->{sock}{$s}->fileno(), $kind => sub { $fn->($t, $s) } };
  }
}

sub FromSide {
  my ($t, $s) = @_;
  return if ($t->{closed});
  my $o = $s eq 'c' ? 'u' : 'c';
  my $sock = $t->{sock}{$s};
  my $ssl = $t->{ssl} && $s eq 'c';
  my $end = 0;
  # SSL: what was already decrypted isn't seen by select
  for (my $i = 0; $ssl || $i < 4; $i++) {
    my $ret = sysread($sock, my $data, 65536);
    if (!defined($ret)) {
      $end = 1 if ($! != EWOULDBLOCK && $! != EAGAIN && $! != EINTR);
      last;
    }
    if (!$ret) { $end = 1; last; }
    $t->{buf}{$o} .= $data;
    last if ($ssl && !$sock->pending());
  }
  if ($end) {
    return Close($t) if ($s eq 'c');
    $t->{eof} = 1;
  }
  ToSide($t, $o);
}

sub ToSide {
  my ($t, $s) = @_;
  return if ($t->{closed});
  while (length($t->{buf}{$s})) {
    my $ret = syswrite($t->{sock}{$s}, $t->{buf}{$s}, 65536);
    if (!defined($ret)) {
      last if ($! == EWOULDBLOCK || $! == EAGAIN || $! == EINTR);
      return Close($t);
    }
    substr($t->{buf}{$s}, 0, $ret, '');
  }
  return Close($t) if ($t->{eof} && !length($t->{buf}{c}));
  Watch($t);
}

sub Close {
  my ($t) = @_;
  $t->{closed} = 1;
  Watch($t);
  close($_) foreach (values %{$t->{sock}});
  $t->{sock} = {};
  $t->{buf} = { c => '', u => '' };
}

package main;
"""


def open_cmd(name, host, port):
    """Perl: FHEMWEB passes the pages of the device name on to host:port"""
    code = _PERL.replace("@PATH@", PATH).replace("@LOST@", fhem.perlString(_LOST))
    return (
        code + " LoadModule('FHEMWEB') if (!$modules{FHEMWEB}{LOADED});"
        " { my $fn = $modules{FHEMWEB}{ReadFn};"
        " if ($fn && $fn ne 'fhempyPages::Read') {"
        # a plain name would be looked up in fhempyPages, FHEM would die
        ' $fhempyPages::orig = (ref($fn) || $fn =~ /::/) ? $fn : "main::$fn";'
        " $modules{FHEMWEB}{ReadFn} = 'fhempyPages::Read'; } }"
        f" $fhempyPages::target{{{fhem.perlString(name)}}} ="
        f" [{fhem.perlString(host)}, {int(port)}]; 'ok'"
    )


def close_cmd(name):
    """Perl: FHEMWEB works like before, without the pages of this device"""
    return (
        f"delete $fhempyPages::target{{{fhem.perlString(name)}}};"
        " if (!%fhempyPages::target && $fhempyPages::orig"
        " && ($modules{FHEMWEB}{ReadFn} // '') eq 'fhempyPages::Read') {"
        " $modules{FHEMWEB}{ReadFn} = $fhempyPages::orig; } ''"
    )
