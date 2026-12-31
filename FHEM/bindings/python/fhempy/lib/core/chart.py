"""Bar chart of measured values on the device page.

A module whose values arrive late (a smart meter portal, a yearly statistic)
can't leave them to FHEM's logs: those store the time of the reading event, not
the time of the measurement. It answers for its values itself instead:

    get <device> history <series> <from> <to> <quarter|day|month>
    -> {"values": [[start, end, value], ...], "last": end of the newest value}
       (all times in Unix seconds, {"pending": true} = ask again in a moment,
        {"error": text} with or without values)

The Fresh UI draws them with its own chart (www/fhempy/fresh_ui.js). It finds
the chart by the element of chart_box(), what is inside of it stays for the
classic FHEMWEB styles.
"""

import html
import json

STEPS = ("quarter", "day", "month")


def chart_box(name, series, classic=""):
    """series: [{"id", "name": {"de", "en"}, "unit": "kWh",
    "power": "kW" (optional, unit of the average power, shown for quarter
    hours), "down": True (optional, bars downwards), "color": blue, orange,
    aqua, yellow, magenta, green, violet or red}]
    classic: html shown in the classic FHEMWEB styles"""
    config = json.dumps({"device": name, "series": series}, ensure_ascii=False)
    return (
        f'<div class="fhempy-chart" data-chart="{html.escape(config)}">{classic}</div>'
    )
