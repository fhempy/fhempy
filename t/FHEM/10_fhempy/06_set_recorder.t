#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is like};
our %defs;
our %modules;

InternalTimer(time()+0.5, sub {
	plan(17);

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

	CommandDefine(undef, q[hb fhempy habits]);
	CommandDefine(undef, q[lamp dummy]);
	CommandAttr(undef, q[lamp setList on off]);
	CommandDefine(undef, q[sensor dummy]);
	my $hash = $defs{hb};

	is(fhempy_setEventRecorder(q[hb], 1, q[]), U(), q[event recorder starts]);
	is(fhempy_setSetRecorder(q[hb], 1), U(), q[set recorder starts]);

	# a user in FHEMWEB (CommandSet with client)
	my $client = { TYPE => q[FHEMWEB], NAME => q[WEB_1] };
	CommandSet($client, q[lamp on]);
	my @sets = @{fhempy_sharedRecord($hash)->{sets}{hb} // []};
	is([map { [$_->[1], $_->[2], $_->[3], $_->[4]] } @sets],
	   [[q[lamp], q[on], q[user], q[FHEMWEB]]], q[set of a client is a user action]);
	is($sets[0][5], q[WEB_1], q[the client is recorded]);

	# a notify: no client, the notify module is found in the caller frames
	CommandDefine(undef, q[n1 notify sensor:motion set lamp off]);
	delete fhempy_sharedRecord($hash)->{sets}{hb};
	CommandSet(undef, q[sensor motion]);
	@sets = @{fhempy_sharedRecord($hash)->{sets}{hb} // []};
	is([map { [$_->[1], $_->[2], $_->[3], $_->[4]] } @sets],
	   [[q[sensor], q[motion], q[auto], q[]], [q[lamp], q[off], q[auto], q[notify]]],
	   q[set of a notify is an automation]);
	is([@{$sets[1]}[5, 6]], [q[n1], q[sensor: motion]],
	   q[the notify and the event which started it are recorded]);

	# a command of a fhempy device (e.g. a tap on the dashboard) via BindingsIo
	delete fhempy_sharedRecord($hash)->{sets}{hb};
	{
		no warnings 'redefine';
		local *main::DevIo_SimpleWrite = sub { return undef; };
		BindingsIo_processCommand($defs{fhempy_local}, {
			msgtype => q[command], NAME => q[tablets], awaitId => 1,
			command => q[CommandSet(undef, 'lamp on')] });
	}
	@sets = @{fhempy_sharedRecord($hash)->{sets}{hb} // []};
	is([map { [$_->[1], $_->[3], $_->[4]] } @sets], [[q[lamp], q[fhempy], q[tablets]]],
	   q[set of a fhempy device is attributed to it]);
	is($sets[0][5], q[tablets], q[the fhempy device is recorded as origin]);

	# queries are no actions
	delete fhempy_sharedRecord($hash)->{sets}{hb};
	CommandSet($client, q[lamp ?]);
	is(fhempy_sharedRecord($hash)->{sets}{hb}, U(), q[set ? is not recorded]);

	@written = ();
	CommandSet($client, q[lamp off]);
	fhempy_sendRecordedEvents($hash);
	my @sent = grep { $_->[1] eq q[recorded] } @written;
	is(scalar(@sent), 1, q[events and sets in one message]);
	is($sent[0][4]{hb}[0][1], q[lamp], q[sets of each recorder are the third argument]);
	ok((grep { $_->[2] eq q[state: off] || $_->[2] eq q[off] } @{$sent[0][2]}), q[the event of the set is sent too]);

	# existing automations
	is(fhempy_habitsCovered(q[sensor], q[motion], q[lamp]), q[n1], q[notify covers sensor -> lamp]);
	is(fhempy_habitsCovered(q[sensor], q[motion], q[other]), q[], q[no automation for other devices]);
	CommandDefine(undef, q[t1 at *22:30:00 set lamp off]);
	is(fhempy_habitsCovered(q[], q[], q[lamp], q[22:40]), q[t1], q[at near the time covers a time rule]);

	my $devices = fhempy_habitsDevices(q[lamp]);
	is($devices->{lamp}[4], q[on off], q[set commands of a switch]);

	fhempy_setSetRecorder(q[hb], 0);
	CommandSet($client, q[lamp on]);
	is(fhempy_sharedRecord($hash)->{sets}{hb}, U(), q[no sets after stop]);

	exit(0);
}, 0);

1;
