/* Pages of ha_integration: state, setup dialog and devices of an integration
   of Home Assistant. The dialog comes from the integration (ha_forms.py). */
/* global $, fhempyPageApi, FW_root, FW_cmd */
function fhempyHaEsc(v) {
  "use strict";
  return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replace(/"/g, "&quot;");
}
function fhempyHaFill(text, x) {
  "use strict";
  return text.replace("{x}", function () { return x; });
}
function fhempyHaCss() {
  "use strict";
  if ($("#fhempyHaCss").length) return;
  $("head").append('<style id="fhempyHaCss">' +
    "#fhempyHa{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--md-on-surface,#1C2128);background:var(--md-low,#F4F5F7);border-radius:16px;padding:18px;margin:0 0 16px;max-width:720px;text-align:left;font-size:15px;line-height:1.45}" +
    "#fhempyHa *{box-sizing:border-box}#fhempyHa.busy{opacity:.6;pointer-events:none}" +
    ".hi-head{display:flex;align-items:center;gap:10px;margin:0 0 14px}.hi-head h2{color:inherit;margin:0;font-size:22px;flex:1}" +
    ".hi-state{font-size:13px;border-radius:12px;padding:3px 10px;background:var(--md-high,#E8EBEF);color:var(--md-on-surface-variant,#3A424D)}.hi-state.ok{background:#E3F3E8;color:#1E6B36}.hi-state.bad{background:#FDE8E6;color:#8C1D13}" +
    ".hi-card{background:var(--md-surface,#fff);border:1px solid var(--md-outline-variant,#E3E6EB);border-radius:14px;padding:16px;margin:0 0 12px}.hi-card h3{color:inherit;margin:0 0 6px;font-size:17px}.hi-card p{margin:0 0 14px;color:var(--md-on-surface-variant,#4A525E)}" +
    ".hi-f{margin:0 0 14px}.hi-f label{display:block;font-weight:600;margin:0 0 4px}.hi-f small{display:block;color:var(--md-on-surface-variant,#69717D);margin:4px 0 0}.hi-f .hi-err{color:var(--md-error,#B3261E)}" +
    "#fhempyHa .hi-f input:not([type=checkbox]),#fhempyHa .hi-f select,#fhempyHa .hi-f textarea{width:100%;max-width:none;margin:0;min-height:42px;border-radius:10px;border:1px solid var(--md-outline,#C9CED6);padding:8px 12px;font:inherit;background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128)}" +
    ".hi-f input[type=checkbox]{width:20px;height:20px;margin:0 8px 0 0;vertical-align:middle}" +
    "#fhempyHa .hi-b{border:1px solid var(--md-outline,#C9CED6);background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128);border-radius:10px;min-height:42px;padding:8px 16px;font:inherit;font-weight:600;cursor:pointer;margin:0 8px 0 0}" +
    "#fhempyHa .hi-b.p{background:var(--md-primary,#2F6DB0);border-color:var(--md-primary,#2F6DB0);color:var(--md-on-primary,#fff)}" +
    ".hi-row{display:flex;align-items:center;gap:8px;padding:10px 0;border-top:1px solid var(--md-outline-variant,#EEF0F3);flex-wrap:wrap}.hi-row:first-of-type{border-top:0}.hi-row .g{flex:1;min-width:150px}.hi-row small{display:block;color:var(--md-on-surface-variant,#69717D)}" +
    ".hi-msg{background:#FDE8E6;color:#8C1D13;border-radius:10px;padding:10px 12px;margin:0 0 12px;white-space:pre-wrap;overflow-wrap:anywhere}.hi-row:last-child{padding-bottom:0}" +
    // in the Fresh UI the page already stands in a card
    "html.fhth #fhempyHa{background:none;padding:0;margin:0;max-width:none}html.fhth .hi-card{background:var(--md-low)}html.fhth-dark .hi-state.ok{background:#1E3B28;color:#9BD8AE}" +
    "html.fhth-dark .hi-msg,html.fhth-dark .hi-state.bad{background:#5C1D18;color:#F9DEDC}" +
    "</style>");
}
// Value of a parameter in the address, a reload of the page doesn't use it again.
// The Fresh UI may build the same page twice: it stays until fhempyHaDone().
var fhempyHaParams = window.fhempyHaParams || {};
function fhempyHaParam(name) {
  "use strict";
  var url = new URL(location.href), value = url.searchParams.get(name);
  if (value !== null) {
    url.searchParams.delete(name);
    history.replaceState(history.state, "", url.href);
    fhempyHaParams[name] = { value: value, device: url.searchParams.get("detail") };
  }
  var param = fhempyHaParams[name];
  return param && param.device === url.searchParams.get("detail") ? param.value : null;
}
function fhempyHaDone() {
  "use strict";
  fhempyHaParams = {};
}
function fhempyHa(device) {
  "use strict";
  // key: [German, English]
  var TEXTS = {
    states: {
      starting: ["Wird gestartet …", "Starting …"],
      downloading: ["Wird heruntergeladen … Das dauert beim ersten Mal einige Minuten.", "Downloading … This takes some minutes the first time."],
      installing: ["Bibliotheken werden installiert … Das dauert beim ersten Mal einige Minuten.", "Installing libraries … This takes some minutes the first time."],
      "installation failed": ["Installation fehlgeschlagen, neuer Versuch in 15 Minuten", "Installation failed, next try in 15 minutes"],
      "setup required": ["Bereit zum Einrichten", "Ready to set up"],
      "login required": ["Bitte neu anmelden", "Please log in again"],
      connecting: ["Verbindet …", "Connecting …"],
      connected: ["Verbunden", "Connected"],
      "partly connected": ["Teilweise verbunden", "Partly connected"],
      disconnected: ["Nicht verbunden", "Not connected"],
      "not possible": ["Kann in FHEM nicht laufen", "Can't run in FHEM"],
      stopped: ["Gestoppt", "Stopped"]
    },
    // why an integration from GitHub can't run, {x}: detail
    why: {
      not_found: ["Das Repository gibt es auf GitHub nicht (mehr), oder es ist privat.", "The repository doesn't exist on GitHub (any more), or it is private."],
      no_integration: ["Im Repository ist keine Integration mit diesem Namen.", "The repository has no integration with this name."],
      version: ["Diese Integration braucht Home Assistant {x}. Die Teile, die fhempy davon mitbringt, sind älter. Mit einem späteren fhempy-Update kann es klappen.", "This integration needs Home Assistant {x}. The parts of it fhempy has are older. It may work after a later update of fhempy."],
      yaml: ["Diese Integration hat keinen Einrichtungsdialog, sie wird in Dateien von Home Assistant eingestellt.", "This integration has no setup dialog, it is configured in files of Home Assistant."],
      helper: ["Diese Integration rechnet nur mit Werten in Home Assistant.", "This integration only calculates with values in Home Assistant."],
      nothing: ["Diese Integration liefert nichts, was FHEM anzeigen oder schalten kann.", "This integration offers nothing FHEM can show or switch."],
      login: ["Die Anmeldung läuft über einen Dienst, den nur Home Assistant hat.", "The login needs a service only Home Assistant has."],
      web: ["Der Hersteller schickt die Daten an eine öffentliche Adresse von Home Assistant.", "The manufacturer sends the data to a public address of Home Assistant."],
      bluetooth: ["Diese Integration braucht eine Bluetooth-Verbindung zum Gerät, das geht noch nicht.", "This integration needs a Bluetooth connection to the device, which is not possible yet."],
      part: ["Diese Integration braucht Teile von Home Assistant, die fhempy nicht hat: {x}", "This integration needs parts of Home Assistant fhempy doesn't have: {x}"],
      libraries: ["Die Bibliotheken dieser Integration passen nicht zu den anderen:\n{x}", "The libraries of this integration don't fit to the others:\n{x}"],
      invalid: ["Diese Integration ist fehlerhaft: {x}", "This integration is faulty: {x}"]
    },
    remove_device: ["Du kannst dieses Gerät wieder löschen, es bleibt nichts zurück.", "You can delete this device again, nothing is left behind."],
    fromGithub: ["Integration von GitHub, nicht von fhempy geprüft", "Integration from GitHub, not checked by fhempy"],
    version: ["Version {x}", "Version {x}"],
    newVersion: ["Version {x} ist verfügbar", "Version {x} is available"],
    update: ["Aktualisieren", "Update"],
    setup: ["Einrichten", "Set up"],
    more: ["Weiteres Konto oder Gerät hinzufügen", "Add another account or device"],
    login: ["Neu anmelden", "Log in again"],
    options: ["Einstellungen", "Settings"],
    remove: ["Entfernen", "Remove"],
    removeAsk: ["Wirklich entfernen?", "Really remove?"],
    reload: ["Neu verbinden", "Reconnect"],
    next: ["Weiter", "Next"],
    cancel: ["Abbrechen", "Cancel"],
    close: ["Schließen", "Close"],
    done: ["Fertig eingerichtet. Die Geräte erscheinen gleich hier und in FHEM.", "All set. The devices appear here and in FHEM in a moment."],
    // Home Assistant has no text of the integration for these
    reasons: {
      reauth_successful: ["Die Anmeldung war erfolgreich.", "The login was successful."],
      reconfigure_successful: ["Die Einstellungen sind gespeichert.", "The settings are saved."]
    },
    searching: ["Suche nach Bluetooth-Geräten, das dauert bis zu 30 Sekunden …", "Looking for Bluetooth devices, this takes up to 30 seconds …"],
    // why fhempy receives nothing via Bluetooth
    bluetooth: {
      "no adapter": ["Kein Bluetooth-Adapter gefunden. Stecke einen an oder nutze einen ESPHome Bluetooth Proxy (Modul esphome_ble_proxy).", "No Bluetooth adapter found. Plug one in or use an ESPHome Bluetooth proxy (module esphome_ble_proxy)."],
      busy: ["Ein anderes Programm verwendet den Bluetooth-Adapter.", "Another program uses the Bluetooth adapter."],
      failed: ["Der Bluetooth-Empfang funktioniert gerade nicht, siehe Logdatei von fhempy.", "Receiving via Bluetooth doesn't work at the moment, see the log file of fhempy."]
    },
    wait: ["Bitte warten …", "Please wait …"],
    external: ["Diese Anmeldung läuft über Home Assistant und wird von fhempy noch nicht unterstützt.", "This login runs via Home Assistant, fhempy doesn't support it yet."],
    unsupported: ["Dieses Feld wird noch nicht unterstützt", "This field is not supported yet"],
    required: ["Bitte ausfüllen", "Please fill in"],
    devices: ["Geräte", "Devices"],
    found: ["Gefunden", "Found"],
    creating: ["wird angelegt", "being created"],
    notInFhem: ["nicht in FHEM", "not in FHEM"]
  };
  var api = fhempyPageApi(device);
  var root = $("#fhempyHa"), lang = api.lang, data = null, dialog = null, error = "", busy = false, timer = null, typed = null;
  // the user just chose this integration: the dialog opens by itself
  // ha_add: 1 or the id of a device autodiscovery found
  var autoStart = fhempyHaParam("ha_add"), searching = false;

  function pick(entry) { return entry ? entry[lang === "DE" ? 0 : 1] : ""; }
  function t(key) { return pick(TEXTS[key]); }
  var esc = fhempyHaEsc;
  // the texts of the integrations use a little Markdown
  function md(text) {
    return esc(text)
      // pictures are files of Home Assistant
      .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
      .replace(/(^|\s)(https?:\/\/[^\s<]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>')
      .replace(/\[([^[\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/`+([^`]+)`+/g, "<code>$1</code>").trim().replaceAll("\n", "<br>");
  }
  // --- setup dialog -----------------------------------------------------------
  // the integration only knows the codes of the countries, e.g. AT
  function countries(f) {
    f.countries = false;
    var names;
    try { names = new Intl.DisplayNames([lang.toLowerCase()], { type: "region" }); } catch (e) { return; }
    f.options.forEach(function (o) { if (/^[A-Z]{2}$/.test(o[1])) o[1] = names.of(o[1]); });
    f.options.sort(function (a, b) { return a[1].localeCompare(b[1], lang); });
    // most likely the country the browser is set to
    var here = /-([A-Z]{2})\b/.exec(navigator.language || "");
    if (f["default"] === undefined && here && f.options.some(function (o) { return o[0] === here[1]; })) f["default"] = here[1];
  }
  function input(f, path) {
    if (f.countries) countries(f);
    // nothing to choose
    if (f.type === "select" && f.required && !f.multiple && f.options.length === 1) f["default"] = f.options[0][0];
    var id = "hi-" + path, d = f["default"], value = d === undefined ? "" : d;
    var attrs = ' id="' + esc(id) + '" data-name="' + esc(path) + '"';
    if (f.type === "select") {
      var chosen = [].concat(d === undefined ? [] : d).map(String);
      var opts = (f.required && !f.multiple && d === undefined || !f.required && !f.multiple) ? '<option value=""></option>' : "";
      return "<select" + attrs + (f.multiple ? " multiple" : "") + ">" + opts + f.options.map(function (o, i) {
        return '<option value="' + i + '"' + (chosen.indexOf(String(o[0])) >= 0 ? " selected" : "") + ">" + esc(o[1]) + "</option>";
      }).join("") + "</select>";
    }
    if (f.type === "number") {
      return '<input type="number"' + attrs + ["min", "max", "step"].map(function (k) {
        return f[k] === undefined ? "" : " " + k + '="' + esc(f[k]) + '"';
      }).join("") + ' value="' + esc(value) + '">';
    }
    if (f.type === "unsupported") return "<small>" + t("unsupported") + "</small>";
    if (f.multiline) return "<textarea" + attrs + ">" + esc(value) + "</textarea>";
    return '<input type="' + (f.type === "password" ? "password" : "text") + '"' + attrs + ' autocomplete="off" value="' + esc(value) + '">';
  }
  function fieldHtml(f, prefix) {
    var path = prefix + f.name, err = (dialog.errors || {})[f.name];
    if (f.type === "constant") return "";
    if (f.type === "section") {
      return "<details" + (f.expanded ? " open" : "") + "><summary>" + esc(f.label) + "</summary>" +
        f.fields.map(function (sub) { return fieldHtml(sub, path + "/"); }).join("") + "</details>";
    }
    var help = (f.help ? "<small>" + md(f.help) + "</small>" : "") + (err ? '<small class="hi-err">' + md(err) + "</small>" : "");
    if (f.type === "boolean") {
      return '<div class="hi-f"><label><input type="checkbox" data-name="' + esc(path) + '"' + (f["default"] ? " checked" : "") + ">" + esc(f.label) + "</label>" + help + "</div>";
    }
    return '<div class="hi-f"><label for="hi-' + esc(path) + '">' + esc(f.label) + "</label>" + input(f, path) + help + "</div>";
  }
  // values as the integration expects them, null if something is missing
  function values(fields, prefix) {
    var res = {}, missing = false;
    fields.forEach(function (f) {
      var el = root.find("[data-name]").filter(function () { return $(this).attr("data-name") === prefix + f.name; });
      var v = el.val();
      if (f.type === "section") {
        var sub = values(f.fields, prefix + f.name + "/");
        if (sub === null) missing = true; else res[f.name] = sub;
      } else if (f.type === "constant") {
        res[f.name] = f.value;
      } else if (f.type === "boolean") {
        res[f.name] = el.prop("checked");
      } else if (f.type === "select" && f.multiple) {
        res[f.name] = (v || []).map(function (i) { return f.options[i][0]; });
      } else if (v === "" || v === null || v === undefined) {
        if (f.required) { missing = true; el.css("border-color", "#B3261E").siblings(".hi-miss").remove().end().after('<small class="hi-err hi-miss">' + t("required") + "</small>"); }
      } else if (f.type === "select") {
        res[f.name] = f.options[v][0];
      } else {
        res[f.name] = f.type === "number" ? Number(v) : v;
      }
    });
    return missing ? null : res;
  }
  function dialogHtml() {
    var buttons = '<button type="button" class="hi-b" data-do="cancel">' + t("cancel") + "</button>";
    var close = '<button type="button" class="hi-b p" data-do="close">' + t("close") + "</button>";
    var body = (dialog.title ? "<h3>" + esc(dialog.title) + "</h3>" : "") + (dialog.description ? "<p>" + md(dialog.description) + "</p>" : "");
    if (dialog.type === "form") {
      if ((dialog.errors || {}).base) body += '<div class="hi-msg">' + md(dialog.errors.base) + "</div>";
      body += dialog.fields.map(function (f) { return fieldHtml(f, ""); }).join("");
      body += '<button type="submit" class="hi-b p">' + (dialog.fields.length ? t("next") : "OK") + "</button>" + buttons;
    } else if (dialog.type === "menu") {
      body += dialog.menu.map(function (m, i) { return '<p><button type="button" class="hi-b" data-do="menu" data-i="' + i + '">' + esc(m[1]) + "</button></p>"; }).join("") + buttons;
    } else if (dialog.type === "progress") {
      body += "<p>" + t("wait") + "</p>" + buttons;
    } else if (dialog.type === "external") {
      body += "<p>" + t("external") + "</p>" + buttons;
    } else if (dialog.type === "create_entry") {
      body = "<h3>" + esc(dialog.title) + "</h3><p>" + t("done") + "</p>" + close;
    } else {
      if (TEXTS.reasons[dialog.reason]) body = "<p>" + pick(TEXTS.reasons[dialog.reason]) + "</p>";
      body += close;
    }
    return '<form class="hi-card">' + body + "</form>";
  }

  // --- page -------------------------------------------------------------------
  function entryHtml(e) {
    var ok = e.state === "loaded";
    return '<div class="hi-row"><div class="g"><b>' + esc(e.title) + "</b><small>" +
      esc(ok ? pick(TEXTS.states.connected) : e.reason || pick(TEXTS.states[/progress|not_loaded/.test(e.state) ? "connecting" : "disconnected"])) + "</small></div>" +
      (ok ? "" : '<button type="button" class="hi-b" data-do="reload" data-id="' + esc(e.id) + '">' + t("reload") + "</button>") +
      (e.options && ok ? '<button type="button" class="hi-b" data-do="options" data-id="' + esc(e.id) + '">' + t("options") + "</button>" : "") +
      '<button type="button" class="hi-b" data-do="remove" data-id="' + esc(e.id) + '">' + t("remove") + "</button></div>";
  }
  function deviceHtml(d) {
    var name = d.device ? '<a href="' + FW_root + "?detail=" + encodeURIComponent(d.device) + '">' + esc(d.name) + "</a>" : esc(d.name);
    return '<div class="hi-row"><div class="g"><b>' + name + "</b><small>" + esc(d.model || "") + "</small></div>" + (d.device ? "" : "<small>" + t("notInFhem") + "</small>") + "</div>";
  }
  function foundHtml(f) {
    return '<div class="hi-row"><div class="g"><b>' + esc(f.title) + '</b></div><button type="button" class="hi-b p" data-do="found" data-id="' + esc(f.id) + '">' + t("setup") + "</button></div>";
  }
  function isRunning() { return !/^(starting|downloading|installing|installation failed|not possible|stopped)$/.test(data.state); }
  function problem() {
    var why = data.reason && pick(TEXTS.why[data.reason[0]]);
    if (!why) return data.problem;
    return fhempyHaFill(why, data.reason[1]) + (data.state === "not possible" ? "\n" + t("remove_device") : "");
  }
  function githubHtml(g) {
    var hint = g.newest ? fhempyHaFill(t("newVersion"), g.newest) : t("fromGithub");
    return '<div class="hi-card" style="margin:12px 0 0"><div class="hi-row"><div class="g"><b><a href="https://github.com/' + esc(g.repo) + '" target="_blank" rel="noopener">' + esc(g.repo) + "</a></b><small>" +
      (g.version ? esc(fhempyHaFill(t("version"), g.version)) + " · " : "") + esc(hint) + "</small></div>" +
      (g.newest && isRunning() ? '<button type="button" class="hi-b p" data-do="update">' + t("update") + "</button>" : "") + "</div></div>";
  }
  // the dialog which opens by itself, null: not yet or not any more
  function firstRequest() {
    if (autoStart === null || !isRunning()) return null;
    if (data.found.some(function (f) { return f.id === autoStart; })) return { action: "start", found: autoStart };
    return data.state === "setup required" ? { action: "start" } : null;
  }
  function render() {
    var state = data.state, cls = "";
    if (state === "connected") cls = " ok";
    else if (/failed|disconnected|stopped|login|not possible/.test(state)) cls = " bad";
    var html = '<div class="hi-head"><h2>' + esc(data.title) + '</h2><span class="hi-state' + cls + '">' + esc(pick(TEXTS.states[state]) || state) + "</span></div>";
    if (error || data.problem) html += '<div class="hi-msg">' + esc(error || problem()) + "</div>";
    if (data.bluetooth_problem) html += '<div class="hi-msg">' + esc(pick(TEXTS.bluetooth[data.bluetooth_problem])) + "</div>";
    if (searching) {
      html += '<div class="hi-card">' + t("searching") + "</div>";
    } else if (dialog) {
      html += dialogHtml();
    } else if (isRunning()) {
      if (data.reauth.length) html += '<div class="hi-card"><button type="button" class="hi-b p" data-do="login">' + t("login") + "</button></div>";
      if (data.found.length) html += '<div class="hi-card"><h3>' + t("found") + "</h3>" + data.found.map(foundHtml).join("") + "</div>";
      if (data.entries.length) html += '<div class="hi-card">' + data.entries.map(entryHtml).join("") + "</div>";
      if (data.devices.length) html += '<div class="hi-card"><h3>' + t("devices") + "</h3>" + data.devices.map(deviceHtml).join("") + "</div>";
      html += '<button type="button" class="hi-b' + (data.entries.length || data.found.length ? "" : " p") + '" data-do="start">' + t(data.entries.length ? "more" : "setup") + "</button>";
    }
    if (data.github && !dialog) html += githubHtml(data.github);
    root.html(html).toggleClass("busy", busy);
  }
  function send(request) {
    busy = true;
    error = "";
    searching = data.bluetooth && request.action === "start" && !request.entry;
    if (searching) render();
    root.addClass("busy");
    api.apply(request, function (answer) {
      busy = searching = false;
      if (answer.error) error = answer.error;
      else if (!["remove", "reload", "update"].includes(request.action)) {
        var step = dialog && dialog.step;
        dialog = answer.dialog || null;
        // the same step again because of an error: keep what was typed
        if (typed && dialog && dialog.type === "form" && dialog.step === step) {
          dialog.fields.forEach(function (f) { if (typed[f.name] !== undefined) f["default"] = typed[f.name]; });
        }
      }
      typed = null;
      load();
    });
  }
  function load() {
    clearTimeout(timer);
    api.call("get " + device + " status", function (answer) {
      if (!root.closest("body").length) return;
      if (answer.error) {
        root.html('<div class="hi-msg">' + esc(answer.error) + "</div>");
      } else {
        data = answer;
        lang = api.lang = data.lang;
        // the integration goes on by itself, e.g. after a login elsewhere
        if (dialog && dialog.type === "progress" && data.dialog && data.dialog.flow_id === dialog.flow_id) dialog = data.dialog;
        var first = firstRequest();
        if (first) {
          autoStart = null;
          fhempyHaDone();
          send(first);
          return;
        }
        // what the user types stays: the form is only painted for a new step
        var shown = root.find("form").attr("data-flow");
        if (!busy && !(dialog && dialog.type === "form" && shown === flowKey())) paint();
      }
      timer = setTimeout(load, 3000);
    });
  }
  function flowKey() { return dialog.flow_id + dialog.step; }
  function paint() {
    render();
    if (dialog) root.find("form").attr("data-flow", flowKey());
  }

  root.on("submit", "form", function (ev) {
    ev.preventDefault();
    var v = values(dialog.fields || [], "");
    if (v === null) return;
    typed = v;
    root.find("form").removeAttr("data-flow");
    send({ action: "step", flow: dialog.flow_id, data: v });
  });
  root.on("click", "[data-do]", function () {
    var el = $(this), what = el.attr("data-do"), id = el.attr("data-id");
    if (what === "start") send({ action: "start" });
    else if (what === "found") send({ action: "start", found: id });
    else if (what === "options") send({ action: "start", entry: id });
    else if (what === "login") send({ action: "step", flow: data.reauth[0], data: null });
    else if (what === "menu") send({ action: "step", flow: dialog.flow_id, data: { next_step_id: dialog.menu[el.attr("data-i")][0] } });
    else if (what === "cancel") { send({ action: "cancel", flow: dialog.flow_id }); dialog = null; }
    else if (what === "close") location.reload(); // the head of a new device still shows its first state
    else if (what === "update") send({ action: "update" });
    else if (what === "reload") send({ action: "reload", entry: id });
    else if (what === "remove") {
      if (el.data("sure")) send({ action: "remove", entry: id });
      else el.data("sure", true).text(t("removeAsk"));
    }
  });
  fhempyHaCss();
  load();
}
