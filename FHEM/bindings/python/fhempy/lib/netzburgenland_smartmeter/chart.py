"""Energy chart (inline SVG) for the FHEMWEB detail page.

Views day (quarter hours in kW), week and month (days in kWh) and year
(months in kWh). Consumption as bars upwards, feed-in downwards. All
periods are rendered on the server, a small script switches between them.
"""

import html
import math
from datetime import date, timedelta

from . import api

LEFT = 76
RIGHT = 22
PLOT = 960
TOP = 12
HEIGHT = 200
WIDTH = LEFT + PLOT + RIGHT
COLORS = {"consumption": "#3b82f6", "feedin": "#f59e0b"}
FLOWS = ("consumption", "feedin")
VIEWS = ("day", "week", "month", "year")
MAX_PERIODS = {"day": 7, "week": 12, "month": 13, "year": 3}

TEXT = {
    "de": {
        "title": "Verlauf",
        "day": "Tag",
        "week": "Woche",
        "month": "Monat",
        "year": "Jahr",
        "today": "Heute",
        "yesterday": "Gestern",
        "consumption": "Verbrauch",
        "feedin": "Einspeisung",
        "empty": "Noch keine Werte. Netz Burgenland stellt sie meist ein paar "
        "Stunden später bereit.",
        "until": "bis",
        "cw": "KW",
        "prev": "Zurück",
        "next": "Weiter",
        "weekdays": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
        "months": (
            "Jänner",
            "Februar",
            "März",
            "April",
            "Mai",
            "Juni",
            "Juli",
            "August",
            "September",
            "Oktober",
            "November",
            "Dezember",
        ),
    },
    "en": {
        "title": "History",
        "day": "Day",
        "week": "Week",
        "month": "Month",
        "year": "Year",
        "today": "Today",
        "yesterday": "Yesterday",
        "consumption": "Consumption",
        "feedin": "Feed-in",
        "empty": "No values yet. Netz Burgenland usually publishes them a few "
        "hours later.",
        "until": "until",
        "cw": "CW",
        "prev": "Previous",
        "next": "Next",
        "weekdays": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
        "months": (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
    },
}


# --- data ---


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


def daily_totals(daily, quarter_days):
    """{flow: {date: kWh}}: daily series, days only in the 15 minute
    series (e.g. today) from their sum"""
    totals = {flow: dict(values) for flow, values in daily.items()}
    for day, flows in quarter_days.items():
        for flow, slots in flows.items():
            totals.setdefault(flow, {}).setdefault(day, sum(slots.values()))
    return totals


def monthly_totals(monthly, totals):
    """{flow: {(year, month): kWh}}: monthly series, missing months
    (e.g. the current one) from the daily values"""
    result = {flow: dict(values) for flow, values in monthly.items()}
    for flow, days in totals.items():
        sums = {}
        for day, value in days.items():
            key = (day.year, day.month)
            sums[key] = sums.get(key, 0.0) + value
        target = result.setdefault(flow, {})
        for key, value in sums.items():
            target.setdefault(key, value)
    return result


# --- formatting ---


def fmt_value(value):
    return "-" if value is None else _fmt(value)


def _fmt(value):
    return f"{value:.3f}".rstrip("0").rstrip(".")


def slot_time(slot):
    return f"{slot // 4:02d}:{slot % 4 * 15:02d}"


def _nice_max(value):
    """upper end of the axis: 1, 1.5, 2, 3, 4, 5, 6, 8 x 10^n"""
    if value <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(value))
    for step in (1, 1.5, 2, 3, 4, 5, 6, 8, 10):
        if value <= step * exp:
            return step * exp
    return 10 * exp


def day_label(day, today, lang):
    text = TEXT[lang]
    if day == today:
        return text["today"]
    if day == today - timedelta(days=1):
        return text["yesterday"]
    return f"{text['weekdays'][day.weekday()]} {day.day}.{day.month}."


# --- svg ---


