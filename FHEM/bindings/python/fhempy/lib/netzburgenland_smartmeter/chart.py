"""Quarter hour chart (inline SVG) for the FHEMWEB detail page:
consumption as bars upwards, feed-in downwards, one tab per day."""

import html
import math
from datetime import timedelta

from . import api

SLOTS = 96
LEFT = 52
SLOT_WIDTH = 10
TOP = 12
HEIGHT = 200
RIGHT = 22
WIDTH = LEFT + SLOTS * SLOT_WIDTH + RIGHT
COLORS = {"consumption": "#3b82f6", "feedin": "#f59e0b"}

TEXT = {
    "de": {
        "title": "Viertelstundenwerte",
        "today": "Heute",
        "yesterday": "Gestern",
        "consumption": "Verbrauch",
        "feedin": "Einspeisung",
        "empty": "Noch keine Viertelstundenwerte. Netz Burgenland stellt sie "
        "meist ein paar Stunden später bereit.",
        "until": "bis",
        "weekdays": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
    },
    "en": {
        "title": "Quarter hour values",
        "today": "Today",
        "yesterday": "Yesterday",
        "consumption": "Consumption",
        "feedin": "Feed-in",
        "empty": "No quarter hour values yet. Netz Burgenland usually "
        "publishes them a few hours later.",
        "until": "until",
        "weekdays": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
    },
}


def days_of(quarters):
    """{flow: [(start, kWh, reading)]} -> {date: {flow: {slot: kWh}}}"""
    days = {}
    for flow, values in quarters.items():
        for start, value, _ in values:
            if value is None:
                continue
            local = start.astimezone(api.TZ)
            slot = (local.hour * 60 + local.minute) // 15
            day = days.setdefault(local.date(), {})
            day.setdefault(flow, {})[slot] = value
    return days


def _nice_max(value):
    """upper end of the axis in kW: 1, 1.5, 2, 3, 4, 5, 6, 8 x 10^n"""
    if value <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(value))
    for step in (1, 1.5, 2, 3, 4, 5, 6, 8, 10):
        if value <= step * exp:
            return step * exp
    return 10 * exp


def fmt_value(value):
    return "-" if value is None else _fmt(value)


def _fmt(value):
    return f"{value:.3f}".rstrip("0").rstrip(".")


def slot_time(slot):
    return f"{slot // 4:02d}:{slot % 4 * 15:02d}"


def day_svg(day, lang="en"):
    text = TEXT[lang]
    cons = day.get("consumption", {})
    feed = day.get("feedin", {})
    top = _nice_max(max((v * 4 for v in cons.values()), default=0))
    bottom = _nice_max(max((v * 4 for v in feed.values()), default=0)) if feed else 0
    span = top + bottom
    zero = TOP + HEIGHT * top / span

    def y(kw):
        return zero - HEIGHT * kw / span

    parts = [
        f'<svg viewBox="0 0 {WIDTH} {TOP + HEIGHT + 26}" '
        'role="img" '
        'style="width:100%;max-width:980px;height:auto;font-size:13px">'
    ]
    # horizontal grid with kW labels
    for frac in (0, 0.5, 1):
        for kw in {top * frac, -bottom * frac}:
            yy = y(kw)
            parts.append(
                f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{yy:.1f}" y2="{yy:.1f}" '
                'stroke="currentColor" stroke-opacity="'
                f'{0.5 if kw == 0 else 0.15}"/>'
            )
            parts.append(
                f'<text x="{LEFT - 4}" y="{yy + 4:.1f}" text-anchor="end" '
                f'fill="currentColor" fill-opacity="0.7">{_fmt(abs(kw))} kW</text>'
            )
    # hours on the x axis
    for hour in range(0, 25, 3):
        x = LEFT + hour * 4 * SLOT_WIDTH
        parts.append(
            f'<line x1="{x}" x2="{x}" y1="{TOP}" y2="{TOP + HEIGHT}" '
            'stroke="currentColor" stroke-opacity="0.08"/>'
        )
        parts.append(
            f'<text x="{x}" y="{TOP + HEIGHT + 16}" text-anchor="middle" '
            f'fill="currentColor" fill-opacity="0.7">{hour:02d}:00</text>'
        )
    for flow, values, sign in (("consumption", cons, 1), ("feedin", feed, -1)):
        for slot, kwh in sorted(values.items()):
            kw = kwh * 4
            y1, y2 = sorted((y(0), y(sign * kw)))
            label = (
                f"{text[flow]} {slot_time(slot)}-{slot_time(slot + 1)}: "
                f"{_fmt(kwh)} kWh ({_fmt(kw)} kW)"
            )
            parts.append(
                f'<rect x="{LEFT + slot * SLOT_WIDTH + 1}" y="{y1:.1f}" '
                f'width="{SLOT_WIDTH - 2}" height="{max(y2 - y1, 0.5):.1f}" '
                f'fill="{COLORS[flow]}" rx="1"><title>{html.escape(label)}'
                "</title></rect>"
            )
    parts.append("</svg>")
    return "".join(parts)


