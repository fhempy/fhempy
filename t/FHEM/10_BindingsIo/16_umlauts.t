#!/usr/bin/env perl
use strict;
use warnings;
use Encode;
use Test2::V0;
use Test2::Tools::Compare qw{is};
our %defs;

InternalTimer(time()+0.5, sub {
	plan(9);

	# loads the module
	CommandDefine(undef, q[fhempy_umlauts BindingsIo 10.33.11.27:15733 fhempy]);
	RemoveInternalTimer($defs{fhempy_umlauts});

	subtest 'byte strings joined with characters are not encoded twice' => sub {
		plan(1);
		# Perl upgrades the UTF-8 bytes when they are joined with a wide character
		my $mixed = qq[K\xc3\xbcche ] . qq[\x{20ac}];
		my $json = BindingsIo_encodeJson({v => $mixed});
		is ($json, qq[{"v":"K\xc3\xbcche \xe2\x82\xac"}], q[umlaut and euro sign as UTF-8]);
	};

	subtest 'to_json result of FHEM code with one wide character reading' => sub {
		plan(1);
		# e.g. code which collects readings and attributes of all devices
		my $ret = JSON::to_json({room => qq[K\xc3\xbcche], state => qq[\x{2600}]}, {canonical => 1});
		my $json = BindingsIo_encodeJson({returnval => $ret});
		is (JSON->new->utf8->decode($json)->{returnval}, Encode::decode("UTF-8", qq[{"room":"K\xc3\xbcche","state":"\xe2\x98\x80"}]), q[room not encoded twice]);
	};

	subtest 'other strings of a message stay intact' => sub {
		plan(1);
		my $upgraded = qq[K\xc3\xbcche];
		utf8::upgrade($upgraded);
		my $json = BindingsIo_encodeJson({args => [$upgraded, qq[\x{263a}]]});
		is ($json, qq[{"args":["K\xc3\xbcche","\xe2\x98\xba"]}], q[no double encoding]);
	};

	subtest 'characters are encoded once' => sub {
		plan(1);
		my $chars = Encode::decode("UTF-8", qq[M\xc3\xbcnchen \xe2\x98\xba]);
		my $json = BindingsIo_encodeJson({v => $chars});
		is ($json, qq[{"v":"M\xc3\xbcnchen \xe2\x98\xba"}], q[character string as UTF-8]);
	};

	subtest 'numbers stay numbers' => sub {
		plan(1);
		my $json = BindingsIo_encodeJson({awaitId => 42, error => 0, v => 1.5});
		my $back = JSON->new->utf8->canonical->encode(JSON->new->utf8->decode($json));
		is ($back, q[{"awaitId":42,"error":0,"v":1.5}], q[no quotes around numbers]);
	};

	subtest 'unicode encoding: characters are sent as UTF-8' => sub {
		plan(2);
		local $main::unicodeEncoding = 1;
		my $chars = qq[K\x{fc}che];
		utf8::downgrade($chars);
		is (BindingsIo_encodeJson({v => $chars}), qq[{"v":"K\xc3\xbcche"}], q[Latin-1 range characters encoded]);
		my $wide = qq[K\x{fc}che \x{20ac}];
		is (BindingsIo_encodeJson({v => $wide}), qq[{"v":"K\xc3\xbcche \xe2\x82\xac"}], q[wide characters encoded]);
	};

	subtest 'unicode encoding: numbers stay numbers' => sub {
		plan(3);
		local $main::unicodeEncoding = 1;
		# as in BindingsIo_processCommand: written to the log before
		my $awaitId = int(4);
		my $log = qq[processCommand ($awaitId)];
		is (BindingsIo_encodeJson({awaitId => $awaitId}), q[{"awaitId":4}], q[no quotes, fhempy finds the reply]);
		is (BindingsIo_encodeJson({v => q[4]}), q[{"v":"4"}], q[a string stays a string]);
		is (BindingsIo_encodeJson({v => 1.5}), q[{"v":1.5}], q[not a string]);
	};

	subtest 'received text' => sub {
		plan(2);
		my $bytes = qq[{"v":"K\xc3\xbcche \xe2\x82\xac"}];
		is (BindingsIo_decodeJson($bytes)->{v}, qq[K\xc3\xbcche \xe2\x82\xac], q[UTF-8 bytes for FHEM]);
		local $main::unicodeEncoding = 1;
		is (BindingsIo_decodeJson($bytes)->{v}, qq[K\x{fc}che \x{20ac}], q[characters with unicode encoding]);
	};

	subtest 'unicode encoding: sent only once encoded' => sub {
		plan(1);
		local $main::unicodeEncoding = 1;
		my $sent;
		no warnings 'redefine';
		local *main::BindingsIo_writeFrame = sub { $sent = $_[2]; return 1; };
		BindingsIo_SimpleWrite($defs{fhempy_umlauts}, BindingsIo_encodeJson({v => qq[K\x{fc}che]}));
		is ($sent, qq[{"v":"K\xc3\xbcche"}], q[no double encoding]);
	};

	exit(0);
}, 0);

1;
