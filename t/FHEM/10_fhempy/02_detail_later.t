#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Test2::Tools::Compare qw{is like};
our %defs;
our %modules;
our %attr;

InternalTimer(time()+0.5, sub {
	plan(8);

	CommandDefine(undef, q[master BindingsIo fhempy]);
	RemoveInternalTimer($defs{master});
	delete $defs{fhempyserver_15733};

	my $answer;
	$modules{BindingsIo}{WriteFn} = sub {
		my ($io, $dev, $function) = @_;
		return $function eq q[FW_detailFn] ? $answer : undef;
	};
	CommandDefine(undef, q[my.dev fhempy helloworld]);

	is(fhempy_detailFn(q[WEB], q[my.dev], q[], undef), U(), q[nothing to wait for without a connection]);

	$defs{master}{TCPDev} = 1;
	my $page = fhempy_detailFn(q[WEB], q[my.dev], q[], undef);
	like($page, qr/<div id="fhempyPage_my-dev" class="fhempyPageLater">The page is being prepared/, q[late page has a placeholder]);
	like($page, qr/\{fhempy_detailAgain\("my\.dev"\)\}/, q[late page is asked for again]);
	$attr{global}{language} = q[DE];
	like(fhempy_detailFn(q[WEB], q[my.dev], q[], undef), qr/Die Seite wird vorbereitet/, q[placeholder in German]);
	is(fhempy_detailAgain(q[my.dev]), q[], q[still no answer]);

	$answer = q[<div>page</div>];
	is(fhempy_detailAgain(q[my.dev]), $answer, q[page is delivered as soon as fhempy answers]);
	is(fhempy_detailFn(q[WEB], q[my.dev], q[], undef), $answer, q[page in time is shown directly]);
	is(fhempy_detailAgain(q[global]), q[], q[only fhempy devices are asked]);

	delete $defs{master}{TCPDev};
	exit(0);
}, 0);

1;
