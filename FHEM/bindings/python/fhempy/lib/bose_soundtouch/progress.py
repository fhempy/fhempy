"""Progress of the switch over, shown as list of steps in the tile of
autodiscovery and on the device page (www/fhempy/bose_soundtouch.js, which
has the texts in the language of the browser)."""

import json
import time

from .. import fhem
from ..core.replace_device import replace_cmd

# number of finished steps: device taken over, presets saved, speaker
# restarted, presets checked
STEPS = {"connect": 1, "presets": 1, "restart": 2, "check": 3, "done": 4}
# the speaker needs about a minute for the restart
RESTART_TIME = 300
CONNECT_TIME = 60
# how long the device page shows the result
SHOW_RESULT = 1800
# attributes and readings BOSEST doesn't know
OWN_ATTRIBUTES = ("local_cloud", "cloud_port", "tts_device")
OWN_READINGS = ("cloud_setup", "other_cloud", "cloud", "account")
MAIN_KEY = "bose_soundtouch_bosest_main"


def origin_key(device_id):
    """FHEM key which remembers that the speaker was a BOSEST device"""
    return f"bose_soundtouch_bosest_{device_id}"


class Progress:
    def __init__(self):
        self.phase = "connect"
        # switched over since fhempy runs, not only connected again
        self.started = False
        self.error = ""
        self.detail = ""
        self.note = ""
        self.presets = {}
        # the speaker was a BOSEST device, other speakers which still are
        self.from_bosest = False
        self.left = []
        self._since = time.monotonic()
        self._failed_at = 1

    def set(self, phase, error="", detail=""):
        self.phase = phase
        self.error = error
        self.detail = detail
        self._since = time.monotonic()

    def start(self):
        self.started = True
        self.note = ""
        self.presets = {}
        self.set("presets")

    def fail(self, error, detail=""):
        """error: key of the text in bose_soundtouch.js"""
        done = STEPS.get(self.phase, self._failed_at)
        self.set("failed", error, detail)
        self._failed_at = done

    def status(self):
        """what the browser shows"""
        age = time.monotonic() - self._since
        phase, error, done = self.phase, self.error, STEPS.get(self.phase, 1)
        if phase == "failed":
            done = self._failed_at
        elif phase == "restart" and age > RESTART_TIME:
            phase, error = "failed", "not_back"
        elif phase == "connect" and age > CONNECT_TIME:
            phase, error = "failed", "offline"
        # without a switch over in this run there is nothing to tell on the
        # device page, e.g. after every start of fhempy
        visible = self.started or self.phase == "failed"
        if phase == "done" and age > SHOW_RESULT:
            visible = False
        return {
            "phase": phase,
            "done": done,
            "error": error,
            "detail": self.detail,
            "note": self.note,
            "presets": self.presets,
            "bosest": self.from_bosest,
            "left": self.left,
            "seconds": int(age),
            "visible": visible,
        }


def origin_cmd(device_id):
    """Perl code: JSON with the BOSEST past of the speaker and the speakers
    which are still BOSEST devices"""
    return (
        f"my ($e, $v) = getKeyValue({fhem.perlString(origin_key(device_id))});; "
        "toJSON({bosest => ($v ? 'yes' : 'no'), left => [sort grep { "
        "($main::defs{$_}{TYPE} // '') eq 'BOSEST' && "
        "($main::defs{$_}{DEVICEID} // '0') ne '0' } keys %main::defs]});;"
    )


def remember_cmd(device_id):
    """Perl code run after the switch over"""
    return f"setKeyValue({fhem.perlString(origin_key(device_id))}, 'yes');; "


def remember_main_cmd():
    """Perl code run before the BOSEST main device $d is deleted"""
    return (
        f"setKeyValue({fhem.perlString(MAIN_KEY)}, toJSON({{name => $d, "
        "attr => $main::attr{$d} // {}}));; "
    )


def back_cmd(name, device_id):
    """Perl code: the device $name is a BOSEST device again. Returns an
    error or ''."""
    own = " ".join(OWN_ATTRIBUTES)
    readings = " ".join(OWN_READINGS)
    return (
        f"delete $main::attr{{{fhem.perlString(name)}}}{{$_}} foreach (qw({own}));; "
        f"delete $main::defs{{{fhem.perlString(name)}}}{{READINGS}}{{$_}} "
        f"foreach (qw({readings}));; "
        # BOSEST doesn't take a speaker its main device ignores
        "foreach my $d (sort keys %main::defs) { "
        "next if (($main::defs{$d}{TYPE} // '') ne 'BOSEST');; "
        "my $ig = AttrVal($d, 'ignoreDeviceIDs', '');; next if ($ig eq '');; "
        f"my $new = join(',', grep {{ $_ ne {fhem.perlString(device_id)} }} "
        "split(',', $ig));; next if ($new eq $ig);; "
        "$new eq '' ? CommandDeleteAttr(undef, \"$d ignoreDeviceIDs\") : "
        'CommandAttr(undef, "$d ignoreDeviceIDs $new");; } '
        f"setKeyValue({fhem.perlString(origin_key(device_id))}, undef);; "
        + replace_cmd(name, "fhempy", f"BOSEST {device_id}")
    )


def main_missing_cmd():
    """Perl code: the stored BOSEST main device (JSON) if there is none"""
    return (
        "my @m = grep { ($main::defs{$_}{TYPE} // '') eq 'BOSEST' && "
        "($main::defs{$_}{DEVICEID} // '0') eq '0' } keys %main::defs;; "
        f"my ($e, $v) = getKeyValue({fhem.perlString(MAIN_KEY)});; "
        "@m ? 'exists' : ($v // '');;"
    )


async def restore_main(hash):
    """BOSEST finds the speakers with its main device. It was deleted with
    the last speaker, it gets its name and attributes back."""
    stored = str(await fhem.sendCommandHash(hash, main_missing_cmd()) or "")
    if stored == "exists":
        return ""
    try:
        main = json.loads(stored)
    except ValueError:
        main = {"name": "bosesystem", "attr": {}}
    name = main["name"]
    error = await fhem.CommandDefine(hash, f"{name} BOSEST")
    if error:
        return str(error)
    for attribute, value in main["attr"].items():
        if attribute != "ignoreDeviceIDs":
            await fhem.CommandAttr(hash, f"{name} {attribute} {value}")
    return ""