def bars_svg(slots, values, unit, axis_labels, tooltip):
    """slots: number of bars, values: {flow: {slot: value}},
    axis_labels: {position in slots: text} below the bars,
    tooltip(flow, slot, value)"""
    cons = values.get("consumption", {})
    feed = values.get("feedin", {})
    top = _nice_max(max(cons.values(), default=0))
    bottom = _nice_max(max(feed.values(), default=0)) if feed else 0
    span = top + bottom
    zero = TOP + HEIGHT * top / span
    width = PLOT / slots
    gap = max(min(width * 0.2, 6), 1)

    def y(value):
        return zero - HEIGHT * value / span

    parts = [
        f'<svg viewBox="0 0 {WIDTH} {TOP + HEIGHT + 26}" role="img" '
        'style="width:100%;height:auto;font-size:13px;display:block">'
    ]
    for frac in (0, 0.5, 1):
        for value in {top * frac, -bottom * frac}:
            yy = y(value)
            opacity = 0.5 if value == 0 else 0.15
            parts.append(
                f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{yy:.1f}" '
                f'y2="{yy:.1f}" stroke="currentColor" stroke-opacity="{opacity}"/>'
                f'<text x="{LEFT - 4}" y="{yy + 4:.1f}" text-anchor="end" '
                f'fill="currentColor" fill-opacity="0.7">{_fmt(abs(value))} '
                f"{unit}</text>"
            )
    for pos, label in axis_labels.items():
        x = LEFT + pos * width
        parts.append(
            f'<text x="{x:.1f}" y="{TOP + HEIGHT + 16}" text-anchor="middle" '
            f'fill="currentColor" fill-opacity="0.7">{html.escape(label)}</text>'
        )
    for flow, flow_values, sign in (("consumption", cons, 1), ("feedin", feed, -1)):
        for slot, value in sorted(flow_values.items()):
            y1, y2 = sorted((y(0), y(sign * value)))
            parts.append(
                f'<rect x="{LEFT + slot * width + gap / 2:.1f}" y="{y1:.1f}" '
                f'width="{width - gap:.1f}" height="{max(y2 - y1, 0.5):.1f}" '
                f'fill="{COLORS[flow]}" rx="2"><title>'
                f"{html.escape(tooltip(flow, slot, value))}</title></rect>"
            )
    parts.append("</svg>")
    return "".join(parts)


def day_svg(day, lang="en"):
    text = TEXT[lang]
    values = {
        flow: {slot: kwh * 4 for slot, kwh in day.get(flow, {}).items()}
        for flow in FLOWS
        if day.get(flow)
    }

    def tooltip(flow, slot, kw):
        return (
            f"{text[flow]} {slot_time(slot)}-{slot_time(slot + 1)}: "
            f"{_fmt(kw / 4)} kWh ({_fmt(kw)} kW)"
        )

    labels = {slot: slot_time(slot) for slot in range(0, 97, 12)}
    return bars_svg(96, values, "kW", labels, tooltip)


def _summary(totals, lang, extra=""):
    text = TEXT[lang]
    parts = [
        f'<span class="nbsm-dot" style="background:{COLORS[flow]}"></span>'
        f"{text[flow]} <b>{totals[flow]:.2f} kWh</b>"
        for flow in FLOWS
        if totals.get(flow) is not None
    ]
    if extra:
        parts.append(extra)
    return " &nbsp; ".join(parts)


# --- periods ---


def _day_periods(quarter_days, today, lang):
    text = TEXT[lang]
    result = []
    for day in sorted(quarter_days, reverse=True)[: MAX_PERIODS["day"]]:
        values = quarter_days[day]
        totals = {f: sum(values[f].values()) for f in FLOWS if values.get(f)}
        last = max(slot for f in values for slot in values[f])
        result.append(
            (
                day_label(day, today, lang),
                _summary(totals, lang, f"{text['until']} {slot_time(last + 1)}"),
                day_svg(values, lang),
            )
        )
    return result


def _range_svg(first, count, totals, lang, label_of, tooltip_date):
    """bars for count days from first"""
    text = TEXT[lang]
    values = {}
    for flow in FLOWS:
        slots = {}
        for idx in range(count):
            value = totals.get(flow, {}).get(first + timedelta(days=idx))
            if value is not None:
                slots[idx] = value
        if slots:
            values[flow] = slots
    if not values:
        return None, None

    def tooltip(flow, slot, value):
        day = tooltip_date(first + timedelta(days=slot))
        return f"{text[flow]} {day}: {_fmt(value)} kWh"

    labels = {}
    for idx in range(count):
        label = label_of(first + timedelta(days=idx), idx)
        if label:
            labels[idx + 0.5] = label
    sums = {f: sum(v.values()) for f, v in values.items()}
    return _summary(sums, lang), bars_svg(count, values, "kWh", labels, tooltip)