def day_label(day, today, lang):
    text = TEXT[lang]
    if day == today:
        return text["today"]
    if day == today - timedelta(days=1):
        return text["yesterday"]
    return f"{text['weekdays'][day.weekday()]} {day.day}.{day.month}."


def summary(day, lang):
    text = TEXT[lang]
    parts = []
    for flow in ("consumption", "feedin"):
        values = day.get(flow)
        if values:
            parts.append(
                f'<span style="color:{COLORS[flow]}">&#9632;</span> '
                f"{text[flow]} {sum(values.values()):.2f} kWh"
            )
    if day.get("consumption") or day.get("feedin"):
        last = max(list(day.get("consumption", {})) + list(day.get("feedin", {})))
        parts.append(f"{text['until']} {slot_time(last + 1)}")
    return " &middot; ".join(parts)


def render(name, quarters, today, lang="en", max_days=7):
    """HTML block with one tab per day, newest first"""
    lang = lang if lang in TEXT else "en"
    text = TEXT[lang]
    days = days_of(quarters)
    uid = "nbsm_" + "".join(c if c.isalnum() else "_" for c in name)
    out = [
        f'<div id="{uid}" class="makeTable wide" style="margin-bottom:1em">',
        f'<div class="col_header" style="font-weight:bold;padding:4px 0">'
        f"{text['title']}</div>",
    ]
    if not days:
        out.append(f'<div style="padding:6px 0">{text["empty"]}</div></div>')
        return "".join(out)
    ordered = sorted(days, reverse=True)[:max_days]
    out.append('<div style="display:flex;flex-wrap:wrap;gap:4px;margin:4px 0">')
    for idx, day in enumerate(ordered):
        weight = "bold" if idx == 0 else "normal"
        out.append(
            f'<button type="button" data-day="{day.isoformat()}" '
            f'style="font-weight:{weight}" onclick="'
            f"var r=document.getElementById('{uid}');"
            "r.querySelectorAll('[data-chart]').forEach(function(e){"
            "e.style.display=e.getAttribute('data-chart')==this.getAttribute("
            "'data-day')?'block':'none'},this);"
            "r.querySelectorAll('button[data-day]').forEach(function(b){"
            "b.style.fontWeight=b==this?'bold':'normal'},this);"
            f'">{day_label(day, today, lang)}</button>'
        )
    out.append("</div>")
    for idx, day in enumerate(ordered):
        display = "block" if idx == 0 else "none"
        out.append(
            f'<div data-chart="{day.isoformat()}" style="display:{display}">'
            f'<div style="padding:2px 0 4px">{summary(days[day], lang)}</div>'
            f"{day_svg(days[day], lang)}</div>"
        )
    out.append("</div>")
    return "".join(out)
