#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is};
use Time::HiRes qw(time);
our %defs;

InternalTimer(time()+0.5, sub {
	plan(3);

	my $deviceName = q[fhempy_setlist];
	CommandDefine(undef, qq[$deviceName BindingsIo 10.33.11.28:15733 fhempy]);
	my $hash = $defs{$deviceName};
	RemoveInternalTimer($hash);

	CommandDefine(undef, q[setlist_dev dummy]);
	my $devhash = $defs{setlist_dev};
	$devhash->{FHEMPYTYPE} = q[helloworld];
	$devhash->{args} = [qw(setlist_dev fhempy helloworld)];
	$devhash->{argsh} = {};

	# fake an open websocket connection to a peer that never answers
	my ($reader, $writer);
	pipe($reader, $writer);
	$hash->{TCPDev} = $writer;
	$hash->{FD} = fileno($writer);
	$hash->{STATE} = q[opened];
	$hash->{connecttime} = time;
	$hash->{".lastReceived"} = time;

	subtest 'set ? while fhempy loads the device: empty list at once' => sub {
		plan(2);

		BindingsIo_Write($hash, $devhash, q[InitDefine], [qw(setlist_dev fhempy helloworld)], {});
		my $start = time;
		my $ret = BindingsIo_Write($hash, $devhash, q[Set], [qw(setlist_dev ?)], {});
		my $duration = time - $start;
		is ($ret, q[], q[empty set list]);
		ok ($duration < 0.2, qq[no roundtrip ($duration)]);
	};

	subtest 'set list sent by fhempy is used' => sub {
		plan(1);

		$devhash->{".set_default_response"} = q[Unknown argument ?, choose one of on off];
		is (BindingsIo_Write($hash, $devhash, q[Set], [qw(setlist_dev ?)], {}),
			q[Unknown argument ?, choose one of on off], q[cached set list]);
		delete $devhash->{".set_default_response"};
	};

	subtest 'loaded long ago without a set list: fhempy is asked' => sub {
		plan(1);

		$devhash->{".defineSent"} = time - 600;
		my $start = time;
		BindingsIo_Write($hash, $devhash, q[Set], [qw(setlist_dev ?)], {});
		my $duration = time - $start;
		ok ($duration > 0.3, qq[waited for fhempy ($duration)]);
	};

	exit(0);
}, 0);

1;