def _week_periods(totals, today, lang):
    text = TEXT[lang]
    result = []
    monday = today - timedelta(days=today.weekday())
    oldest = min((min(d) for d in totals.values() if d), default=today)
    while monday + timedelta(days=6) >= oldest and len(result) < MAX_PERIODS["week"]:
        summary, svg = _range_svg(
            monday,
            7,
            totals,
            lang,
            lambda d, _: f"{text['weekdays'][d.weekday()]} {d.day}.",
            lambda d: f"{text['weekdays'][d.weekday()]} {d.day}.{d.month}.",
        )
        if svg:
            sunday = monday + timedelta(days=6)
            label = (
                f"{text['cw']} {monday.isocalendar()[1]} · "
                f"{monday.day}.{monday.month}.–{sunday.day}.{sunday.month}."
            )
            result.append((label, summary, svg))
        monday -= timedelta(days=7)
    return result


def _month_periods(totals, today, lang):
    text = TEXT[lang]
    result = []
    year, month = today.year, today.month
    for _ in range(MAX_PERIODS["month"]):
        first = date(year, month, 1)
        days = ((first + timedelta(days=32)).replace(day=1) - first).days
        summary, svg = _range_svg(
            first,
            days,
            totals,
            lang,
            lambda d, idx: str(d.day) if idx % 5 == 0 else "",
            lambda d: f"{d.day}.{d.month}.",
        )
        if svg:
            result.append((f"{text['months'][month - 1]} {year}", summary, svg))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return result


def _year_periods(monthly, today, lang):
    text = TEXT[lang]
    result = []
    for year in range(today.year, today.year - MAX_PERIODS["year"], -1):
        values = {}
        for flow in FLOWS:
            slots = {
                m - 1: v
                for (y, m), v in monthly.get(flow, {}).items()
                if y == year and v is not None
            }
            if slots:
                values[flow] = slots
        if not values:
            continue

        def tooltip(flow, slot, value, year=year):
            return f"{text[flow]} {text['months'][slot]} {year}: {_fmt(value)} kWh"

        labels = {m + 0.5: text["months"][m][:3] for m in range(12)}
        sums = {f: sum(v.values()) for f, v in values.items()}
        result.append(
            (
                str(year),
                _summary(sums, lang),
                bars_svg(12, values, "kWh", labels, tooltip),
            )
        )
    return result


def periods(quarters, daily, monthly, today, lang="en"):
    """{view: [(label, summary html, svg)]}, newest period first"""
    lang = lang if lang in TEXT else "en"
    quarter_days = days_of(quarters)
    totals = daily_totals(daily, quarter_days)
    return {
        "day": _day_periods(quarter_days, today, lang),
        "week": _week_periods(totals, today, lang),
        "month": _month_periods(totals, today, lang),
        "year": _year_periods(monthly_totals(monthly, totals), today, lang),
    }


# --- page ---

STYLE = """<style>
.nbsm{margin:0 0 1em;padding:12px 14px;border-radius:14px;
border:1px solid color-mix(in srgb,currentColor 12%,transparent);max-width:1040px}
.nbsm-head{display:flex;flex-wrap:wrap;align-items:center;
justify-content:space-between;gap:8px}
.nbsm-title{font-weight:bold;font-size:1.1em}
.nbsm-seg{display:inline-flex;padding:3px;border-radius:999px;gap:2px;
background:color-mix(in srgb,currentColor 8%,transparent)}
.nbsm button{font:inherit;color:inherit;background:transparent;border:0;
cursor:pointer;border-radius:999px;padding:5px 14px;line-height:1.3}
.nbsm-seg button.on{background:#2563eb;color:#fff;font-weight:bold}
.nbsm-seg button:disabled{opacity:.35;cursor:default}
.nbsm-seg button:not(.on):not(:disabled):hover,
.nbsm-nav button:not(:disabled):hover{
background:color-mix(in srgb,currentColor 12%,transparent)}
.nbsm-nav{display:flex;align-items:center;gap:6px;margin:10px 0 2px}
.nbsm-nav button{width:32px;height:32px;padding:0;font-size:20px;
border:1px solid color-mix(in srgb,currentColor 18%,transparent)}
.nbsm-nav button:disabled{opacity:.3;cursor:default}
.nbsm-label{font-weight:bold;min-width:10em;text-align:center}
.nbsm-sum{margin:6px 0 8px}
.nbsm-tip{min-height:1.4em;margin:2px 0;font-weight:bold}
.nbsm rect{cursor:pointer}
.nbsm rect.sel{stroke:currentColor;stroke-width:2}
.nbsm-dot{display:inline-block;width:10px;height:10px;border-radius:3px;
margin-right:5px}
</style>"""

