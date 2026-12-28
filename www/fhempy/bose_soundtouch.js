/*
 * Steps of the switch over of a Bose SoundTouch speaker for FHEMWEB, live on
 * the device page and in the tiles of autodiscovery and doctor.
 * fhempyBoseSetup.page(selector): box on the device page, data-setup has the
 *   name and the status, hidden without a switch over
 * fhempyBoseSetup.watch(device): a switch over was started on the page
 * fhempySetupPages.bose_soundtouch(element, device, language): tile of
 *   autodiscovery and doctor, language "DE" or "EN" (default: browser)
 * The status is read with get <device> setup_status while something happens.
 */
/* global FW_cmd, FW_root, $ */
(function () {
  "use strict";

  /* key: [German, English] */
  var TEXTS = {
    title: ["Umstellung auf fhempy", "Switching over to fhempy"],
    doneTitle: ["Fertig, der Lautsprecher läuft über fhempy", "Done, the speaker runs with fhempy"],
    doneAll: ["Fertig, alles übernommen", "Done, everything was taken over"],
    failTitle: ["Das hat noch nicht geklappt", "That didn't work yet"],
    backTitle: ["Zurück zu BOSEST", "Back to BOSEST"],
    created: ["Gerät angelegt", "Device created"],
    taken: ["Gerät übernommen (Name, Räume, Regeln)", "Device taken over (name, rooms, rules)"],
    presets: ["Presets sichern", "Save the presets"],
    presetsDone: ["Presets gesichert", "Presets saved"],
    restart: ["Lautsprecher startet neu, dauert etwa eine Minute", "Speaker restarts, takes about a minute"],
    restartTodo: ["Lautsprecher neu starten", "Restart the speaker"],
    restartDone: ["Lautsprecher neu gestartet", "Speaker restarted"],
    check: ["Presets prüfen", "Check the presets"],
    checkDone: ["Lautsprecher ist wieder da, Presets geprüft", "Speaker is back, presets checked"],
    connect: ["Verbindung zum Lautsprecher", "Connecting to the speaker"],
    stay: ["Bitte den Lautsprecher solange nicht ausstecken. Du kannst diese Seite verlassen, es läuft weiter.",
      "Please don't unplug the speaker. You can leave this page, it goes on."],
    missing: ["%1 von %2 Presets meldet der Lautsprecher noch nicht. Sie sind in fhempy gesichert und kommen meist nach ein paar Minuten.",
      "The speaker doesn't report %1 of %2 presets yet. They are saved in fhempy and usually show up after a few minutes."],
    note: ["Noch zu tun: ", "Still to do: "],
    save: ["Konfiguration speichern", "Save config"],
    saveHint: ["Bitte noch die FHEM-Konfiguration speichern, sonst ist die Umstellung nach einem FHEM-Neustart weg.",
      "Please save the FHEM configuration, otherwise the switch over is gone after a restart of FHEM."],
    saved: ["✓ Gespeichert", "✓ Saved"],
    speak: ["Test-Ansage", "Test announcement"],
    speakText: ["Hallo, ich bin umgestellt und funktioniere", "Hello, I am switched over and working"],
    left: ["Noch mit BOSEST: %1. Stelle alle um, gemischte Gruppen spielen nicht zusammen.",
      "Still with BOSEST: %1. Switch over all of them, mixed groups can't play together."],
    retry: ["Nochmal versuchen", "Try again"],
    back: ["Zurück zu BOSEST", "Back to BOSEST"],
    backBusy: ["Der Lautsprecher bekommt die Bose-Adressen zurück und startet neu, das Gerät wird wieder mit BOSEST angelegt.",
      "The speaker gets the Bose addresses back and restarts, the device is defined for BOSEST again."],
    backDone: ["Das Gerät läuft wieder mit BOSEST. Der Lautsprecher startet noch neu, das dauert etwa eine Minute.",
      "The device runs with BOSEST again. The speaker still restarts, that takes about a minute."],
    backOffline: ["Das Gerät läuft wieder mit BOSEST. Der Lautsprecher war nicht erreichbar und behält deshalb vorerst die Adressen von fhempy. Du kannst jederzeit wieder umsteigen.",
      "The device runs with BOSEST again. The speaker couldn't be reached, so it keeps the addresses of fhempy for now. You can switch over again at any time."],
    reload: ["Seite neu laden", "Reload the page"],
    waiting: ["%1 steuert diesen Lautsprecher noch. Die Geräteseite erklärt, wie fhempy ihn übernimmt.",
      "%1 still controls this speaker. The device page explains how fhempy takes it over."],
    off: ["Das Attribut local_cloud steht auf off, der Lautsprecher wird nicht umgestellt.",
      "The attribute local_cloud is off, the speaker isn't switched over."],
    offline: ["Der Lautsprecher antwortet nicht. Steckt er in der Steckdose und ist er im WLAN? Dann versuche es nochmal.",
      "The speaker doesn't answer. Is it plugged in and connected to the WiFi? Then try again."],
    not_back: ["Der Lautsprecher hat sich nach dem Neustart nicht zurückgemeldet. Zieh den Stecker, warte 10 Sekunden und steck ihn wieder ein. " +
      "Sobald er im WLAN ist, geht es hier von selbst weiter.",
      "The speaker didn't come back after its restart. Unplug it, wait 10 seconds and plug it in again. " +
      "It goes on here by itself as soon as the speaker is in the WiFi."],
    not_kept: ["Der Lautsprecher hat die neuen Adressen nach dem Neustart nicht behalten. Versuche es nochmal.",
      "The speaker didn't keep the new addresses after its restart. Try again."],
    port: ["Ein anderes Programm nutzt schon den Port %1. Setze beim Gerät das Attribut cloud_port auf einen freien Port, z. B. 18091.",
      "Another program already uses the port %1. Set the attribute cloud_port of the device to a free port, e.g. 18091."],
    other_cloud: ["Der Lautsprecher nutzt nach dem Neustart wieder %1. Die Geräteseite erklärt, wie du das löst.",
      "The speaker uses %1 again after its restart. The device page explains how to solve this."],
    backFailed: ["Der Weg zurück zu BOSEST hat nicht geklappt, das Gerät läuft weiter mit fhempy.",
      "Going back to BOSEST didn't work, the device still runs with fhempy."],
    error: ["Der Lautsprecher ließ sich nicht umstellen. Deine Presets sind nicht verloren. Versuche es nochmal.",
      "The speaker couldn't be switched over. Your presets aren't lost. Try again."]
  };
  var german = /^de/i.test((navigator.languages && navigator.languages[0]) || navigator.language || "") ? 0 : 1;
  var ACTIVE = { connect: 1, presets: 1, restart: 1, check: 1, back: 1 };
  /* device -> {status, views: [{element, tile}], timer} */
  var devices = {};

  function tr(key, a, b) {
    return TEXTS[key][german].replace("%1", a).replace("%2", b);
  }
  function esc(text) {
    return $("<div>").text(String(text)).html().replace(/"/g, "&quot;");
  }
  function run(command, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(command) + "&XHR=1", function (answer) { cb(String(answer || "").trim()); });
  }

  function css() {
    if ($("#fhempyBoseCss").length) return;
    $("head").append('<style id="fhempyBoseCss">' +
      ".fhempyBose{line-height:1.4;font-size:13px}" +
      ".fhempyBoseBox{border:1px solid rgba(128,128,128,0.45);border-radius:12px;padding:12px 16px;margin:8px 0;max-width:560px;font-size:14px}" +
      ".fhempyBose .fbTitle{font-weight:600;margin-bottom:6px}" +
      ".fhempyBose .fbStep{display:flex;gap:8px;margin:3px 0}" +
      ".fhempyBose .fbMark{flex:none;width:18px;height:18px;display:inline-flex;align-items:center;justify-content:center;font-weight:700}" +
      ".fhempyBose .fbOk .fbMark,.fhempyBose .fbGood{color:#3fa34d}" +
      ".fhempyBose .fbTodo{opacity:0.6}" +
      ".fhempyBose .fbBad .fbMark,.fhempyBose .fbFail{color:#d64545}" +
      ".fhempyBose .fbSpin{width:12px;height:12px;border:2px solid #4B8BBE;border-top-color:transparent;border-radius:50%;animation:fbTurn 1s linear infinite}" +
      "@keyframes fbTurn{to{transform:rotate(360deg)}}" +
      ".fhempyBose p{margin:8px 0 0}" +
      ".fhempyBose .fbSmall{opacity:0.75;font-size:12px;overflow-wrap:anywhere}" +
      ".fhempyBose .fbBtns{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}" +
      ".fhempyBose button{padding:5px 14px;border-radius:14px;border:none;background:#4B8BBE;color:#fff;font:inherit;cursor:pointer}" +
      ".fhempyBose button.fbGrey{background:rgba(128,128,128,0.35);color:inherit}" +
      ".fhempyBose button[disabled]{opacity:0.6;cursor:default}" +
      "</style>");
  }

  function button(action, key, grey) {
    return '<button type="button" data-do="' + action + '"' + (grey ? ' class="fbGrey"' : "") + ">" + esc(tr(key)) + "</button>";
  }
  function paragraph(text, cls) {
    return "<p" + (cls ? ' class="' + cls + '"' : "") + ">" + esc(text) + "</p>";
  }

  function steps(s) {
    var restarting = s.phase == "restart";
    var list = [
      ["taken", s.bosest ? "taken" : "created"],
      [s.phase == "connect" ? "connect" : "presets", "presetsDone"],
      [restarting ? "restart" : "restartTodo", "restartDone"],
      ["check", "checkDone"]
    ];
    return list.map(function (step, i) {
      var cls = "fbTodo", mark = "○", text = tr(step[0]);
      if (i < s.done) { cls = "fbOk"; mark = "✓"; text = tr(step[1]); }
      else if (i == s.done && s.phase == "failed") { cls = "fbBad"; mark = "✕"; }
      else if (i == s.done && ACTIVE[s.phase]) { cls = "fbNow"; mark = '<span class="fbSpin"></span>'; }
      return '<div class="fbStep ' + cls + '"><span class="fbMark">' + mark + "</span><span>" + esc(text) + "</span></div>";
    }).join("");
  }

  function doneHtml(s) {
    var missing = s.presets.missing || 0;
    return (missing ? paragraph(tr("missing", missing, s.presets.saved)) : "") +
      (s.note ? paragraph(tr("note") + s.note) : "") +
      (s.left.length ? paragraph(tr("left", s.left.join(", "))) : "") +
      paragraph(tr("saveHint")) +
      '<div class="fbBtns">' + button("save", "save") + button("speak", "speak", true) + "</div>";
  }

  function failHtml(s) {
    var key = s.error == "back" ? "backFailed" : TEXTS[s.error] ? s.error : "error";
    return paragraph(tr(key, s.detail)) +
      (s.detail && key != "port" && key != "other_cloud" ? paragraph(s.detail, "fbSmall") : "") +
      '<div class="fbBtns">' + button("retry", "retry") + (s.bosest ? button("back", "back", true) : "") + "</div>";
  }

  function draw(view, s) {
    var el = $(view.element), title, body, cls = "";
    el.addClass("fhempyBose").toggleClass("fhempyBoseBox", !view.tile);
    if (!view.tile && !s.visible) { el.hide(); return; }
    if (s.phase == "back" || s.phase == "bosest") {
      title = "backTitle";
      body = paragraph(tr(s.phase == "back" ? "backBusy" : s.offline ? "backOffline" : "backDone")) +
        (s.phase == "bosest" && !view.tile ? '<div class="fbBtns">' + button("reload", "reload") + "</div>" : "");
    } else if (s.phase == "waiting" || s.phase == "off") {
      title = "title";
      body = paragraph(tr(s.phase, s.detail));
    } else {
      title = "title";
      body = steps(s);
      if (s.phase == "done") { title = s.bosest ? "doneAll" : "doneTitle"; cls = " fbGood"; body += doneHtml(s); }
      else if (s.phase == "failed") { title = "failTitle"; cls = " fbFail"; body += failHtml(s); }
      else body += paragraph(tr("stay"), "fbSmall");
    }
    el.show().html('<div class="fbTitle' + cls + '">' + esc(tr(title)) + "</div>" + body + '<p class="fbFail fbAnswer"></p>');
    el.find("button").click(function () { action(view, this); });
    /* the result and its buttons, the tile may be at the end of the dialog */
    if (view.drawn && view.tile && !ACTIVE[s.phase]) view.element.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  function action(view, btn) {
    var name = view.device, what = $(btn).data("do");
    function answer(text) {
      btn.disabled = false;
      $(view.element).find(".fbAnswer").text(text);
    }
    if (what == "reload") { location.reload(); return; }
    btn.disabled = true;
    if (what == "save") {
      run("save", function (text) {
        if (/^Wrote configuration/.test(text) || !text) $(btn).text(tr("saved"));
        else answer(text);
      });
      return;
    }
    if (what == "speak") {
      run("set " + name + " speak " + tr("speakText"), answer);
      return;
    }
    var offline = /^(offline|not_back)$/.test((entry(name).status || {}).error);
    entry(name).back = what == "back" ? { phase: "bosest", offline: offline } : null;
    run("set " + name + " " + (what == "back" ? "back_to_bosest" : "local_cloud_setup"), function (text) {
      if (text) answer(text);
      else watch(name);
    });
  }

  function entry(name) {
    return devices[name] = devices[name] || { status: null, views: [], timer: null, drawn: "" };
  }

  function update(name, status) {
    var e = entry(name), before = e.drawn;
    e.views = e.views.filter(function (v) { return document.body.contains(v.element); });
    e.status = status;
    /* drawn again only if something changed: keeps the buttons usable */
    e.drawn = JSON.stringify($.extend({}, status, { seconds: 0 }));
    e.views.forEach(function (v) {
      if (!v.drawn || e.drawn != before) draw(v, status);
      v.drawn = true;
    });
  }

  /* seconds until the status is read again, 0: nothing happens any more */
  function interval(s) {
    if (ACTIVE[s.phase]) return 2;
    /* a speaker which was plugged in again goes on by itself */
    return s.phase == "failed" || s.phase == "waiting" ? 10 : 0;
  }

  function plan(name) {
    var e = entry(name), wait = e.status ? interval(e.status) : 2;
    clearTimeout(e.timer);
    if (wait && e.views.length) e.timer = setTimeout(function () { read(name); }, wait * 1000);
  }

  /* a device of BOSEST has no status any more */
  function checkBack(name) {
    run("list " + name + " TYPE", function (answer) {
      var e = entry(name);
      if (/\sBOSEST\s*$/.test(answer)) update(name, $.extend({}, e.status, e.back));
      plan(name);
    });
  }

  function read(name) {
    run("get " + name + " setup_status", function (answer) {
      var e = entry(name), status;
      try { status = JSON.parse(answer); } catch (err) { status = null; }
      if (status && status.phase) update(name, status);
      else if (e.back) { checkBack(name); return; }
      plan(name);
    });
  }

  function watch(name) {
    clearTimeout(entry(name).timer);
    read(name);
  }

  function tile(element, name, language) {
    var e = entry(name);
    if (language) german = language === "DE" ? 0 : 1;
    css();
    e.views.push({ element: element, device: name, tile: true });
    if (e.status) { update(name, e.status); plan(name); }
    else watch(name);
  }

  function page(selector) {
    var element = $(selector)[0];
    if (!element) return;
    var data = JSON.parse(element.getAttribute("data-setup"));
    css();
    entry(data[0]).views.push({ element: element, device: data[0], tile: false });
    update(data[0], data[1]);
    if (data[1].visible || data[1].phase == "connect") plan(data[0]);
  }

  window.fhempyBoseSetup = { page: page, watch: watch };
  window.fhempySetupPages = window.fhempySetupPages || {};
  window.fhempySetupPages.bose_soundtouch = tile;
})();
