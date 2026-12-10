#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is like};
use Time::HiRes qw(time);
our %defs;

InternalTimer(time()+0.5, sub {
	plan(6);

	my $deviceName = q[fhempy_stopping];
	CommandDefine(undef, qq[$deviceName BindingsIo 10.33.11.28:15733 fhempy]);
	my $hash = $defs{$deviceName};
	RemoveInternalTimer($hash);

	CommandDefine(undef, q[stopping_dev dummy]);
	my $devhash = $defs{stopping_dev};
	$devhash->{FHEMPYTYPE} = q[helloworld];
	$devhash->{args} = [qw(stopping_dev fhempy helloworld)];
	$devhash->{argsh} = {};
	$devhash->{".AttrList"} = q[IODev];

	# fake an open websocket connection to a peer that never answers
	my ($reader, $writer);
	pipe($reader, $writer);
	$hash->{TCPDev} = $writer;
	$hash->{FD} = fileno($writer);
	$hash->{STATE} = q[opened];
	$hash->{".lastReceived"} = time;

	subtest 'timeouts of a running peer: one error line, then quiet' => sub {
		plan(3);

		$hash->{connecttime} = time - 600;
		delete $hash->{".aliveCheckSent"};
		is (BindingsIo_timeoutLogLevel($hash), 1, q[first timeout is an error]);
		$hash->{".aliveCheckSent"} = time;
		is (BindingsIo_timeoutLogLevel($hash), 3, q[further timeouts wait for the alive check]);
		delete $hash->{".aliveCheckSent"};
		$hash->{connecttime} = time - 10;
		is (BindingsIo_timeoutLogLevel($hash), 3, q[peer just (re)started]);
	};

	subtest 'timeout logged in one line with device and function' => sub {
		plan(2);

		$hash->{connecttime} = time - 600;
		delete $hash->{".aliveCheckSent"};
		my @lines;
		no warnings 'redefine';
		local *main::Log3 = sub { my ($dev, $level, $text) = @_; push(@lines, [$level, $text]); };
		BindingsIo_Write($hash, $devhash, q[Get], [qw(stopping_dev status)], {});
		my @errors = grep { $_->[0] == 1 } @lines;
		is (scalar(@errors), 1, q[one error line]);
		like ($errors[0][1], qr/Timeout while waiting for function to finish \(stopping_dev Get, id: \d+\)/, q[names device and function]);
		delete $hash->{".aliveCheckSent"};
		RemoveInternalTimer($hash, 'BindingsIo_aliveCheckTimeout');
	};

	subtest 'peer announces its restart' => sub {
		plan(1);

		BindingsIo_storeMessage($hash, q[{"msgtype":"stopping"}]);
		ok (BindingsIo_peerStopping($hash), q[marked as restarting]);
	};

	subtest 'restarting peer: functions return at once and quietly' => sub {
		plan(6);

		my @lines;
		no warnings 'redefine';
		local *main::Log3 = sub { my ($dev, $level, $text) = @_; push(@lines, [$level, $text]); };
		my $start = time;
		my $ret = BindingsIo_Write($hash, $devhash, q[Get], [qw(stopping_dev status)], {});
		like ($ret, qr/restarting, command not executed/, q[get tells why]);
		is (BindingsIo_Write($hash, $devhash, q[Get], [qw(stopping_dev ?)], {}), q[], q[get list empty]);
		is (BindingsIo_Write($hash, $devhash, q[FW_detailFn], [], {}), U(), q[detail page without fhempy part]);
		like (BindingsIo_Write($hash, $devhash, q[Set], [qw(stopping_dev on)], {}), qr/restarting/, q[set tells why]);
		my $duration = time - $start;
		ok ($duration < 0.5, qq[no waiting ($duration)]);
		is ([grep { $_->[0] <= 3 } @lines], [], q[nothing logged on verbose 3]);
	};

	subtest 'announcement expires if the peer keeps running' => sub {
		plan(1);

		$hash->{".peerStopping"} = time - 1000;
		ok (!BindingsIo_peerStopping($hash), q[not restarting anymore]);
	};

	subtest 'reconnect clears the announcement' => sub {
		plan(1);

		$hash->{".peerStopping"} = time;
		no warnings 'redefine';
		local *main::BindingsIo_Write = sub { return undef; };
		local *main::BindingsIo_scheduleKeepAlive = sub { };
		BindingsIo_doInit($hash);
		ok (!BindingsIo_peerStopping($hash), q[running again]);
	};

	RemoveInternalTimer($hash);
	CommandDelete(undef, q[stopping_dev]);
	CommandDelete(undef, $deviceName);

	done_testing();
	exit(0);

},'' );

1;
