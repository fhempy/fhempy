#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Socket;
use IO::Handle;
use Time::HiRes qw(sleep);

is(CommandReload(undef, "10_BindingsIo"), U(), "10_BindingsIo loaded");

# FHEM's socket to fhempy is non-blocking, the peer reads slowly (busy)
sub slow_peer {
  socketpair(my $fhem, my $peer, AF_UNIX, SOCK_STREAM, PF_UNSPEC) or die "socketpair: $!";
  setsockopt($fhem, SOL_SOCKET, SO_SNDBUF, 4096);
  setsockopt($peer, SOL_SOCKET, SO_RCVBUF, 4096);
  $fhem->blocking(0);
  return ($fhem, $peer);
}

# reads everything in a child process, returns what it got through a pipe
sub read_later {
  my ($peer, $fhem, $delay) = @_;
  pipe(my $result, my $out) or die "pipe: $!";
  my $pid = fork();
  die "fork: $!" if (!defined($pid));
  if ($pid == 0) {
    close($result);
    # otherwise the peer never sees the end of the data
    close($fhem);
    sleep($delay);
    my $all = "";
    while (sysread($peer, my $buf, 65536)) {
      $all .= $buf;
    }
    print $out $all;
    close($out);
    POSIX::_exit(0);
  }
  close($out);
  close($peer);
  return ($pid, $result);
}

sub frames_of {
  my ($bytes) = @_;
  my $h = { NAME => "reader" };
  BindingsIo_initFrame($h);
  $h->{".wsBuffer"} = $bytes;
  my @frames;
  while (my ($opcode, $payload) = BindingsIo_wsNextFrame($h)) {
    push(@frames, [$opcode, $payload]);
  }
  return (\@frames, $h->{".wsBuffer"});
}

my $big = '{"result":"' . ("x" x 500000) . '"}';

subtest 'plain syswrite writes only a part to a busy peer' => sub {
  my ($fhem, $peer) = slow_peer();
  my $frame = BindingsIo_wsFrame(0x1, $big);
  my $written = syswrite($fhem, $frame);
  ok(defined($written) && $written < length($frame), "partial write ($written of ".length($frame).")");
  close($fhem);
  close($peer);
};

subtest 'messages are sent completely while the peer is busy' => sub {
  my ($fhem, $peer) = slow_peer();
  my ($pid, $result) = read_later($peer, $fhem, 0.5);
  my $hash = { NAME => "writeTest", BindingType => "fhempy", TCPDev => $fhem, FD => fileno($fhem) };
  is(BindingsIo_SimpleWrite($hash, $big), 1, "big reply sent");
  is(BindingsIo_SimpleWrite($hash, '{"result":"next"}'), 1, "next reply sent");
  is(BindingsIo_writeFrame($hash, 0x9, "fhem"), 1, "ping sent");
  close($fhem);
  my $received = do { local $/; <$result> };
  waitpid($pid, 0);
  my ($frames, $rest) = frames_of($received);
  is([map { $_->[0] } @$frames], [1, 1, 9], "three frames");
  ok($frames->[0][1] eq $big, "big payload complete");
  is($frames->[1][1], '{"result":"next"}', "next message intact");
  is($rest, "", "nothing left over");
};

subtest 'masking of every payload length' => sub {
  foreach my $len (0, 1, 3, 4, 5, 125, 126, 65535, 65536) {
    my $payload = join("", map { chr($_ % 256) } 0..$len - 1);
    my ($frames) = frames_of(BindingsIo_wsFrame(0x2, $payload));
    ok($frames->[0][1] eq $payload, "length $len");
  }
};

done_testing();
exit(0);
