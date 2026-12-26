#!/usr/bin/env perl
use strict;
use warnings;
use Test2::V0;
use Time::HiRes ();
our %defs;
our %modules;
our %fhempy_spikes;

# Another measurement wraps the same functions of FHEM while the doctor
# measures: none of them may call itself afterwards, and the one of the doctor
# has to end.
my @functions = qw(CallFn DoTrigger HandleTimeout);
my (%orig, %other);

sub current {
	no strict 'refs';
	return map { $_ => \&{"main::$_"} } @functions;
}

sub install {
	my (%subs) = @_;
	no strict 'refs';
	no warnings qw(redefine prototype);
	*{"main::$_"} = $subs{$_} foreach (keys %subs);
}

# wrappers of somebody else which only pass on
sub wrapOther {
	%other = current();
	my %new;
	foreach my $fn (@functions) {
		my $before = $other{$fn};
		$new{$fn} = sub { return $before->(@_) };
		&Scalar::Util::set_prototype($new{$fn}, prototype($before));
	}
	install(%new);
}

InternalTimer(time()+0.5, sub {
	plan(8);
	%orig = current();

	CommandDefine(undef, q[fhempy_local BindingsIo 10.33.11.27:15733 fhempy]);
	RemoveInternalTimer($defs{fhempy_local});
	$modules{BindingsIo}{WriteFn} = sub { return undef; };
	{
		no warnings 'redefine';
		*main::DevIo_IsOpen = sub { return 1; };
	}
	CommandDefine(undef, q[doc fhempy doctor]);
	CommandDefine(undef, q[sensor dummy]);

	# the other one starts later and ends later
	fhempy_measureSpikes(q[doc], 100);
	wrapOther();
	fhempy_spikeFinish();
	install(%other);
	isnt({ current() }, \%orig, q[wrappers of the doctor are left over]);
	is(fhempy_measureSpikes(q[doc], 100), U(), q[next measurement starts]);
	{
		local $SIG{__WARN__} = sub { die $_[0] if ($_[0] =~ /Deep recursion/); };
		is(eval { DoTrigger(q[sensor], q[on]); 1 }, 1, q[events don't call themselves]);
	}
	fhempy_spikeFinish();
	is({ current() }, \%orig, q[the functions of FHEM are back]);

	# the other one starts first and ends first: the doctor is cut off
	wrapOther();
	is(fhempy_measureSpikes(q[doc], 0.5), U(), q[measurement starts]);
	install(%other);
	is($fhempy_spikes{active}, 1, q[still running]);
	InternalTimer(Time::HiRes::time() + 6, sub {
		is($fhempy_spikes{active}, 0, q[ends by itself]);
		is({ current() }, \%orig, q[the functions of FHEM are still there]);
		exit(0);
	}, undef);
}, 0);

1;
