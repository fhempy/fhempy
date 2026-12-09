#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is};
use Time::HiRes qw(time);
our %defs;

InternalTimer(time()+0.5, sub {
	plan(3);

	my $deviceName = q[fhempy_getlist];
	CommandDefine(undef, qq[$deviceName BindingsIo 10.33.11.29:15733 fhempy]);
	my $hash = $defs{$deviceName};
	RemoveInternalTimer($hash);

	CommandDefine(undef, q[getlist_dev dummy]);
	my $devhash = $defs{getlist_dev};
	$devhash->{FHEMPYTYPE} = q[helloworld];
	$devhash->{args} = [qw(getlist_dev fhempy helloworld)];
	$devhash->{argsh} = {};

	# fake an open websocket connection to a peer that never answers
	my ($reader, $writer);
	pipe($reader, $writer);
	$hash->{TCPDev} = $writer;
	$hash->{FD} = fileno($writer);
	$hash->{STATE} = q[opened];
	$hash->{connecttime} = time;
	$hash->{".lastReceived"} = time;

	subtest 'get list sent by fhempy: no roundtrip' => sub {
		plan(3);

		BindingsIo_processCommand($hash, {msgtype => q[get_update], NAME => q[getlist_dev], get_default_response => q[Unknown argument ?, choose one of status:noArg]});
		my $start = time;
		is (BindingsIo_Write($hash, $devhash, q[Get], [qw(getlist_dev ?)], {}),
			q[Unknown argument ?, choose one of status:noArg], q[cached get list]);
		ok (time - $start < 0.2, q[answered at once]);

		BindingsIo_processCommand($hash, {msgtype => q[get_update], NAME => q[getlist_dev], get_default_response => q[]});
		is (BindingsIo_Write($hash, $devhash, q[Get], [qw(getlist_dev ?)], {}), q[], q[no gets]);
	};

	subtest 'Define forgets the get list, empty list while fhempy loads' => sub {
		plan(3);

		BindingsIo_Write($hash, $devhash, q[InitDefine], [qw(getlist_dev fhempy helloworld)], {});
		is ($devhash->{".get_default_response"}, U(), q[get list deleted]);
		my $start = time;
		is (BindingsIo_Write($hash, $devhash, q[Get], [qw(getlist_dev ?)], {}), q[], q[empty list]);
		ok (time - $start < 0.2, q[no roundtrip while loading]);
	};

	subtest 'loaded long ago without a get list: fhempy is asked' => sub {
		plan(1);

		$devhash->{".defineSent"} = time - 600;
		my $start = time;
		BindingsIo_Write($hash, $devhash, q[Get], [qw(getlist_dev ?)], {});
		ok (time - $start > 0.3, q[waited for fhempy]);
	};

	exit(0);
}, 0);

1;
