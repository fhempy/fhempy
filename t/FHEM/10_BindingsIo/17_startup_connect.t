#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is};
use Time::HiRes qw(time);
our %defs;

InternalTimer(time()+0.5, sub {
	plan(4);

	my $deviceName = q[fhempy_startup];
	CommandDefine(undef, qq[$deviceName BindingsIo 10.33.11.29:15733 fhempy]);
	my $hash = $defs{$deviceName};
	RemoveInternalTimer($hash);

	my @logs;
	my @opens;
	no warnings 'redefine';
	local *main::Log3 = sub { my ($dev, $level, $text) = @_; push(@logs, [$level, $text]); return undef; };
	local *main::DevIo_OpenDev = sub { my ($h, $reopen) = @_; push(@opens, $reopen); return undef; };
	use warnings 'redefine';

	subtest 'first connect after the start logs no error' => sub {
		plan(3);

		BindingsIo_connectDev($hash);
		is ($opens[-1], 1, q[DevIo doesn't log "Can't connect" on verbose 1]);
		is ($hash->{devioLoglevel}, 3, q[DevIo logs "reappeared" on verbose 3]);
		is ((grep { $_->[0] < 3 } @logs), 0, q[nothing below verbose 3]);
	};

	subtest 'refused connection while fhempy starts is no error' => sub {
		plan(2);

		@logs = ();
		BindingsIo_Callback($hash, q[127.0.0.1: Connection refused (111)]);
		BindingsIo_Callback($hash, q[connect to http://127.0.0.1:15733 timed out]);
		is ((grep { $_->[0] < 3 } @logs), 0, q[no error within the grace time]);
		is (scalar(@logs), 2, q[attempts are still logged on verbose 3]);
	};

	subtest 'still unreachable after the grace time is an error, once' => sub {
		plan(2);

		@logs = ();
		$hash->{".connectStart"} = time - 3600;
		BindingsIo_Callback($hash, q[127.0.0.1: Connection refused (111)]);
		BindingsIo_Callback($hash, q[127.0.0.1: Connection refused (111)]);
		my @errors = grep { $_->[0] == 1 } @logs;
		is (scalar(@errors), 1, q[one error]);
		like ($errors[0][1], qr/ERROR during connection setup/, q[error text]);
	};

	subtest 'connected: next connection loss starts a new grace time' => sub {
		plan(3);

		$hash->{".connectStart"} = time - 3600;
		BindingsIo_doInit($hash);
		ok (!defined($hash->{devioLoglevel}), q[DevIo logs a later disconnect on verbose 1 again]);
		ok (!defined($hash->{".connectStart"}), q[grace time reset]);
		@logs = ();
		BindingsIo_Callback($hash, q[127.0.0.1: Connection refused (111)]);
		is ((grep { $_->[0] < 3 } @logs), 0, q[fhempy restart is no error]);
	};

	RemoveInternalTimer($hash);
	CommandDelete(undef, $deviceName);

	done_testing();
	exit(0);

},'' );

1;
