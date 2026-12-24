"""runs the Perl code of mqtt_switch with a few FHEM functions replaced"""

import shutil
import subprocess

import pytest

from fhempy.lib.esphome_device import mqtt_switch

HARNESS = r"""
use strict; use warnings;
our %defs = (
  MQTT2_plug => { TYPE => 'MQTT2_DEVICE' },
  tv => { TYPE => 'MQTT2_DEVICE' },
  esp => { TYPE => 'fhempy', FHEMPYTYPE => 'esphome_device' },
  lamp => { TYPE => 'dummy' },
);
our %attrs = (
  MQTT2_plug => { readingList => "esp\\-1:plug\\-a/switch/relay/state:.* relay",
                  alias => 'Coffee maker', room => 'Kitchen', icon => 'x' },
  tv => { readingList => 'tv\-plug\-a/status:.* status' },
);
our (@timers, @calls);
sub AttrVal { my ($d, $a, $v) = @_; $attrs{$d}{$a} // $v }
sub ReadingsVal { 'AA:BB:CC:00:11:22' }
sub Log3 { push @calls, "log $_[2]" }
sub gettimeofday { 0 }
sub InternalTimer { push @timers, $_[1] }
sub CommandDelete { push @calls, "delete $_[1]"; undef }
sub CommandAttr { push @calls, "attr $_[1]"; undef }
sub CommandRename { push @calls, "rename $_[1]"; undef }
local $/;
my $ret = eval <STDIN>; die $@ if $@;
$_->() for @timers;
print join("\n", $ret, @calls);
"""


def run(command):
    if shutil.which("perl") is None:
        pytest.skip("perl not installed")
    # BindingsIo gets ;; as FHEM's escaped ;
    result = subprocess.run(
        ["perl", "-e", HARNESS],
        input=command,
        capture_output=True,
        check=True,
        text=True,
    )
    assert result.stderr == ""
    return result.stdout.split("\n")


def test_find_compares_the_whole_name():
    assert run(mqtt_switch.find_cmd(["plug-a", "other"])) == ["plug-a=MQTT2_plug"]
    assert run(mqtt_switch.find_cmd(["plug"])) == [""]


def test_replace_takes_over_name_and_attributes():
    assert run(mqtt_switch.replace_cmd("esp", "MQTT2_plug")) == [
        "",
        "delete MQTT2_plug",
        "attr esp alias Coffee maker",
        "attr esp room Kitchen",
        "rename esp MQTT2_plug",
    ]


def test_replace_deletes_only_mqtt_devices():
    result = run(mqtt_switch.replace_cmd("esp", "lamp"))
    assert result == ["lamp is no MQTT2_DEVICE (anymore)"]


def test_native_device_by_mac_address():
    assert run(mqtt_switch.exists_cmd("AABBCC001122")) == ["esp"]
    assert run(mqtt_switch.exists_cmd("AABBCC001133")) == [""]
