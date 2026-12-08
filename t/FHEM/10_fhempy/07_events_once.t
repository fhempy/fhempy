#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is};
our %defs;
our %modules;

InternalTimer(time()+0.5, sub {
	plan(4);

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

	CommandDefine(undef, q[bridge fhempy matter_bridge]);
	CommandDefine(undef, q[rules fhempy doif_editor]);
	CommandDefine(undef, q[heating fhempy heating_control]);
	CommandDefine(undef, q[lamp dummy]);
	fhempy_setEventDevices($_, q[lamp]) foreach (qw(bridge rules heating));

	@written = ();
	CommandSet(undef, q[lamp on]);
	is([grep { $_->[1] eq q[event] } @written], [[q[lamp], q[event], q[state: on]]],
		q[three listening fhempy devices, the event is sent once]);

	@written = ();
	CommandSet(undef, q[lamp off]);
	CommandSet(undef, q[lamp off]);
	is(scalar(grep { $_->[1] eq q[event] } @written), 2, q[every trigger is sent]);

	# a device defined again counts its triggers from 1 again
	CommandDelete(undef, q[lamp]);
	CommandDefine(undef, q[lamp dummy]);
	fhempy_setEventDevices($_, q[lamp]) foreach (qw(bridge rules));
	@written = ();
	CommandSet(undef, q[lamp on]);
	is(scalar(grep { $_->[1] eq q[event] } @written), 1, q[first trigger of a new device is sent]);

	fhempy_setEventDevices($_, q[]) foreach (qw(bridge rules));
	@written = ();
	CommandSet(undef, q[lamp off]);
	is([grep { $_->[1] eq q[event] } @written], [[q[lamp], q[event], q[state: off]]],
		q[still sent while one fhempy device listens]);

	exit(0);
}, 0);

1;