SCRIPT = """<script>(function(){
var r=document.getElementById("###ID###");if(!r)return;
var views=["day","week","month","year"],view="day",
idx={day:0,week:0,month:0,year:0};
function panels(v){return r.querySelectorAll('[data-view="'+v+'"]');}
function show(){
 if(!panels(view).length){for(var k=0;k<views.length;k++){
  if(panels(views[k]).length){view=views[k];break;}}}
 var list=panels(view),i=Math.min(idx[view],list.length-1);
 r.querySelectorAll("[data-view]").forEach(function(p){p.style.display="none";});
 if(list[i])list[i].style.display="block";
 r.querySelectorAll(".nbsm-seg button").forEach(function(b){
  b.classList.toggle("on",b.dataset.v===view);
  b.disabled=!panels(b.dataset.v).length;});
 r.querySelector(".nbsm-label").textContent=list[i]?list[i].dataset.label:"";
 r.querySelector(".nbsm-prev").disabled=i>=list.length-1;
 r.querySelector(".nbsm-next").disabled=i<=0;
 tip("");
}
function tip(t,rect){
 r.querySelector(".nbsm-tip").textContent=t;
 r.querySelectorAll("rect.sel").forEach(function(e){e.classList.remove("sel");});
 if(rect)rect.classList.add("sel");
}
r.addEventListener("click",function(e){
 var rect=e.target.closest?e.target.closest("rect"):null;
 if(!rect||!r.contains(rect))return;
 var t=rect.querySelector("title");
 if(rect.classList.contains("sel"))tip("");else tip(t?t.textContent:"",rect);
});
r.querySelectorAll(".nbsm-seg button").forEach(function(b){
 b.addEventListener("click",function(){view=b.dataset.v;show();});});
r.querySelector(".nbsm-prev").addEventListener("click",function(){
 idx[view]++;show();});
r.querySelector(".nbsm-next").addEventListener("click",function(){
 idx[view]=Math.max(0,idx[view]-1);show();});
show();
})();</script>"""


def render(name, quarters, today, lang="en", daily=None, monthly=None):
    """HTML block with the views day/week/month/year"""
    lang = lang if lang in TEXT else "en"
    text = TEXT[lang]
    uid = "nbsm_" + "".join(c if c.isalnum() else "_" for c in name)
    data = periods(quarters, daily or {}, monthly or {}, today, lang)
    out = [STYLE, f'<div id="{uid}" class="nbsm">', '<div class="nbsm-head">']
    out.append(f'<span class="nbsm-title">{text["title"]}</span>')
    if not any(data.values()):
        out.append(f'</div><div class="nbsm-sum">{text["empty"]}</div></div>')
        return "".join(out)
    out.append('<span class="nbsm-seg">')
    for view in VIEWS:
        out.append(f'<button type="button" data-v="{view}">{text[view]}</button>')
    out.append("</span></div>")
    out.append(
        '<div class="nbsm-nav">'
        f'<button type="button" class="nbsm-prev" title="{text["prev"]}">'
        "&#8249;</button>"
        '<span class="nbsm-label"></span>'
        f'<button type="button" class="nbsm-next" title="{text["next"]}">'
        "&#8250;</button></div>"
        '<div class="nbsm-tip"></div>'
    )
    for view in VIEWS:
        for label, summary, svg in data[view]:
            out.append(
                f'<div data-view="{view}" data-label="{html.escape(label)}" '
                f'style="display:none"><div class="nbsm-sum">{summary}</div>'
                f"{svg}</div>"
            )
    out.append("</div>")
    out.append(SCRIPT.replace("###ID###", uid))
    return "".join(out)
