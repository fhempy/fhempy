"""What a tablet shows right now, so it only gets the updates it needs.

Metering plugs and sensors send new numbers all the time. Such a number is
only of use where it is shown: on the tile itself, climate values also on the
home page and in the screensaver. Everything else (on, open, locked, ...)
always goes out, the counters and warnings of all pages are built from it.
"""

from . import model

# more ids than a page can show: the page sends something wrong
MAX_IDS = 2000

METER_KEYS = frozenset({"power", *model.METER_READINGS})
CLIMATE_KEYS = frozenset({"current", "temperature", "humidity", "co2", "seen"})


class TabletView:
    def __init__(self):
        self.visible = True
        # tiles on the page, None: all (also of tablets which don't tell)
        self.ids = None
        # the page shows climate values of rooms
        self.climate = True
        # tile id -> changed keys which were not sent, None: anything
        self.kept = {}
        self.header = False

    def update(self, message):
        self.visible = message.get("visible") is not False
        ids = message.get("ids")
        if isinstance(ids, list) and len(ids) <= MAX_IDS:
            self.ids = {i for i in ids if isinstance(i, str)}
        else:
            self.ids = None
        self.climate = message.get("climate") is not False

    def needs(self, item, changed):
        if not self.visible:
            return False
        if self.ids is None or item["id"] in self.ids or changed is None:
            return True
        if item["kind"] in ("switch", "outlet"):
            # "current" of a plug is ampere
            numbers = METER_KEYS if self.climate else METER_KEYS | CLIMATE_KEYS
        else:
            numbers = frozenset() if self.climate else CLIMATE_KEYS
        return not changed <= numbers

    def keeps_back(self, item, changed):
        """True if the change isn't needed now, it is remembered then"""
        name = item["id"]
        if name in self.kept:
            before = self.kept[name]
            changed = None if before is None or changed is None else before | changed
        if self.needs(item, changed):
            # the whole tile goes out, with everything kept back
            self.kept.pop(name, None)
            return False
        self.kept[name] = changed
        return True

    def release(self, tiles):
        """ids of the tiles kept back which are needed now"""
        result = []
        for name, changed in list(self.kept.items()):
            item = tiles.get(name)
            if item is None or self.needs(item, changed):
                del self.kept[name]
                result.append(name)
        return sorted(result)
