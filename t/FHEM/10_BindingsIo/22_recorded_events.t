#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is};
use JSON::PP ();
use Time::HiRes qw(time);
our %defs;

# 10_fhempy.pm sends the shared event record of timeline/habits with the
# function "recorded": it must reach fhempy as an event message without a
# reply, not as a function call of the sending device
InternalTimer(time()+0.5, sub {
	plan(4);

	my $deviceName = q[fhempy_recorded];
	CommandDefine(undef, qq[$deviceName BindingsIo 10.33.11.29:15733 fhempy]);
	my $hash = $defs{$deviceName};
	RemoveInternalTimer($hash);

	CommandDefine(undef, q[recorder_dev dummy]);
	my $devhash = $defs{recorder_dev};
	$devhash->{FHEMPYTYPE} = q[timeline];
	$devhash->{args} = [qw(recorder_dev fhempy timeline)];
	$devhash->{argsh} = {};

	my ($reader, $writer);
	pipe($reader, $writer);
	$hash->{TCPDev} = $writer;
	$hash->{FD} = fileno($writer);
	$hash->{STATE} = q[opened];
	$hash->{".lastReceived"} = time;

	my @sent;
	{
		no warnings 'redefine';
		local *main::BindingsIo_SimpleWrite = sub { push @sent, JSON::PP::decode_json($_[1]) };
		local *main::BindingsIo_readWebsocketMessage = sub { die 'events must not wait for a reply' };
		my $args = [[[q[1.000], q[lamp], q[state: on]]], {}, {}, [q[recorder_dev]]];
		my $ret = eval { BindingsIo_Write($hash, $devhash, q[recorded], $args, {}) };
		is ($@, q[], q[FHEM doesn't wait for a reply]);
		is ($ret, U(), q[nothing returned]);
	}
	is (scalar(@sent), 1, q[one message sent]);
	is ($sent[0]{msgtype}, q[recorded], q[sent as recorded event message, not as function]);

	CommandDelete(undef, q[recorder_dev]);
	$hash->{TCPDev} = undef;
	close($writer);
	close($reader);
	CommandDelete(undef, $deviceName);

	done_testing();
	exit(0);
},'');

1;
