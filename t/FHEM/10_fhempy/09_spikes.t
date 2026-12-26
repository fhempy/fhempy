#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Time::HiRes ();
our %defs;
our %modules;

# keeps the CPU busy
sub busy {
	my ($ms) = @_;
	my $end = Time::HiRes::clock_gettime(Time::HiRes::CLOCK_PROCESS_CPUTIME_ID()) + $ms / 1000;
	1 while (Time::HiRes::clock_gettime(Time::HiRes::CLOCK_PROCESS_CPUTIME_ID()) < $end);
	return undef;
}

sub finished {
	my $result = fhempy_spikeResult();
	is($defs{doc}{READINGS}{spikes_measured}{VAL}, $result->{spikes}, q[reading tells the end]);
	is(\&main::CallFn, $main::orig{CallFn}, q[CallFn is back]);
	is(\&main::DoTrigger, $main::orig{DoTrigger}, q[DoTrigger is back]);
	is(\&main::HandleTimeout, $main::orig{HandleTimeout}, q[HandleTimeout is back]);

	my $causes = $result->{causes};
	ok($causes->{poller}{spikes} >= 1, q[timer of a device]);
	ok($causes->{sensor}{spikes} >= 1, q[events of a device]);
	ok($causes->{sensor}{workers}{n_slow} > 70, q[the notify needs the time]);
	is($causes->{n_slow}, U(), q[the notify isn't the cause]);
	is($causes->{quiet}, U(), q[short work is no spike]);
	is($causes->{idle}, U(), q[a timer due at the same time isn't blamed]);
	is($main::removed, 0, q[timer removed by another one doesn't run]);
	is($result->{web}, 1, q[an open page is counted separately]);
	is($causes->{WEB}, U(), q[and is no cause]);
	ok($result->{cpu} > 0, q[CPU time]);
	exit(0);
}

our (%orig, $removed);
$removed = 0;

InternalTimer(time()+0.5, sub {
	plan(19);
	%orig = (CallFn => \&main::CallFn, DoTrigger => \&main::DoTrigger, HandleTimeout => \&main::HandleTimeout);

	CommandDefine(undef, q[fhempy_local BindingsIo 10.33.11.27:15733 fhempy]);
	RemoveInternalTimer($defs{fhempy_local});
	$modules{BindingsIo}{WriteFn} = sub { return undef; };
	{
		no warnings 'redefine';
		*main::DevIo_IsOpen = sub { return 1; };
	}
	CommandDefine(undef, q[doc fhempy doctor]);
	CommandDefine(undef, qq[$_ dummy]) foreach (qw(sensor poller idle quiet));
	CommandDefine(undef, q[n_slow notify sensor:temperature.* {busy(80)}]);

	is(fhempy_measureSpikes(q[missing], 1), q[Unknown device missing], q[needs its device]);
	is(fhempy_measureSpikes(q[doc], 3), U(), q[measurement started]);
	is(fhempy_measureSpikes(q[doc], 3), q[running], q[only one at a time]);
	is(prototype(\&main::CallFn), prototype($orig{CallFn}), q[prototype kept]);
	is([CallFn(q[sensor], q[MissingFn])], [$orig{CallFn}->(q[sensor], q[MissingFn])], q[return value kept]);

	my $now = Time::HiRes::time();
	# due at the same time: each device has its own share
	InternalTimer($now + 0.3, sub { RemoveInternalTimer($defs{quiet}, q[neverRun]); busy(5) }, $defs{idle});
	InternalTimer($now + 0.3, q[neverRun], $defs{quiet});
	InternalTimer($now + 0.3, sub { busy(100) }, $defs{poller});
	InternalTimer($now + 0.7, sub { CommandSetReading(undef, q[sensor temperature 21]) }, undef);
	InternalTimer($now + 1.2, sub { busy(10) }, $defs{quiet});
	$modules{FHEMWEB}{TestFn} = sub { busy(100) };
	CommandDefine(undef, q[WEB FHEMWEB 18083]);
	InternalTimer($now + 1.6, sub { CallFn(q[WEB], q[TestFn], $defs{WEB}) }, undef);
	InternalTimer($now + 3.6, sub { finished() }, undef);
}, 0);

sub neverRun { $removed++; return undef; }

1;
