#!/usr/bin/env perl
use strict;
use warnings;
use Encode;
use Test2::V0;
use Test2::Tools::Compare qw{is};
our %defs;

InternalTimer(time()+0.5, sub {
	plan(6);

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

	exit(0);
}, 0);

1;
