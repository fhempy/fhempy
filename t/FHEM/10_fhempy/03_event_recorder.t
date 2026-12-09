#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is like};
our %defs;
our %modules;

InternalTimer(time()+0.5, sub {
	plan(16);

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

	CommandDefine(undef, q[tl fhempy timeline]);
	CommandDefine(undef, q[lamp dummy]);
	CommandDefine(undef, q[sensor dummy]);
	my $hash = $defs{tl};

	like(fhempy_setEventRecorder(q[tl], 1, q[(]), qr/^Invalid regexp/, q[invalid regexp is rejected]);
	is(fhempy_setEventRecorder(q[tl], 1, q[^[^:]+:(?i:rssi|linkquality): ]), U(), q[recorder starts]);
	is($hash->{NOTIFYDEV}, U(), q[events of all devices]);

	@written = ();
	CommandSet(undef, q[lamp on]);
	CommandSetReading(undef, q[sensor linkquality 120]);
	CommandSetReading(undef, q[sensor RSSI -70]);
	CommandSetReading(undef, q[sensor temperature 21.5]);
	is([grep { $_->[1] eq q[events] } @written], [], q[events are collected first]);
	my $shared = fhempy_sharedRecord($hash);
	my @queued = map { "$_->[1]|$_->[2]" } @{$shared->{events}};
	is(\@queued, [q[lamp|state: on], q[sensor|temperature: 21.5]], q[skipped events are not queued]);

	fhempy_sendRecordedEvents($hash);
	my @sent = grep { $_->[1] eq q[recorded] } @written;
	is(scalar(@sent), 1, q[one message for all events]);
	is($sent[0][3], {tl => {sensor => 2}}, q[skipped events are counted]);
	is($sent[0][5], [q[tl]], q[the recorders get them]);

	@written = ();
	CommandSetReading(undef, qq[sensor temperature $_]) for (1..1200);
	fhempy_sendRecordedEvents($hash);
	@sent = grep { $_->[1] eq q[recorded] } @written;
	is(scalar(@{$sent[0][2]}), 500, q[at most 500 events per message]);
	is(scalar(@{$shared->{events}}), 700, q[the rest waits]);
	ok($defs{fhempy_local}{".sharedRecordTimer"}, q[the rest is sent by a timer]);
	fhempy_sendRecordedEvents($hash);
	fhempy_sendRecordedEvents($hash);
	@sent = grep { $_->[1] eq q[recorded] } @written;
	is([map { scalar(@{$_->[2]}) } @sent], [500, 500, 200], q[all events are sent in order]);

	# a second recorder (habits): every event is recorded and sent once
	CommandDefine(undef, q[hb fhempy habits]);
	is(fhempy_setEventRecorder(q[hb], 1, q[]), U(), q[second recorder starts]);
	@written = ();
	CommandSetReading(undef, q[sensor linkquality 121]);
	CommandSetReading(undef, q[sensor temperature 30]);
	fhempy_sendRecordedEvents($hash);
	@sent = grep { $_->[1] eq q[recorded] } @written;
	is([map { [$_->[1], $_->[2], $_->[3]] } grep { $_->[1] eq q[sensor] } @{$sent[0][2]}],
	   [[q[sensor], q[linkquality: 121], q[tl]], [q[sensor], q[temperature: 30], undef]],
	   q[one entry per event, with the recorders which skip it]);
	is($sent[0][5], [q[hb], q[tl]], q[for both recorders]);
	fhempy_setEventRecorder(q[hb], 0);

	fhempy_setEventRecorder(q[tl], 0);
	@written = ();
	CommandSet(undef, q[lamp off]);
	fhempy_sendRecordedEvents($hash);
	is([grep { $_->[1] =~ /^(events?|recorded)$/ } @written], [], q[no events after stop]);

	exit(0);
}, 0);

1;
