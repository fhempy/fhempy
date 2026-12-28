/* Getting started (fhempy getting_started): checklist for a new FHEM, each
   step opens the module installer with its module. */
/* global FW_cmd, FW_root, $, fhempyModules */
function fhempyStart(device) {
  "use strict";
  var T = {
    DE: {
      title: "Erste Schritte", sub: "{h} von {n} erledigt", allDone: "Alles eingerichtet",
      allDoneSub: "Du kannst diese Checkliste jetzt löschen oder als Übersicht behalten.",
      setup: "Einrichten", open: "Öffnen", skip: "Überspringen", unskip: "Doch einrichten",
      done: "Erledigt", skipped: "Übersprungen", de: "Deutsch", en: "English", loading: "Lade …",
      noAnswer: "FHEM oder fhempy ist gerade beschäftigt und hat nicht geantwortet. Bitte die Seite in einer Minute neu laden."
    },
    EN: {
      title: "Getting started", sub: "{h} of {n} done", allDone: "All set up",
      allDoneSub: "You can delete this checklist now or keep it as an overview.",
      setup: "Set up", open: "Open", skip: "Skip", unskip: "Set up after all",
      done: "Done", skipped: "Skipped", de: "Deutsch", en: "English", loading: "Loading …",
      noAnswer: "FHEM or fhempy is busy and didn't answer. Please reload the page in a minute."
    }
  };
  var root = $("#fhempyStart"), lang = /^de/i.test(navigator.language || "") ? "DE" : "EN", data = null, timer = null;

  function tr(k, v) { return (T[lang][k] || k).replace(/\{(\w)\}/g, function (m, x) { return v && v[x] !== undefined ? v[x] : m; }); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function cmd(c, cb) { FW_cmd(FW_root + "?cmd=" + encodeURIComponent(c) + "&XHR=1", function (r) { if (cb) cb(r); }); }

  function css() {
    if ($("#fhempyStartCss").length) return;
    $("head").append('<style id="fhempyStartCss">' +
      "#fhempyStart{max-width:760px;margin:8px 0 16px}" +
      "#fhempyStart .gs-head{display:flex;align-items:center;gap:12px;margin-bottom:10px}" +
      "#fhempyStart .gs-head h3{margin:0;font-size:1.3em}" +
      "#fhempyStart .gs-bar{flex:1;height:8px;border-radius:4px;background:rgba(128,128,128,.25);overflow:hidden}" +
      "#fhempyStart .gs-bar i{display:block;height:100%;background:#4B8BBE}" +
      "#fhempyStart .gs-step{display:flex;align-items:flex-start;gap:12px;padding:10px 12px;margin:6px 0;border:1px solid rgba(128,128,128,.3);border-radius:10px}" +
      "#fhempyStart .gs-step.gs-ok,#fhempyStart .gs-step.gs-skip{opacity:.65}" +
      "#fhempyStart .gs-icon{font-size:1.6em;line-height:1.2}" +
      "#fhempyStart .gs-body{flex:1}" +
      "#fhempyStart .gs-body b{display:block;margin-bottom:2px}" +
      "#fhempyStart .gs-tag{font-size:.85em;margin-left:6px}" +
      "#fhempyStart .gs-act{display:flex;flex-wrap:wrap;gap:6px;align-items:center}" +
      "#fhempyStart button{cursor:pointer;padding:4px 12px;border-radius:12px;border:1px solid #4B8BBE;background:#4B8BBE;color:#fff}" +
      "#fhempyStart button.gs-light{background:transparent;color:inherit;border-color:rgba(128,128,128,.5)}" +
      "#fhempyStart .gs-done{padding:12px;border-radius:10px;background:rgba(75,139,190,.15)}" +
      "</style>");
  }

  // FHEM answers empty when fhempy didn't answer in time (e.g. right after a
  // start): ask again, then say so instead of showing an empty page
  function load(tries) {
    tries = tries || 0;
    cmd("get " + device + " status", function (r) {
      try { data = JSON.parse(r); } catch (e) {
        var text = String(r || "").trim();
        if (!text && tries < 5) {
          clearTimeout(timer);
          timer = setTimeout(function () { load(tries + 1); }, 1000 * (tries + 1));
          return;
        }
        root.html("<div>" + esc(text || tr("noAnswer")) + "</div>");
        return;
      }
      lang = data.lang === "DE" ? "DE" : "EN";
      show();
    });
  }
  /* set answers which take a while come back empty: ask again shortly */
  function reloadSoon(ms) {
    clearTimeout(timer);
    timer = setTimeout(function () { load(); }, ms || 600);
  }

  function actions(s) {
    var h = "";
    if (s.id === "language") {
      // the chosen language is filled with a check mark like a selected
      // option, the other one is light (it looked chosen before)
      ["DE", "EN"].forEach(function (lang) {
        var chosen = data.language === lang;
        var other = !chosen && (data.language === "DE" || data.language === "EN");
        var attr = "";
        if (chosen) attr = ' aria-pressed="true"';
        else if (other) attr = ' class="gs-light"';
        h += '<button type="button" data-lang="' + lang + '"' + attr + ">" +
          (chosen ? "✓ " : "") + esc(tr(lang.toLowerCase())) + "</button>";
      });
    } else if (s.done) {
      h += '<button type="button" class="gs-light" data-open="' + esc(s.device) + '">' + esc(tr("open")) + "</button>";
    } else if (!s.skipped) {
      h += '<button type="button" data-setup="' + esc(s.module) + '">' + esc(tr("setup")) + "</button>";
    }
    if (!s.done) {
      h += s.skipped
        ? '<button type="button" class="gs-light" data-unskip="' + esc(s.id) + '">' + esc(tr("unskip")) + "</button>"
        : '<button type="button" class="gs-light" data-skip="' + esc(s.id) + '">' + esc(tr("skip")) + "</button>";
    }
    return h;
  }

  function show() {
    css();
    var pct = data.total ? Math.round(100 * data.handled / data.total) : 0;
    var h = '<div class="gs-head"><h3>🚀 ' + esc(tr("title")) + "</h3>" +
      '<div class="gs-bar"><i style="width:' + pct + '%"></i></div>' +
      "<span>" + esc(tr("sub", { h: data.handled, n: data.total })) + "</span></div>";
    if (data.total && data.handled === data.total) {
      h += '<div class="gs-done"><b>' + esc(tr("allDone")) + "</b><br>" + esc(tr("allDoneSub")) + "</div>";
    }
    data.steps.forEach(function (s) {
      var cls = s.done ? " gs-ok" : (s.skipped ? " gs-skip" : "");
      var tag = s.done ? "✅ " + tr("done") : (s.skipped ? "⏭ " + tr("skipped") : "");
      h += '<div class="gs-step' + cls + '"><div class="gs-icon">' + esc(s.icon) + "</div>" +
        '<div class="gs-body"><b>' + esc(s.title) + (tag ? '<span class="gs-tag">' + esc(tag) + "</span>" : "") + "</b>" +
        esc(s.text) + "</div>" +
        '<div class="gs-act">' + actions(s) + "</div></div>";
    });
    root.html(h);
    root.find("[data-lang]").on("click", function () {
      cmd("set " + device + " language " + $(this).data("lang"), function () { location.reload(); });
    });
    root.find("[data-skip]").on("click", function () {
      cmd("set " + device + " skip " + $(this).data("skip"), function () { reloadSoon(); });
    });
    root.find("[data-unskip]").on("click", function () {
      cmd("set " + device + " unskip " + $(this).data("unskip"), function () { reloadSoon(); });
    });
    root.find("[data-open]").on("click", function () {
      location.href = FW_root + "?detail=" + encodeURIComponent($(this).data("open"));
    });
    root.find("[data-setup]").on("click", function () {
      var id = $(this).data("setup");
      jQuery.getScript(FW_root + "/fhempy/modules.js", function () {
        fhempyModules("", { id: id });
        /* the installer is a dialog: check again when it closes */
        $("#fhempyModules").on("dialogclose", function () { reloadSoon(2500); });
      });
    });
  }

  root.html("<div>" + esc(tr("loading")) + "</div>");
  load();
}
