"""A small demo home and a fake FHEM which answers the Perl commands of the
dashboard module like FHEM would."""

import copy
import json
import re
import time

NOW = time.time()


def ts(minutes_ago=0):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(NOW - minutes_ago * 60))


def device(type_, room, sets="", readings=None, alias="", fhempytype="", attrs=None):
    return {
        "TYPE": type_,
        "FHEMPYTYPE": fhempytype,
        "alias": alias,
        "room": room,
        "sets": sets,
        "readings": readings or {},
        "attrs": attrs or {},
    }


DIM = "on off pct:slider,0,1,100"
BLIND = "up down stop pct:slider,0,1,100"
THERMO = "desired-temp:slider,4.5,0.5,30"

DEVICES = {
    "wz_Deckenlicht": device(
        "HUEDevice",
        "Wohnzimmer",
        DIM + " rgb:colorpicker,RGB ct:colorpicker,CT,154,1,500",
        {"state": "on", "pct": "70", "rgb": "ffb070", "ct": "370"},
    ),
    "wz_Stehlampe": device(
        "dummy", "Wohnzimmer", "on off", {"state": "on"}, alias="Stehlampe"
    ),
    "wz_Leselampe": device("dummy", "Wohnzimmer", "on off", {"state": "off"}),
    "wz_Fernseher": device(
        "dummy",
        "Wohnzimmer",
        "on off",
        {"state": "off", "power": "0"},
        attrs={"genericDeviceType": "outlet"},
        alias="Fernseher",
    ),
    "wz_Rollladen": device(
        "dummy", "Wohnzimmer", BLIND, {"pct": "60"}, alias="Rollladen Terrasse"
    ),
    "wz_Heizung": device(
        "CUL_HM",
        "Wohnzimmer",
        THERMO,
        {"desired-temp": "22.0", "measured-temp": "21.3", "humidity": "48", "actuator": "35"},
        alias="Heizung",
    ),
    "wz_Fenster": device(
        "dummy", "Wohnzimmer", "", {"contact": "open"}, alias="Fenster Garten"
    ),
    "wz_Bewegung": device(
        "dummy", "Wohnzimmer", "", {"motion": "nomotion"}, alias="Bewegung Wohnzimmer"
    ),
    "wz_Szenen": device(
        "LightScene", "Wohnzimmer", "scene:Filmabend,Gemütlich,Hell", {"state": "Hell"}
    ),
    "ku_Licht": device("dummy", "Küche", "on off", {"state": "on"}, alias="Licht Küche"),
    "ku_Kaffeemaschine": device(
        "dummy",
        "Küche",
        "on off",
        {"state": "on", "power": "1180"},
        attrs={"genericDeviceType": "outlet"},
        alias="Kaffeemaschine",
    ),
    "ku_Rauchmelder": device(
        "dummy", "Küche", "alarmTest", {"smoke": "false", "battery": "ok"}, alias="Rauchmelder Küche"
    ),
    "ku_Wasser": device("dummy", "Küche", "", {"water_leak": "dry"}, alias="Wassermelder Spüle"),
    "Alarmanlage": device(
        "dummy", "", "armAway armHome disarm", {"state": "disarmed"}, alias="Alarmanlage"
    ),
    "ku_Fenster": device("dummy", "Küche", "", {"contact": "closed"}, alias="Fenster Küche"),
    "ku_Klima": device(
        "dummy",
        "Küche",
        "",
        {"temperature": "22.4", "humidity": "51", "co2": "1650"},
        alias="Klima Küche",
    ),
    "sz_Licht": device("dummy", "Schlafzimmer", DIM, {"state": "off", "pct": "0"}, alias="Nachtlicht"),
    "sz_Rollladen": device("dummy", "Schlafzimmer", BLIND, {"pct": "0"}, alias="Rollladen"),
    "sz_Heizung": device(
        "CUL_HM",
        "Schlafzimmer",
        THERMO,
        {"desired-temp": "18.0", "measured-temp": "18.4"},
        alias="Heizung",
    ),
    "bad_Fenster": device("dummy", "Bad", "", {"state": "tilted"}, alias="Fenster Bad"),
    "bad_Heizung": device(
        "CUL_HM",
        "Bad",
        THERMO,
        {"desired-temp": "23.0", "measured-temp": "22.1", "battery": "low"},
        alias="Heizung Bad",
    ),
    "fl_Licht": device("dummy", "Flur", DIM, {"state": "on", "pct": "40"}, alias="Licht Flur"),
    "fl_Haustuer": device(
        "dummy", "Flur", "lock unlock", {"lock": "locked"}, alias="Haustür"
    ),
    "Briefkasten": device("dummy", "", "on off", {"state": "on"}),
    "fl_Klingel": device("dummy", "Flur", "", {"state": "idle"}, alias="Klingel"),
    "ga_Licht": device("dummy", "Garten", "on off", {"state": "off"}, alias="Licht Terrasse"),
    "ga_Pumpe": device(
        "dummy",
        "Garten",
        "on off",
        {"state": "off"},
        attrs={"genericDeviceType": "outlet"},
        alias="Teichpumpe",
    ),
    "ga_Aussen": device("dummy", "Garten", "", {"temperature": "9.2"}, alias="Außentemperatur"),
    "ga_Steckdose": device(
        "dummy",
        "Garten",
        "on off",
        {"state": "off", "availability": "offline"},
        alias="Steckdose Gartenhaus",
    ),
    "rr_Anna": device("ROOMMATE", "", "", {"state": "home"}, alias="Anna"),
    "rr_Max": device("ROOMMATE", "", "", {"state": "home"}, alias="Max"),
    "rr_Lea": device("ROOMMATE", "", "", {"state": "absent"}, alias="Lea"),
    "Wetter": device(
        "fhempy",
        "",
        "",
        {
            "cur_temperature": "9",
            "cur_weather": "Leicht bewölkt",
            "next_days_0_max_temp": "13",
            "next_days_0_min_temp": "4",
            **{
                f"next_days_{i}_{key}": value
                for i, (name, weather, high, low, rain) in enumerate(
                    (
                        ("Montag", "Leicht bewölkt", "13", "4", "30"),
                        ("Dienstag", "Regen", "11", "6", "90"),
                        ("Mittwoch", "Bedeckt", "10", "5", "40"),
                        ("Donnerstag", "Sonnig", "14", "3", "0"),
                        ("Freitag", "Sonnig", "15", "2", "5"),
                        ("Samstag", "Schauer", "12", "6", "70"),
                        ("Sonntag", "Leicht bewölkt", "13", "5", "20"),
                    )
                )
                if i > 0
                for key, value in (
                    ("name", name),
                    ("weather", weather),
                    ("max_temp", high),
                    ("min_temp", low),
                    ("precipitation", rain),
                )
            },
            "next_days_0_name": "Montag",
            "next_days_0_weather": "Leicht bewölkt",
            "next_days_0_precipitation": "30",
            **{
                f"next_hours_{i:02d}_{key}": value
                for i in range(24)
                for key, value in (
                    ("time", f"Mo {(17 + i) % 24:02d}:00"),
                    ("condition", "Regen" if 3 <= i < 8 else "Bewölkt"),
                    ("precipitation", "80" if 3 <= i < 8 else "10"),
                    ("temperature", str(9 - i // 3)),
                    ("windspeed", "12"),
                )
            },
        },
        fhempytype="openmeteo_weather",
    ),
    "PV": device(
        "fhempy",
        "",
        "",
        {"inverter_output_power": "3.4", "electrical_load": "1.2", "battery_soc": "82"},
        fhempytype="fusionsolar",
    ),
    "push": device("fhempy", "", "", {"message": "-"}, fhempytype="push"),
}
# minutes ago of the last change
AGES = {"wz_Fenster": 25, "bad_Fenster": 64, "ga_Aussen": 3 * 24 * 60}


class FakeFhem:
    def __init__(self, devices=None):
        self.devices = copy.deepcopy(devices or DEVICES)
        self.sets = []
        self.module = None
        # device name -> answer of FHEM to set (a failed command)
        self.fail = {}
        # devices which take a set but never report the new state
        self.silent = set()
        # devices of the module appliance_monitor: name -> (plug, .status)
        self.appliances = {}
        # every Perl code sent
        self.codes = []


        # (calendar, (start, end, summary)) of 'get <calendar> events'
        midnight = time.mktime(time.localtime(NOW)[:3] + (0, 0, 0, 0, 0, -1))
        day = 86400
        self.calendar = [
            ("Familie", (NOW + 3600, NOW + 7200, "Elternabend")),
            ("Familie", (midnight + day + 9 * 3600, midnight + day + 10 * 3600, "Zahnarzt")),
            ("Familie", (midnight, midnight + day, "Geburtstag Oma")),
            ("Familie", (midnight + 5 * day, midnight + 6 * day, "Urlaub")),
            ("Muell", (midnight + day, midnight + 2 * day, "Gelb")),
            ("Muell", (midnight + 8 * day, midnight + 9 * day, "Restmülltonne")),
            ("Muell", (midnight + 15 * day, midnight + 16 * day, "Biotonne")),
        ]

    def infos(self, names):
        result = {}
        for name in names:
            d = self.devices.get(name)
            if d is None:
                continue
            age = AGES.get(name, 90)
            result[name] = {
                "NAME": name,
                "TYPE": d["TYPE"],
                "FHEMPYTYPE": d["FHEMPYTYPE"],
                "alias": d["alias"],
                "room": d["room"],
                "sets": d["sets"],
                "readings": dict(d["readings"]),
                "times": {r: ts(age) for r in d["readings"]},
                "attrs": dict(d["attrs"]),
                "last": ts(d.get("idle_minutes", age)) if d["readings"] else "",
                "STATE": d.get("STATE", d["readings"].get("state", "")),
            }
        return result

    async def send(self, hash, code):
        self.codes.append(code)
        if "eq 'appliance_monitor'" in code:
            return "\n".join(
                f"{name}\t{plug}\t{status}"
                for name, (plug, status) in sorted(self.appliances.items())
            )
        if "my %w = map" in code:
            names = re.findall(r"'([^']+)'", code.split("foreach my $d (", 1)[1])
            return json.dumps(self.infos(names))
        match = re.search(r"^InternalVal\('([^']+)', 'STATE', ''\)$", code)
        if match:
            d = self.devices.get(match.group(1)) or {"readings": {}}
            return d.get("STATE", d["readings"].get("state", ""))
        if "TYPE=Calendar" in code:
            lines = [f"{c}|{e[0]}|{e[1]}|{e[2]}" for c, e in self.calendar]
            states = getattr(self, "calendar_states", {})
            lines += [f"#state|{c}|{state}" for c, state in states.items()]
            return "\n".join(lines)
        if "devspec2array" in code:
            names = sorted(self.devices)
            if "(?:^|,)hidden" in code:
                names = [n for n in names if "hidden" not in self.devices[n]["room"]]
            return ",".join(names)
        match = re.search(r"CommandAttr\(undef, '(\S+) room ([^']+)'\)", code)
        if match:
            self.devices[match.group(1)]["room"] = match.group(2)
            return ""
        match = re.search(r"CommandDelete\(undef, '([^' ]+)'\)", code)
        if match:
            self.devices.pop(match.group(1), None)
            return ""
        match = re.search(r"CommandDeleteAttr\(undef, '(\S+) room'\)", code)
        if match:
            self.devices[match.group(1)]["room"] = ""
            return ""
        match = re.search(r"my \(\$f, \$t\) = \('([^']+)', '([^']+)'\)", code)
        if match:
            source, target = match.groups()
            for d in self.devices.values():
                rooms = [r.strip() for r in d["room"].split(",")]
                if source in rooms:
                    d["room"] = ",".join(target if r == source else r for r in rooms)
            return ""
        if "sunrise_abs" in code:
            return "07:02:00,16:45:00"
        match = re.search(r"CommandSet\(undef, '([^']+)'\)", code)
        if match:
            definition = match.group(1)
            self.sets.append(definition)
            name, _, args = definition.partition(" ")
            if name not in self.devices:
                return f"Please define {name} first"
            if name in self.fail:
                return self.fail[name]
            if self.module is not None and name not in self.silent:
                await self.apply(name, args)
            return ""
        return ""

    async def apply(self, name, args):
        """FHEM sends events for the new values"""
        words = args.split(" ")
        if words[0] in ("on", "off"):
            events = [("state", words[0])]
        elif words[0] in ("pct", "desired-temp"):
            events = [(words[0], words[1])]
        elif words[0] in ("lock", "unlock"):
            events = [("lock", words[0] + "ed")]
        else:
            return
        for reading, value in events:
            self.devices[name]["readings"][reading] = value
            await self.module.handle_event(name, reading, value)


async def set_event_devices(hash, devices):
    return True


async def set_default_attrs(hash, attrs):
    return None
