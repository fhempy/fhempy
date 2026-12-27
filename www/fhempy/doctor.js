/* Health check (fhempy doctor): what is wrong in FHEM, in plain language,
   with a button to fix or open it. */
/* global FW_cmd, FW_root, $ */
function fhempyDoctor(device) {
  "use strict";
  var T = {
    DE: {
      title: "Gesundheitscheck", ok: "Alles in Ordnung", okSub: "Keine Fehler, keine leeren Batterien, nichts im Log.",
      error: "Fehler", warning: "Warnungen", info: "Hinweise", checked: "geprüft um {t}", again: "Jetzt prüfen",
      open: "Gerät öffnen", editor: "Im Editor öffnen", log: "Log öffnen", save: "Jetzt speichern", motd: "Ausblenden", removeEnv: "Entfernen",
      forget: "Gelesen", ignore: "Nicht mehr zeigen", ignored: "{n} ausgeblendet", unignore: "wieder zeigen", more: "Details",
      allRead: "Alle als gelesen markieren", read: "{n} als gelesen markiert", unread: "wieder zeigen",
      kinds: { battery: "🔋", dead: "💤", offline: "📡", login: "🔑", rule: "🧩", missing: "🧩", missing_ref: "🔗", stale: "⏳", module: "📦", state: "⚠️", log: "📜", unsaved: "💾", motd: "🔒", unused: "🕸️", no_data: "📈", disk: "💽", events: "🔁", presence: "⚡", sysmon: "🖥️", json: "🐢", zigbee: "🐝", load: "⏱️", bose: "🔊" },
      loading: "Prüfe …", noAnswer: "FHEM oder fhempy ist gerade beschäftigt und hat nicht geantwortet. Bitte die Seite in einer Minute neu laden."
    },
    EN: {
      title: "Health check", ok: "Everything is fine", okSub: "No errors, no empty batteries, nothing in the log.",
      error: "Errors", warning: "Warnings", info: "Notes", checked: "checked at {t}", again: "Check now",
      open: "Open device", editor: "Open in editor", log: "Open log", save: "Save now", motd: "Hide", removeEnv: "Remove",
      forget: "Read", ignore: "Don't show again", ignored: "{n} hidden", unignore: "show again", more: "Details",
      allRead: "Mark all as read", read: "{n} marked as read", unread: "show again",
      kinds: { battery: "🔋", dead: "💤", offline: "📡", login: "🔑", rule: "🧩", missing: "🧩", missing_ref: "🔗", stale: "⏳", module: "📦", state: "⚠️", log: "📜", unsaved: "💾", motd: "🔒", unused: "🕸️", no_data: "📈", disk: "💽", events: "🔁", presence: "⚡", sysmon: "🖥️", json: "🐢", zigbee: "🐝", load: "⏱️", bose: "🔊" },
      loading: "Checking …", noAnswer: "FHEM or fhempy is busy and didn't answer. Please reload the page in a minute."
    }
  };
  // texts of the history: key, German, English
  [
    ["history", "Verlauf", "History"], ["hours", "48 Stunden", "48 hours"], ["days", "30 Tage", "30 days"],
    ["inLog", "im Log", "in the log"], ["openNow", "offen", "open"],
    ["trend", "Letzte 7 Tage: {n} Fehler und Warnungen im Log", "Last 7 days: {n} errors and warnings in the log"],
    ["trendPrev", "Woche davor: {n}", "week before: {n}"], ["less", "{p} % weniger", "{p} % less"], ["more2", "{p} % mehr", "{p} % more"],
    ["pick", "Auf einen Balken tippen, um zu sehen, was da kam.", "Tap a bar to see what came."],
    ["nothing", "Nichts im Log.", "Nothing in the log."], ["openThen", "An diesem Tag offen", "Open on this day"],
    ["hourOf", "{d}, {h}:00–{e}:00 Uhr", "{d}, {h}:00–{e}:00"], ["sumOf", "{e} Fehler, {w} Warnungen im Log", "{e} errors, {w} warnings in the log"],
    ["noData", "Noch keine Daten, der Verlauf füllt sich ab jetzt.", "No data yet, the history fills up from now on."],
    ["dayNames", ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"], ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]]
  ].forEach(function (t) { T.DE[t[0]] = t[1]; T.EN[t[0]] = t[2]; });
  // texts of links and deleting: key, German, English
  [
    ["openRule", "Regel öffnen", "Open rule"], ["about", "Betrifft:", "Concerns:"], ["usedIn", "Verwendet in:", "Used in:"],
    ["del", "Löschen", "Delete"], ["delAsk", "{d} wirklich löschen?", "Really delete {d}?"],
    ["delUsed", "Diese Regeln oder Plots nutzen es noch und finden es danach nicht mehr:", "These rules or plots still use it and won't find it afterwards:"],
    ["delNote", "Danach „Jetzt speichern“, damit es auch nach einem Neustart von FHEM weg bleibt.", "Afterwards \u201cSave now\u201d, so it stays deleted after a restart of FHEM."],
    ["delYes", "Ja, löschen", "Yes, delete"], ["cancel", "Abbrechen", "Cancel"],
    ["today", "heute", "today"], ["yesterday", "gestern", "yesterday"],
    ["timesAll", "Wann:", "When:"], ["timesOf", "Die letzten {n} von {c}:", "The last {n} of {c}:"],
    ["firstSeen", "Zum ersten Mal: {t}", "First time: {t}"], ["inChart", "im Verlauf oben markiert", "marked in the history above"],
    ["thisMsg", "diese Meldung", "this message"],
    ["events", "Umstellen", "Change"], ["eventsAll", "Alle sicheren umstellen", "Change all safe ones"],
    ["eventsMeasure", "Jetzt auswerten", "Evaluate now"], ["eventsUndoAll", "Alle rückgängig", "Undo all"],
    ["topTitle", "Top-Events", "Top events"], ["topSpan", "letzte {h} h · {n} Events", "last {h} h · {n} events"],
    ["topNone", "Noch keine Zahlen, FHEM zählt ab jetzt mit (erste Auswertung nach 10 Minuten).", "No numbers yet, FHEM counts from now on (first evaluation after 10 minutes)."],
    ["topOff", "Zählen ist aus (attr event_stats).", "Counting is off (attr event_stats)."],
    ["colDev", "Gerät", "Device"], ["colReading", "Reading", "Reading"], ["colEvents", "Events", "Events"], ["colSame", "gleich", "same"],
    ["st_applied", "nur bei Änderung", "only on change"], ["st_safe", "kann reduziert werden", "can be reduced"],
    ["st_used", "verwendet in {u}", "used in {u}"], ["st_repeat", "Wiederholung zählt", "repeat matters"],
    ["topMore", "Alle {n} zeigen", "Show all {n}"], ["topLess", "Weniger zeigen", "Show less"],
    ["presence", "Umstellen", "Switch"], ["presenceAll", "Alle umstellen und CPU sparen", "Switch all and save CPU"],
    ["presenceUndoAll", "Alle rückgängig", "Undo all"], ["presenceKeep", "Passt so", "Keep"],
    ["sysmon", "Umstellen und CPU sparen", "Switch and save CPU"], ["sysmonUndo", "Rückgängig", "Undo"], ["sysmonKeep", "Passt so", "Keep"], ["zigbee", "Ändern", "Change"], ["zigbeeAll", "Alle ändern", "Change all"], ["zigbeeUndo", "Rückgängig", "Undo"], ["zigbeeKeep", "Passt so", "Keep"], ["jsonXs", "Installieren und beschleunigen", "Install and speed up"],
    ["spikesTitle", "Lastspitzen in FHEM", "Load spikes in FHEM"], ["spikes_measure", "Jetzt 5 Minuten messen", "Measure for 5 minutes now"],
    ["spikesSpan", "{t} · {m} min gemessen · {n} Spitzen", "{t} · measured for {m} min · {n} spikes"],
    ["spikesWeb", "{n} weitere kamen nur vom Öffnen von FHEM-Seiten.", "{n} more came only from opening FHEM pages."],
    ["spikesRun", "Messung läuft, noch etwa {m} min.", "Measuring, about {m} min left."],
    ["spikesNone", "Noch nicht gemessen. Die erste Messung startet 15 Minuten nach dem Start von selbst.", "Not measured yet. The first measurement starts by itself 15 minutes after the start."],
    ["spikesOff", "Noch nicht gemessen.", "Not measured yet."], ["spikesZero", "Kein Gerät hat eine Lastspitze ausgelöst.", "No device caused a load spike."],
    ["spikesHelp", "Eine Spitze heißt: FHEM braucht in 0,1 s mehr als 45 % eines Kerns. Beim Raspberry Pi steigt dann oft der Takt. fhempy selbst ist nicht dabei.", "A spike means: FHEM needs more than 45 % of a core within 0.1 s. On a Raspberry Pi the clock often goes up then. fhempy itself isn't included."],
    ["colSpikes", "pro Stunde", "per hour"], ["colMs", "Dauer", "Time"], ["colWork", "Rechenzeit", "CPU time"], ["spikeHint", "Hinweis unten", "see note below"],
    ["messages", "Umstellen", "Change"], ["messagesAll", "Alle umstellen", "Change all"],
    ["bosest", "Umstellen", "Switch over"], ["bosestOne", "{d} umstellen", "Switch over {d}"], ["bosestKeep", "Ausblenden", "Hide"],
    ["shelly", "Alle 5 Minuten senden", "Send every 5 minutes"], ["shellyAll", "Alle auf 5 Minuten stellen", "Set all to 5 minutes"], ["shellyUndo", "Rückgängig", "Undo"], ["shellyKeep", "Passt so", "Keep"],
    ["twin", "Cloud-Gerät abschalten", "Turn off the cloud device"], ["twinUndo", "Rückgängig", "Undo"], ["twinKeep", "Passt so", "Keep"]
  ].forEach(function (t) { T.DE[t[0]] = t[1]; T.EN[t[0]] = t[2]; });
  var RULES = { DOIF: 1, notify: 1, at: 1, watchdog: 1 };
  var root = $("#fhempyDoctor"), lang = /^de/i.test(navigator.language || "") ? "DE" : "EN", data = null, open = {}, ask = {}, focus = null;
  var hist = null, unit = "hour", sel = null, det = null, top = null, topAll = false;
  var setupScripts = {};
  var spikes = null, spikeAll = false, spikeTimer = null;

  function tr(k, v) { return (T[lang][k] || k).replace(/\{(\w)\}/g, function (m, x) { return v && v[x] !== undefined ? v[x] : m; }); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function cmd(c, cb) { FW_cmd(FW_root + "?cmd=" + encodeURIComponent(c) + "&XHR=1", function (r) { if (cb) cb(r); }); }
  // the finding whose button was used last
  var held = null;
  function scrollers() {
    var list = [], n = root[0] && root[0].parentElement;
    for (; n && n !== document.body && n !== document.documentElement; n = n.parentElement) {
      if (/auto|scroll/.test(getComputedStyle(n).overflowY)) list.push(n);
    }
    return list.concat([document.body, document.documentElement]);
  }
  function cards() {
    return root.find(".dc-f").map(function () {
      var r = this.getBoundingClientRect();
      return { id: $(this).attr("data-id"), top: r.top, bottom: r.bottom, node: this };
    }).get();
  }
  // draws and leaves what is being looked at where it is, although boxes
  // above change their height: the finding used last, else the first visible
  // one. When it is gone, the next one takes its place.
  function keep(draw) {
    var old = cards(), at = -1, i;
    function seen(c) { return c.bottom > 0 && c.top < window.innerHeight; }
    for (i = 0; i < old.length && at < 0; i++) if (old[i].id === held && seen(old[i])) at = i;
    // at the top of the page the chart is being looked at, not the list
    for (i = 0; i < old.length && at < 0 && old[0].top < 0; i++) if (seen(old[i])) at = i;
    draw();
    if (at < 0) return;
    var now = {}, node = null, want = 0;
    cards().forEach(function (c) { now[c.id] = c.node; });
    for (i = at; i < old.length && !node; i++) if (now[old[i].id]) { node = now[old[i].id]; want = old[at].top; }
    for (i = at - 1; i >= 0 && !node; i--) if (now[old[i].id]) { node = now[old[i].id]; want = old[i].top; }
    if (!node) return;
    scrollers().forEach(function (el) {
      var by = node.getBoundingClientRect().top - want;
      if (Math.abs(by) >= 1) el.scrollTop += by;
    });
  }
  // FHEM answers empty when fhempy didn't answer in time (e.g. right after a
  // start): ask again, then say so instead of showing an empty box
  function load(done, tries) {
    tries = tries || 0;
    cmd("get " + device + " findings", function (r) {
      try { data = JSON.parse(r); } catch (e) {
        var text = String(r || "").trim();
        if (!text && tries < 5) { setTimeout(function () { load(done, tries + 1); }, 1000 * (tries + 1)); return; }
        root.html('<div class="dc-e">' + esc(text || tr("noAnswer")) + "</div>");
        return;
      }
      lang = data.lang === "DE" ? "DE" : "EN";
      if (focus && !(data.findings || []).some(function (f) { return f.id === focus; })) focus = null;
      show();
      loadHistory();
      loadTop();
      loadSpikes();
      if (done) done();
    });
  }
  function loadTop() {
    cmd("get " + device + " events", function (r) {
      try { top = JSON.parse(r); } catch (e) { top = null; }
      showTop();
    });
  }
  function fmt(n) { return Number(n || 0).toLocaleString(lang === "DE" ? "de-DE" : "en-US"); }
  function showTop() { keep(drawTop); }
  function drawTop() {
    var box = root.find(".dc-top10");
    if (!box.length || !top) return;
    var rows = top.top || [], h = '<div class="dc-hh"><b>' + esc(tr("topTitle")) + "</b>";
    if (rows.length) h += '<span class="s">' + esc(tr("topSpan", { h: Math.max(1, Math.round(top.seconds / 3600)), n: fmt(top.total) })) + "</span>";
    h += "</div>";
    if (!rows.length) {
      box.html(h + '<div class="dc-tr">' + esc(tr(top.on ? "topNone" : "topOff")) + "</div>");
      return;
    }
    var shown = topAll ? rows : rows.slice(0, 15);
    h += '<table class="dc-tt"><tr><th>' + esc(tr("colDev")) + "</th><th>" + esc(tr("colReading")) + '</th><th class="n">' + esc(tr("colEvents")) +
      '</th><th class="n">' + esc(tr("colSame")) + "</th><th></th></tr>";
    shown.forEach(function (r) {
      var share = r.events ? Math.round(100 * r.repeated / r.events) : 0, st = "";
      if (r.status === "used") st = tr("st_used", { u: (r.used_by || []).join(", ") });
      else if (r.status !== "ok") st = tr("st_" + r.status);
      h += "<tr><td>" + a({ name: r.device, label: r.label }, "dc-a") + "</td><td>" + esc(r.reading) + '</td><td class="n">' + fmt(r.events) +
        '</td><td class="n">' + share + ' %</td><td class="st ' + esc(r.status) + '">' + esc(st) + "</td></tr>";
    });
    h += "</table>";
    if (rows.length > 15) h += '<div class="dc-x"><a data-act="topall">' + esc(tr(topAll ? "topLess" : "topMore", { n: rows.length })) + "</a></div>";
    box.html(h);
  }
  function loadSpikes() {
    cmd("get " + device + " spikes", function (r) {
      try { spikes = JSON.parse(r); } catch (e) { spikes = null; }
      clearTimeout(spikeTimer);
      // the result comes once, right after the measurement
      if (spikes?.running) spikeTimer = setTimeout(function () { load(); }, (spikes.running + 3) * 1000);
      keep(drawSpikes);
    });
  }
  function spikeTable(rows) {
    var h = '<table class="dc-tt"><tr><th>' + esc(tr("colDev")) + '</th><th class="n">' + esc(tr("colSpikes")) + '</th><th class="n">' + esc(tr("colMs")) +
      "</th><th>" + esc(tr("colWork")) + "</th><th></th></tr>";
    (spikeAll ? rows : rows.slice(0, 10)).forEach(function (r) {
      h += "<tr><td>" + (r.device ? a({ name: r.device, label: r.label }, "dc-a") : esc(r.label)) + '</td><td class="n">' + fmt(r.per_hour) +
        '</td><td class="n">' + fmt(r.ms) + ' ms</td><td class="st">' + esc(r.workers.map(function (w) { return w.label + " " + w.share + " %"; }).join(", ")) +
        '</td><td class="st safe">' + (r.suggestion ? esc(tr("spikeHint")) : "") + "</td></tr>";
    });
    h += "</table>";
    if (rows.length > 10) h += '<div class="dc-x"><a data-act="spikeall">' + esc(tr(spikeAll ? "topLess" : "topMore", { n: rows.length })) + "</a></div>";
    return h;
  }
  function drawSpikes() {
    var box = root.find(".dc-spikes");
    if (!box.length || !spikes) return;
    var rows = spikes.top || [], m = spikes.measured, h = '<div class="dc-hh"><b>' + esc(tr("spikesTitle")) + "</b>";
    if (m) {
      h += '<span class="s">' + esc(tr("spikesSpan", { t: when(m.replace("T", " ").replaceAll("-", ".")).slice(0, -3), m: Math.max(1, Math.round(spikes.seconds / 60)), n: fmt(spikes.spikes - spikes.web) })) + "</span>";
    }
    h += '<span class="sp"></span>' + (spikes.running ? "" : '<button type="button" class="dc-mb" data-fix="spikes_measure">' + esc(tr("spikes_measure")) + "</button>") + "</div>";
    if (spikes.running) h += '<div class="dc-tr"><b>' + esc(tr("spikesRun", { m: Math.max(1, Math.ceil(spikes.running / 60)) })) + "</b></div>";
    else if (!m) h += '<div class="dc-tr">' + esc(tr(spikes.on ? "spikesNone" : "spikesOff")) + "</div>";
    else if (!rows.length) h += '<div class="dc-tr">' + esc(tr("spikesZero")) + "</div>";
    if (rows.length) h += spikeTable(rows);
    h += '<div class="dc-x">' + (spikes.web ? esc(tr("spikesWeb", { n: fmt(spikes.web) })) + " " : "") + esc(tr("spikesHelp")) + "</div>";
    box.html(h);
  }
  function loadHistory() {
    cmd("get " + device + (focus ? " history_of " + unit + " " + focus : " history " + unit), function (r) {
      try { hist = JSON.parse(r); } catch (e) { hist = null; }
      if (sel && !(hist && hist.buckets.some(function (b) { return b.key === sel; }))) { sel = null; det = null; }
      showHistory();
      if (sel) loadDetail(sel);
    });
  }
  function loadDetail(key) {
    cmd("get " + device + " history_detail " + unit + " " + key, function (r) {
      try { det = JSON.parse(r); } catch (e) { det = null; }
      showHistory();
    });
  }
  function dayLabel(key) {
    var d = new Date(key.substr(0, 10) + "T12:00:00");
    return T[lang].dayNames[d.getDay()] + " " + key.substr(8, 2) + "." + key.substr(5, 2) + ".";
  }
  function bucketLabel(key) {
    if (unit === "day") return dayLabel(key);
    var h = Number.parseInt(key.substr(11, 2), 10);
    return tr("hourOf", { d: dayLabel(key), h: h, e: h + 1 });
  }
  function showHistory() { keep(drawHistory); }
  function drawHistory() {
    var box = root.find(".dc-hist").first();
    if (!box.length || !hist) return;
    var b = hist.buckets || [], max = 1, any = false;
    b.forEach(function (x) {
      var o = x.open ? x.open[0] + x.open[1] : 0;
      max = Math.max(max, x.e + x.w, o);
      if (x.e || x.w || x.open) any = true;
    });
    var t = hist.trend || { week: 0, before: 0 }, trend = tr("trend", { n: t.week });
    if (t.before) {
      var p = Math.round((t.week - t.before) * 100 / t.before);
      trend += " · " + tr("trendPrev", { n: t.before }) + (p ? " (" + tr(p < 0 ? "less" : "more2", { p: Math.abs(p) }) + ")" : "");
    }
    var h = '<div class="dc-hh"><div class="dc-h" style="margin:0">' + esc(tr("history")) + '</div><span class="sp"></span>' +
      '<span class="dc-seg"><button type="button" data-unit="hour"' + (unit === "hour" ? ' class="on"' : "") + ">" + esc(tr("hours")) + "</button>" +
      '<button type="button" data-unit="day"' + (unit === "day" ? ' class="on"' : "") + ">" + esc(tr("days")) + "</button></span></div>" +
      '<div class="dc-tr">' + esc(trend) + "</div>";
    if (!any) {
      h += '<div class="dc-x">' + esc(tr("noData")) + "</div>";
    } else {
      h += '<div class="dc-ch">';
      b.forEach(function (x, i) {
        var o = x.open ? x.open[0] + x.open[1] : null, title = bucketLabel(x.key) + ": " + tr("sumOf", { e: x.e, w: x.w }) +
          (o !== null ? ", " + o + " " + tr("openNow") : "");
        h += '<div class="dc-c' + (x.key === sel ? " on" : "") + '" data-key="' + esc(x.key) + '" title="' + esc(title) + '">' +
          '<div class="dc-st"><i class="w" style="height:' + (x.w * 100 / max) + '%"></i><i class="e" style="height:' + (x.e * 100 / max) + '%"></i></div>' +
          (x.k ? '<i class="dc-k" style="height:' + (x.k * 100 / max) + '%"></i>' : "") +
          (o !== null ? '<b class="dc-o" style="bottom:' + (o * 100 / max) + '%"></b>' : "") + "</div>";
      });
      h += "</div><div class=\"dc-ax\">";
      b.forEach(function (x, i) {
        var show = unit === "hour" ? x.key.substr(11, 2) % 6 === 0 : (b.length - 1 - i) % 5 === 0;
        h += "<span>" + (show ? esc(unit === "hour" ? Number.parseInt(x.key.substr(11, 2), 10) + ":00" : x.key.substr(8, 2) + "." + x.key.substr(5, 2) + ".") : "") + "</span>";
      });
      h += '</div><div class="dc-lg"><span><i class="e"></i>' + esc(tr("error")) + " " + esc(tr("inLog")) + '</span><span><i class="w"></i>' +
        esc(tr("warning")) + " " + esc(tr("inLog")) + '</span><span><b class="dc-o"></b>' + esc(tr("error")) + " + " + esc(tr("warning")) + " " + esc(tr("openNow")) + "</span>" +
        (focus ? '<span><i class="k"></i>' + esc(tr("thisMsg")) + "</span>" : "") + "</div>";
      if (!sel) h += '<div class="dc-x">' + esc(tr("pick")) + "</div>";
    }
    if (sel && det && det.key === sel) {
      h += '<div class="dc-det"><b>' + esc(bucketLabel(sel)) + "</b> · " + esc(tr("sumOf", { e: det.e, w: det.w }));
      if (!det.messages.length) h += '<div class="dc-x">' + esc(tr("nothing")) + "</div>";
      det.messages.forEach(function (m) {
        h += '<div class="dc-m ' + m.level + '"><span class="n">' + m.count + '×</span><div class="dc-t"><b>' + esc(m.message) + "</b>" +
          (m.help ? "<p>" + esc(m.help) + "</p>" : "") + "</div></div>";
      });
      if (det.open.length) {
        h += '<div class="dc-h">' + esc(tr("openThen")) + " (" + det.open.length + ")</div>";
        det.open.forEach(function (f) {
          h += '<div class="dc-m ' + f.level + '"><span class="n">' + (T[lang].kinds[f.kind] || "•") + '</span><div class="dc-t"><b>' + esc(f.title) + "</b></div></div>";
        });
      }
      h += "</div>";
    }
    box.html(h);
  }
  function css() {
    if ($("#fhempyDoctorCss").length) return;
    $("head").append('<style id="fhempyDoctorCss">' +
      "#fhempyDoctor{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:#1C2128;background:#F4F5F7;border-radius:16px;padding:18px;margin:0 0 16px;max-width:1000px;text-align:left;overflow-anchor:none;font-size:var(--fs-m,14px)}" +
      "#fhempyDoctor *{box-sizing:border-box}.dc-top{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:14px}" +
      ".dc-top h2{margin:0;font-size:var(--fs-xl,22px);color:#1C2128}.dc-top .s{color:#69717D}.dc-top .sp{flex:1}" +
      ".dc-sum{display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap}.dc-n{background:#fff;border:1px solid #E3E6EB;border-radius:14px;padding:10px 16px;min-width:120px}" +
      ".dc-n b{display:block;font-size:var(--fs-xl,26px)}.dc-n.e b{color:#C62828}.dc-n.w b{color:#B26A00}.dc-n.i b{color:#3D7FC4}" +
      ".dc-ok{background:#E9F7EE;border:1px solid #BFE5CB;border-radius:14px;padding:22px;display:flex;gap:14px;align-items:center}.dc-ok b{font-size:var(--fs-l,18px);display:block}" +
      ".dc-h{font-size:var(--fs-s,12px);color:#69717D;text-transform:uppercase;letter-spacing:.07em;font-weight:var(--fw-b,700);margin:16px 0 8px}" +
      ".dc-f{background:#fff;border:1px solid #E3E6EB;border-left:4px solid #C9CED6;border-radius:12px;padding:10px 12px;margin-bottom:8px}" +
      ".dc-f.error{border-left-color:#C62828}.dc-f.warning{border-left-color:#E3A008}.dc-f.info{border-left-color:#3D7FC4}" +
      ".dc-r{display:flex;align-items:flex-start;gap:10px}.dc-i{font-size:var(--fs-l,18px);line-height:22px}.dc-t{flex:1;min-width:0}.dc-t b{display:block;font-weight:600;word-break:break-word}" +
      ".dc-t p{margin:3px 0 0;color:#4A525E;font-size:var(--fs-m,13px);line-height:1.4}.dc-d{margin:8px 0 0;background:#F6F7F9;border-radius:8px;padding:8px 10px;font:var(--fs-s,12px)/1.45 var(--mono,ui-monospace,Menlo,Consolas,monospace);white-space:pre-wrap;word-break:break-word;color:#3D4450}" +
      ".dc-b{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.dc-b button,.dc-top button,.dc-mb{height:28px;padding:0 12px;border-radius:14px;border:1px solid #E3E6EB;background:#fff;font-weight:600;font-size:var(--fs-s,12.5px);cursor:pointer;color:#1C2128}" +
      ".dc-b button.p,.dc-top button.p{background:#3D7FC4;border-color:#3D7FC4;color:#fff}.dc-b button.q{border:0;color:#69717D;background:transparent}" +
      ".dc-a{color:inherit;text-decoration:underline;text-decoration-color:#9DB8D8;text-underline-offset:2px}.dc-a:hover{color:#3D7FC4}" +
      ".dc-l{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px;font-size:var(--fs-s,12.5px);color:#69717D}" +
      ".dc-chip{display:inline-block;padding:2px 10px;border-radius:12px;background:#EEF3FA;color:#2F659E;font-weight:600;text-decoration:none;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dc-chip:hover{background:#DCE8F6}" +
      ".dc-b button.d{color:#C62828;border-color:#F0C9C9}.dc-b button.x{background:#C62828;border-color:#C62828;color:#fff}" +
      ".dc-ask{margin-top:8px;background:#FDF3F3;border:1px solid #F0C9C9;border-radius:10px;padding:10px 12px}.dc-ask p{margin:6px 0 0;color:#4A525E;font-size:var(--fs-m,13px)}" +
      ".dc-setup{margin-top:10px;border:1px solid #E3E6EB;border-radius:10px;padding:10px 12px}.dc-setup>b{margin-bottom:6px}" +
      ".dc-e{background:#FDECEC;color:#8A1F1F;border-radius:10px;padding:8px 10px}.dc-x{color:#69717D;font-size:var(--fs-s,12.5px);margin-top:10px}.dc-x a{cursor:pointer;text-decoration:underline}" +
      ".dc-hist{background:#fff;border:1px solid #E3E6EB;border-radius:14px;padding:12px 14px;margin:0 0 14px}.dc-hh{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.dc-hh .sp{flex:1}" +
      ".dc-seg{display:inline-flex;border:1px solid #E3E6EB;border-radius:14px;overflow:hidden}.dc-seg button{height:26px;padding:0 12px;border:0;background:#fff;font-weight:600;font-size:var(--fs-s,12.5px);cursor:pointer;color:#69717D}.dc-seg button.on{background:#3D7FC4;color:#fff}" +
      ".dc-tr{color:#4A525E;font-size:var(--fs-m,13px);margin:6px 0 10px}.dc-ch{display:flex;align-items:stretch;gap:2px;height:120px;border-bottom:1px solid #E3E6EB}" +
      ".dc-c{flex:1;position:relative;cursor:pointer;border-radius:4px 4px 0 0;min-width:0}.dc-c:hover,.dc-c.on{background:#EEF3FA}.dc-st{position:absolute;left:12%;right:12%;bottom:0;top:0;display:flex;flex-direction:column;justify-content:flex-end}" +
      ".dc-st i{display:block;width:100%}.dc-st i.e,.dc-lg i.e{background:#C62828}.dc-st i.w,.dc-lg i.w{background:#E3A008}.dc-st i:first-child{border-radius:3px 3px 0 0}" +
      ".dc-k{position:absolute;left:30%;right:30%;bottom:0;background:#1C2128;border-radius:2px 2px 0 0;min-height:3px}.dc-lg i.k{background:#1C2128}" +
      ".dc-tm{display:flex;flex-wrap:wrap;gap:4px 6px;margin-top:8px;font-size:var(--fs-s,12px);color:#4A525E}.dc-tm b{width:100%;font-weight:600;color:#69717D}.dc-tm span{background:#F6F7F9;border-radius:6px;padding:2px 7px;font-variant-numeric:tabular-nums}" +
      ".dc-o{position:absolute;left:50%;width:7px;height:7px;margin:0 0 -3px -3.5px;border-radius:50%;background:#3D7FC4;border:1px solid #fff}" +
      ".dc-ax{display:flex;gap:2px;font-size:var(--fs-s,11px);color:#69717D;margin-top:3px}.dc-ax span{flex:1;min-width:0;white-space:nowrap;overflow:visible}" +
      ".dc-lg{display:flex;gap:14px;flex-wrap:wrap;font-size:var(--fs-s,12px);color:#69717D;margin-top:8px}.dc-lg span{display:inline-flex;align-items:center;gap:5px}.dc-lg i{display:inline-block;width:10px;height:10px;border-radius:2px}.dc-lg .dc-o{position:static;margin:0}" +
      ".dc-det{margin-top:12px;border-top:1px solid #E3E6EB;padding-top:10px}.dc-m{display:flex;gap:10px;align-items:flex-start;padding:7px 0 7px 10px;border-left:3px solid #C9CED6;margin-top:6px}" +
      ".dc-m.error{border-left-color:#C62828}.dc-m.warning{border-left-color:#E3A008}.dc-m .n{font-weight:var(--fw-b,700);min-width:34px;color:#4A525E}" +
      ".dc-tt{width:100%;border-collapse:collapse;margin-top:8px;font-size:var(--fs-m,13px)}.dc-tt th{text-align:left;color:#69717D;font-weight:600;font-size:var(--fs-s,12px);padding:4px 6px;border-bottom:1px solid #E3E6EB}" +
      ".dc-tt td{padding:5px 6px;border-bottom:1px solid #F0F2F5;word-break:break-word}.dc-tt .n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}" +
      ".dc-tt .st{font-size:var(--fs-s,12px);color:#69717D}.dc-tt .st.safe{color:#2F659E;font-weight:600}.dc-tt .st.applied{color:#2E7D4F}.dc-tt .st.used{color:#9A6A00}" +
      "@media (max-width:700px){#fhempyDoctor{border-radius:0;padding:12px}.dc-n{min-width:0;flex:1}}" +
      "</style>");
  }
  function url(l) {
    if (l.type === "DOIF" && data.editor) return FW_root + "?detail=" + encodeURIComponent(data.editor) + "#rule=" + encodeURIComponent(l.name);
    return FW_root + "?detail=" + encodeURIComponent(l.name);
  }
  function a(l, cls) {
    return '<a class="' + cls + '" href="' + esc(url(l)) + '" title="' + esc(l.name + (l.type ? " (" + l.type + ")" : "")) + '">' + esc(l.label || l.name) + "</a>";
  }
  // the title with the device or rule as link; links which aren't in the
  // title (log messages) as chips below
  function title(f) {
    var h = esc(f.title), rest = [];
    (f.links || []).forEach(function (l, i) {
      var t = esc(l.label || l.name), p = i === 0 && f.kind !== "log" ? h.indexOf(t) : -1;
      if (p >= 0) h = h.substr(0, p) + a(l, "dc-a") + h.substr(p + t.length);
      else if (!f.setup) rest.push(l);
    });
    return "<b>" + h + "</b>" + (rest.length ? '<div class="dc-l"><span>' + esc(tr("about")) + "</span>" + rest.map(function (l) { return a(l, "dc-chip"); }).join("") + "</div>" : "");
  }
  function confirmBox(f) {
    var l = (f.links || [])[0] || { name: f.device }, used = f.used_by || [];
    return '<div class="dc-ask"><b>' + esc(tr("delAsk", { d: l.label || l.name })) + "</b>" +
      (used.length ? "<p>" + esc(tr("delUsed")) + '</p><div class="dc-l">' + used.map(function (u) { return a(u, "dc-chip"); }).join("") + "</div>" : "") +
      "<p>" + esc(tr("delNote")) + '</p><div class="dc-b"><button type="button" class="x" data-del-yes="' + esc(f.device) + '">' + esc(tr("delYes")) + "</button>" +
      '<button type="button" data-del-no="' + esc(f.id) + '">' + esc(tr("cancel")) + "</button></div></div>";
  }
  // 2026.12.05 10:00:01 -> "heute 10:00:01" / "Fr 05.12. 10:00:01"
  function when(t) {
    var d = new Date(t.substr(0, 10).replaceAll(".", "-") + "T12:00:00"), now = new Date(), clock = t.substr(11, 8);
    var day = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12) - d;
    if (Math.abs(day) < 3600000) return tr("today") + " " + clock;
    if (Math.abs(day - 86400000) < 3600000) return tr("yesterday") + " " + clock;
    return T[lang].dayNames[d.getDay()] + " " + t.substr(8, 2) + "." + t.substr(5, 2) + ". " + clock;
  }
  function details(f) {
    if (f.kind !== "log") return '<div class="dc-d">' + esc(f.detail) + "</div>";
    var times = (f.times || []).slice().reverse();
    var h = '<div class="dc-d">' + esc(f.detail.split("\n").slice(1).join("\n") || f.title) + "</div>";
    h += '<div class="dc-tm"><b>' + esc(tr(times.length < f.count ? "timesOf" : "timesAll", { n: times.length, c: f.count })) + "</b>" +
      times.map(function (t) { return "<span>" + esc(when(t)) + "</span>"; }).join("") + "</div>";
    if (f.first) h += '<div class="dc-x" style="margin-top:6px">' + esc(tr("firstSeen", { t: when(f.first) })) + ' · <a data-act="tochart">' + esc(tr("inChart")) + "</a></div>";
    return h;
  }
  function btn(primary, attr, value, text) {
    return { primary: primary, html: '<button type="button"' + (primary ? ' class="p"' : "") + " " + attr + '="' + esc(value) + '">' + esc(text) + "</button>" };
  }
  // the button of one fix: {primary, html} or null
  function fixButton(f, x) {
    var first = (f.links || [])[0], rule = first && RULES[first.type], single = f.fixes.length === 1;
    if (x.editor) return btn(true, "data-go", FW_root + "?detail=" + encodeURIComponent(x.editor) + "#rule=" + encodeURIComponent(x.rule), tr("editor"));
    if (x.open) return btn(single, "data-go", FW_root + "?detail=" + encodeURIComponent(x.open), tr(rule ? "openRule" : "open"));
    if (x.delete) return { primary: false, html: '<button type="button" class="d" data-del="' + esc(f.id) + '">' + esc(tr("del")) + "</button>" };
    if (x.log) return data.logfile ? btn(false, "data-go", FW_root + "/FileLog_logWrapper?dev=Logfile&type=text&file=" + encodeURIComponent(data.logfile), tr("log")) : null;
    if (x.fix === "forget_log") return btn(true, "data-fix", f.id, tr("forget"));
    if (x.fix) return btn(!/^((events|spikes)_measure|bosest_keep)$/.test(x.fix) && !/^(presence|sysmon|zigbee|shelly|twin)_undo/.test(x.fix), "data-fix", x.fix, tr(x.label || x.fix, { d: x.name }));
    return null;
  }
  function buttons(f) {
    if (ask[f.id]) return confirmBox(f);
    var main = [], rest = [];
    (f.fixes || []).forEach(function (x) {
      var b = fixButton(f, x);
      if (b) (b.primary ? main : rest).push(b.html);
    });
    // the blue button always comes first
    var h = main.concat(rest).join("");
    if (f.detail && f.kind !== "battery") h += '<button type="button" class="q" data-more="' + esc(f.id) + '">' + esc(tr("more")) + "</button>";
    if (!f.setup) h += '<button type="button" class="q" data-ignore="' + esc(f.id) + '">' + esc(tr("ignore")) + "</button>";
    return '<div class="dc-b">' + h + "</div>";
  }
  // devices which are being switched over: the module draws its steps, the
  // same as in autodiscovery (fhempySetupPages)
  function setupBoxes(f) {
    return f.links.map(function (l) {
      return '<div class="dc-setup"><b>' + a(l, "dc-a") + '</b><div data-setup="' + esc(l.name) + '"></div></div>';
    }).join("");
  }
  function drawSetups(items) {
    items.filter(function (f) { return f.setup; }).forEach(function (f) {
      function drawAll() {
        root.find(".dc-f").filter(function () { return $(this).attr("data-id") === f.id; }).find("[data-setup]").each(function () {
          if (!this.childNodes.length) window.fhempySetupPages[f.setup.module](this, $(this).attr("data-setup"), lang);
        });
      }
      if (window.fhempySetupPages?.[f.setup.module]) drawAll();
      else if (!setupScripts[f.setup.page]) {
        setupScripts[f.setup.page] = true;
        $.getScript(FW_root + "/fhempy/" + f.setup.page, function () { drawSetups(data.findings || []); });
      }
    });
  }
  function show() { keep(draw); }
  function draw() {
    var items = data.findings || [], counts = { error: 0, warning: 0, info: 0 };
    items.forEach(function (f) { counts[f.level]++; });
    var h = '<div class="dc-top"><h2>' + esc(tr("title")) + '</h2><span class="s">' + (data.checked ? esc(tr("checked", { t: data.checked })) : "") +
      '</span><span class="sp"></span>' +
      (items.length ? '<button type="button" data-act="read">' + esc(tr("allRead")) + "</button>" : "") +
      '<button type="button" data-act="check">' + esc(tr("again")) + "</button></div>";
    var histBox = '<div class="dc-hist"></div><div class="dc-hist dc-spikes"></div><div class="dc-hist dc-top10"></div>';
    if (!items.length) {
      h += '<div class="dc-ok" style="margin-bottom:14px"><span style="font-size:30px">✅</span><div><b>' + esc(tr("ok")) + "</b>" + esc(tr("okSub")) + "</div></div>" + histBox;
    } else {
      h += '<div class="dc-sum">' + ["error", "warning", "info"].map(function (l) {
        return '<div class="dc-n ' + l.charAt(0) + '"><b>' + counts[l] + "</b>" + esc(tr(l)) + "</div>";
      }).join("") + "</div>" + histBox;
      // notes first, then errors and warnings
      ["info", "error", "warning"].forEach(function (l) {
        var list = items.filter(function (f) { return f.level === l; });
        if (!list.length) return;
        h += '<div class="dc-h">' + esc(tr(l)) + " (" + list.length + ")</div>";
        list.forEach(function (f) {
          h += '<div class="dc-f ' + l + '" data-id="' + esc(f.id) + '"><div class="dc-r"><span class="dc-i">' + (T[lang].kinds[f.kind] || "•") + '</span><div class="dc-t">' + title(f) +
            (f.help ? "<p>" + esc(f.help) + "</p>" : "") +
            (f.setup ? setupBoxes(f) : "") +
            (open[f.id] && f.detail ? details(f) : "") + buttons(f) + "</div></div></div>";
        });
      });
    }
    if (data.read) h += '<div class="dc-x">' + esc(tr("read", { n: data.read })) + ' · <a data-act="unread">' + esc(tr("unread")) + "</a></div>";
    if (data.ignored) h += '<div class="dc-x">' + esc(tr("ignored", { n: data.ignored })) + ' · <a data-act="unignore">' + esc(tr("unignore")) + "</a></div>";
    root.html(h);
    drawSetups(items);
    drawHistory();
    drawSpikes();
    drawTop();
  }
  // FHEM answers a set empty when fhempy needs longer than 50 ms: the page
  // waits until the findings have a new version
  function showError(text) {
    var box = $('<div class="dc-e"></div>').text(text), card = root.find(".dc-f").filter(function () { return $(this).attr("data-id") === held; });
    if (card.length) card.append(box); else root.prepend(box);
  }
  function setThen(c) {
    var before = data ? data.version : -1, tries = 0;
    root.css("opacity", 0.6);
    function wait() {
      cmd("get " + device + " findings", function (r) {
        var d = null;
        try { d = JSON.parse(r); } catch (e) { d = null; }
        if (d && d.version === before && ++tries < 60) { setTimeout(wait, 250); return; }
        root.css("opacity", 1);
        load();
      });
    }
    cmd("set " + device + " " + c, function (r) {
      if (r && r.trim()) { root.css("opacity", 1); load(function () { showError(r); }); return; }
      wait();
    });
  }

  // first, before the handlers below draw again
  root[0].addEventListener("click", function (e) { held = $(e.target).closest(".dc-f").attr("data-id") || null; }, true);
  root.on("click", "[data-go]", function () {
    location.href = $(this).attr("data-go");
  });
  root.on("click", "[data-del]", function () { ask[$(this).attr("data-del")] = true; show(); });
  root.on("click", "[data-del-no]", function () { delete ask[$(this).attr("data-del-no")]; show(); });
  root.on("click", "[data-del-yes]", function () { ask = {}; setThen("delete " + $(this).attr("data-del-yes")); });
  root.on("click", "[data-fix]", function () { setThen("fix " + $(this).attr("data-fix")); });
  root.on("click", "[data-ignore]", function () { setThen("ignore " + $(this).attr("data-ignore")); });
  root.on("click", "[data-more]", function () {
    var id = $(this).attr("data-more"), before = focus;
    open[id] = !open[id];
    // the history above marks the log message whose details are open
    if (id.indexOf("log:") === 0) {
      if (open[id]) focus = id;
      else if (focus === id) focus = null;
    }
    show();
    if (focus !== before) loadHistory();
  });
  root.on("click", "[data-act=tochart]", function () {
    var top = root.find(".dc-hist").offset().top - 60;
    $("html,body").animate({ scrollTop: top }, 200);
  });
  root.on("click", "[data-act=check]", function () { setThen("check"); });
  root.on("click", "[data-act=unignore]", function () { setThen("unignore_all"); });
  root.on("click", "[data-unit]", function () {
    var u = $(this).attr("data-unit");
    if (u === unit) return;
    unit = u; sel = null; det = null; loadHistory();
  });
  root.on("click", ".dc-c", function () {
    var key = $(this).attr("data-key");
    if (sel === key) { sel = null; det = null; showHistory(); return; }
    sel = key; det = null; showHistory(); loadDetail(key);
  });
  root.on("click", "[data-act=read]", function () { setThen("mark_all_read"); });
  root.on("click", "[data-act=topall]", function () { topAll = !topAll; showTop(); });
  root.on("click", "[data-act=spikeall]", function () { spikeAll = !spikeAll; keep(drawSpikes); });
  root.on("click", "[data-act=unread]", function () { setThen("unread_all"); });

  css();
  root.html('<div class="dc-x">' + esc(tr("loading")) + "</div>");
  load();
}
