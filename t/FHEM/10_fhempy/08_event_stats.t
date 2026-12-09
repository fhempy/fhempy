#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is like};
our %defs;
our %modules;

InternalTimer(time()+0.5, sub {
	plan(12);

	CommandDefine(undef, q[fhempy_local BindingsIo 10.33.11.27:15733 fhempy]);
	RemoveInternalTimer($defs{fhempy_local});

	my @written;
	$modules{BindingsIo}{WriteFn} = sub {
		my ($io, $dev, $function, $a, $h) = @_;
		push @written, [$dev->{NAME}, $function, @$a];
		return undef;
	};
	{
		no warnings 'redefine';
		*main::DevIo_IsOpen = sub { return 1; };
	}

	CommandDefine(undef, q[doc fhempy doctor]);
	CommandDefine(undef, q[sensor dummy]);
	CommandDefine(undef, q[n_temp notify sensor:temperature.* {1}]);
	my $hash = $defs{doc};

	fhempy_setEventDevices(q[doc], q[global,doc]);
	is(fhempy_eventStats(q[doc]), U(), q[nothing counted before]);
	is(fhempy_setEventStats(q[doc], 3600), U(), q[counting started]);
	is($hash->{NOTIFYDEV}, U(), q[all devices are counted]);

	@written = ();
	CommandSetReading(undef, q[sensor rssi -60]);
	CommandSetReading(undef, q[sensor rssi -60]);
	CommandSetReading(undef, q[sensor rssi -60]);
	CommandSetReading(undef, q[sensor temperature 21]);
	CommandSetReading(undef, q[sensor temperature 22]);
	is([grep { $_->[0] eq q[sensor] } @written], [], q[events of other devices are not sent to fhempy]);

	my $stats = fhempy_eventStats(q[doc], 1);
	is($stats->{devices}{sensor}, {rssi => [3, 2], temperature => [2, 0]}, q[events and repeated values counted]);
	ok($stats->{seconds} >= 0, q[seconds since start]);

	CommandSetReading(undef, q[sensor rssi -60]);
	is(fhempy_eventStats(q[doc])->{devices}{sensor}, {rssi => [1, 1]}, q[after reset counted again, last value kept]);

	my $users = fhempy_eventUsers(q[sensor]);
	my $dev = $users->{devices}{sensor};
	is($dev->{readings}{rssi}, q[-60], q[current values]);
	ok((grep { $_ eq q[n_temp] } @{$dev->{users}}), q[notify gets the events]);
	is($users->{users}{n_temp}{REGEXP}{REGEXP}, q[sensor:temperature.*], q[regexp of the notify]);

	is(fhempy_setEventStats(q[doc], 0), U(), q[counting stopped]);
	like($hash->{NOTIFYDEV}, qr/doc/, q[listens to its devices again]);

	exit(0);
}, 0);

1;
