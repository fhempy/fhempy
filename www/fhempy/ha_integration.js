/* Pages of ha_integration: state, setup dialog and devices of an integration
   of Home Assistant. The dialog comes from the integration (ha_forms.py). */
/* global $, fhempyPageApi, FW_root, FW_cmd */
function fhempyHaEsc(v) {
  "use strict";
  return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replace(/"/g, "&quot;");
}
function fhempyHaCss(id) {
  "use strict";
  if ($("#" + id + "Css").length) return;
  $("head").append(('<style id="fhempyHaCss">' +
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
    ".hi-msg{background:#FDE8E6;color:#8C1D13;border-radius:10px;padding:10px 12px;margin:0 0 12px;white-space:pre-wrap;overflow-wrap:anywhere}.hi-row:last-child{padding-bottom:0}.hi-list{max-height:60vh;overflow-y:auto;padding-right:6px}.hi-group{font-weight:600;font-size:13px;color:var(--md-on-surface-variant,#69717D);margin:18px 0 2px}.hi-group:first-child{margin-top:0}.hi-note{color:var(--md-on-surface-variant,#69717D);font-size:13px;margin:4px 0 0}" +
    // in the Fresh UI the page already stands in a card
    "html.fhth #fhempyHa{background:none;padding:0;margin:0;max-width:none}html.fhth .hi-card{background:var(--md-low)}html.fhth-dark .hi-state.ok{background:#1E3B28;color:#9BD8AE}" +
    "html.fhth-dark .hi-msg,html.fhth-dark .hi-state.bad{background:#5C1D18;color:#F9DEDC}" +
    "</style>").replace(/#?fhempyHa(?=[ .{C*])/g, function (m) { return m.replace("fhempyHa", id); }));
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
      stopped: ["Gestoppt", "Stopped"]
    },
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
    wait: ["Bitte warten …", "Please wait …"],
    external: ["Diese Anmeldung läuft über Home Assistant und wird von fhempy noch nicht unterstützt.", "This login runs via Home Assistant, fhempy doesn't support it yet."],
    unsupported: ["Dieses Feld wird noch nicht unterstützt", "This field is not supported yet"],
    required: ["Bitte ausfüllen", "Please fill in"],
    devices: ["Geräte", "Devices"],
    creating: ["wird angelegt", "being created"],
    notInFhem: ["nicht in FHEM", "not in FHEM"],
    note: ["Kein offizielles Angebot von Home Assistant.", "Not an official product of Home Assistant."]
  };
  var api = fhempyPageApi(device);
  var root = $("#fhempyHa"), lang = api.lang, data = null, dialog = null, error = "", busy = false, timer = null, typed = null;
  // the user just chose this integration: the dialog opens by itself
  var autoStart = fhempyHaParam("ha_add") !== null;

  function pick(entry) { return entry ? entry[lang === "DE" ? 0 : 1] : ""; }
  function t(key) { return pick(TEXTS[key]); }
  var esc = fhempyHaEsc;
  // the texts of the integrations use a little Markdown
  function md(text) {
    return esc(text)
      // pictures are files of Home Assistant
      .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
      .replace(/(^|\s)(https?:\/\/[^\s<]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>')
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/(`+)([^`]+)\1/g, "<code>$2</code>").trim().replace(/\n/g, "<br>");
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
  function render() {
    var state = data.state, cls = state === "connected" ? " ok" : /failed|disconnected|stopped|login/.test(state) ? " bad" : "";
    var html = '<div class="hi-head"><h2>' + esc(data.title) + '</h2><span class="hi-state' + cls + '">' + esc(pick(TEXTS.states[state]) || state) + "</span></div>";
    if (error || data.problem) html += '<div class="hi-msg">' + esc(error || data.problem) + "</div>";
    var running = !/^(starting|downloading|installing|installation failed|stopped)$/.test(state);
    if (dialog) {
      html += dialogHtml();
    } else if (running) {
      if (data.reauth.length) html += '<div class="hi-card"><button type="button" class="hi-b p" data-do="login">' + t("login") + "</button></div>";
      if (data.entries.length) html += '<div class="hi-card">' + data.entries.map(entryHtml).join("") + "</div>";
      if (data.devices.length) html += '<div class="hi-card"><h3>' + t("devices") + "</h3>" + data.devices.map(deviceHtml).join("") + "</div>";
      html += '<button type="button" class="hi-b' + (data.entries.length ? "" : " p") + '" data-do="start">' + t(data.entries.length ? "more" : "setup") + "</button>";
    }
    root.html(html + '<p class="hi-note">' + t("note") + "</p>").toggleClass("busy", busy);
  }
  function send(request) {
    busy = true;
    error = "";
    root.addClass("busy");
    api.apply(request, function (answer) {
      busy = false;
      if (answer.error) error = answer.error;
      else if (request.action !== "remove" && request.action !== "reload") {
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
        if (autoStart && data.state === "setup required") {
          autoStart = false;
          fhempyHaDone();
          send({ action: "start" });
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
    else if (what === "options") send({ action: "start", entry: id });
    else if (what === "login") send({ action: "step", flow: data.reauth[0], data: null });
    else if (what === "menu") send({ action: "step", flow: dialog.flow_id, data: { next_step_id: dialog.menu[el.attr("data-i")][0] } });
    else if (what === "cancel") { send({ action: "cancel", flow: dialog.flow_id }); dialog = null; }
    else if (what === "close") location.reload(); // the head of a new device still shows its first state
    else if (what === "reload") send({ action: "reload", entry: id });
    else if (what === "remove") {
      if (el.data("sure")) send({ action: "remove", entry: id });
      else el.data("sure", true).text(t("removeAsk"));
    }
  });
  fhempyHaCss("fhempyHa");
  load();
}

/* Page of the device without an integration: all integrations and the "Add
   integration to my Home Assistant" buttons (overview.py). */
function fhempyHaOverview(device) {
  "use strict";
  var TEXTS = {
    title: ["Home-Assistant-Integrationen", "Home Assistant integrations"],
    intro: ["{0} Integrationen können direkt in FHEM laufen, ohne Home Assistant.", "{0} integrations can run directly in FHEM, without Home Assistant."],
    search: ["Hersteller oder Gerät suchen", "Search a brand or device"],
    mine: ["In FHEM", "In FHEM"],
    tested: ["Mit fhempy getestet", "Tested with fhempy"],
    others: ["Weitere, noch nicht mit fhempy getestet", "More, not tested with fhempy yet"],
    blocked: ["Nur in Home Assistant möglich", "Only possible in Home Assistant"],
    nothing: ["Nichts gefunden.", "Nothing found."],
    untested: ["Diese Integration ist mit fhempy noch nicht getestet. Du kannst sie jederzeit wieder löschen.", "This integration was not tested with fhempy yet. You can delete it at any time."],
    whyLogin: ["Die Anmeldung läuft über einen Dienst, den nur Home Assistant hat.", "The login needs a service only Home Assistant has."],
    whyWeb: ["Der Hersteller schickt die Daten an eine öffentliche Adresse von Home Assistant.", "The manufacturer sends the data to a public address of Home Assistant."],
    whyBluetooth: ["Braucht das Bluetooth von Home Assistant.", "Needs the Bluetooth of Home Assistant."],
    whyPart: ["Braucht einen Teil von Home Assistant, den fhempy nicht hat.", "Needs a part of Home Assistant fhempy doesn't have."],
    whyNothing: ["Liefert nichts, was FHEM anzeigen oder schalten kann.", "Offers nothing FHEM can show or switch."],
    whyHelper: ["Rechnet nur mit Werten in Home Assistant.", "Only calculates with values in Home Assistant."],
    add: ["Hinzufügen", "Add"],
    open: ["Öffnen", "Open"],
    cancel: ["Abbrechen", "Cancel"],
    ask: ["{0} zu FHEM hinzufügen?", "Add {0} to FHEM?"],
    askText: ["fhempy lädt die Integration herunter, danach beginnt die Einrichtung.", "fhempy downloads the integration, then the setup starts."],
    have: ["{0} ist schon in FHEM.", "{0} is already in FHEM."],
    unknown: ["{0} gibt es hier nicht.", "{0} is not available here."],
    other: ["Dieser Button gehört zu einer Funktion, die es nur in Home Assistant gibt.", "This button belongs to a function only Home Assistant has."],
    my: ["Buttons „Add integration to my Home Assistant“", "“Add integration to my Home Assistant” buttons"],
    myText: ["Viele Webseiten haben diesen Button. Er kann direkt hierher führen.", "Many web pages have this button. It can lead right here."],
    enable: ["Einschalten", "Switch on"],
    disable: ["Ausschalten", "Switch off"],
    step: ["Einmal je Browser: Trage auf {0} diese Adresse als „Home Assistant URL“ ein.", "Once per browser: enter this address on {0} as “Home Assistant URL”."],
    copy: ["Kopieren", "Copy"],
    copied: ["Kopiert", "Copied"],
    used: ["Das Attribut redirectTo von FHEMWEB ist schon anders belegt, deshalb geht das hier nicht.", "The attribute redirectTo of FHEMWEB is already in use, so this is not possible here."],
    note: ["Kein offizielles Angebot von Home Assistant.", "Not an official product of Home Assistant."]
  };
  var CHANGE_URL = "https://my.home-assistant.io/redirect/_change/?redirect=config_flow_start%2F%3Fdomain%3Dwled";
  var api = fhempyPageApi(device), esc = fhempyHaEsc;
  var root = $("#fhempyHaOverview"), lang = api.lang, data = null, catalog = null, query = "", error = "";
  var link = fhempyHaParam("ha_my"), wanted = fhempyHaParam("domain") || fhempyHaParam("brand") || "";
  if (link && !/^(config_flow_start|integration|brand)$/.test(link)) wanted = "";

  function t(key, value) { return TEXTS[key][lang === "DE" ? 0 : 1].replace("{0}", function () { return value; }); }
  function button(what, text, primary, domain) {
    return '<button type="button" class="hi-b' + (primary ? " p" : "") + '" data-do="' + what + '" data-domain="' + esc(domain) + '">' + esc(text) + "</button>";
  }
  function find(domain) {
    var info = Object.prototype.hasOwnProperty.call(catalog, domain) && catalog[domain];
    return info ? { domain: domain, title: info.title, tested: info.tested, blocked: info.blocked, device: data.devices[domain] } : null;
  }
  function why(i) { return t("why" + i.blocked.charAt(0).toUpperCase() + i.blocked.slice(1)); }
  function linkHtml() {
    if (!link) return "";
    var known = wanted && find(wanted), body;
    if (!wanted) body = "<p>" + t("other") + "</p>" + button("cancel", "OK");
    else if (!known) body = "<p>" + t("unknown", "<b>" + esc(wanted) + "</b>") + "</p>" + button("cancel", "OK");
    else if (known.blocked) body = "<h3>" + esc(known.title) + "</h3><p>" + why(known) + "</p>" + button("cancel", "OK");
    else if (known.device) body = "<h3>" + t("have", esc(known.title)) + "</h3>" + button("open", t("open"), true, wanted) + button("cancel", t("cancel"));
    else body = "<h3>" + t("ask", esc(known.title)) + "</h3><p>" + t("askText") + (known.tested ? "" : " " + t("untested")) + "</p>" + button("add", t("add"), true, wanted) + button("cancel", t("cancel"));
    return '<div class="hi-card hi-ask">' + body + "</div>";
  }
  function has(state) { return Object.keys(data.web).some(function (n) { return data.web[n] === state; }); }
  function myHtml() {
    var body = "<h3>" + t("my") + "</h3>";
    if (has("on")) {
      body += "<p>" + t("step", '<a href="' + CHANGE_URL + '" target="_blank" rel="noopener">my.home-assistant.io</a>') + "</p>" +
        '<div class="hi-row"><div class="g"><code class="hi-url">' + esc(location.origin) + "</code></div>" + button("copy", t("copy")) + button("off", t("disable")) + "</div>";
    } else if (has("off")) {
      body += "<p>" + t("myText") + "</p>" + button("on", t("enable"));
    } else {
      body += "<p>" + t("used") + "</p>";
    }
    return '<div class="hi-card">' + body + "</div>";
  }
  // words may stand in any order, "tv samsung" finds Samsung Smart TV
  function matches(i) {
    var text = (i.title + " " + i.domain).toLowerCase();
    return query.toLowerCase().split(/\s+/).every(function (word) { return text.indexOf(word) >= 0; });
  }
  function rowHtml(i) {
    return '<div class="hi-row"><div class="g"><b>' + esc(i.title) + "</b>" + (i.blocked ? "<small>" + why(i) + "</small>" : "") + "</div>" +
      (i.blocked ? "" : i.device ? button("open", t("open"), false, i.domain) : button("add", t("add"), true, i.domain)) + "</div>";
  }
  function listHtml() {
    var groups = { mine: [], tested: [], others: [], blocked: [] };
    Object.keys(catalog).map(find).filter(matches).sort(function (a, b) {
      return a.title.localeCompare(b.title, lang);
    }).forEach(function (i) {
      groups[i.device ? "mine" : i.blocked ? "blocked" : i.tested ? "tested" : "others"].push(i);
    });
    // the reason only helps who looks for it
    if (!query) groups.blocked = [];
    return Object.keys(groups).map(function (key) {
      if (!groups[key].length) return "";
      return '<div class="hi-group">' + t(key) + " (" + groups[key].length + ")</div>" + groups[key].map(rowHtml).join("");
    }).join("") || "<p>" + t("nothing") + "</p>";
  }
  function render() {
    var count = Object.keys(catalog).filter(function (d) { return !catalog[d].blocked; }).length;
    var top = root.find(".hi-list").scrollTop();
    root.html('<div class="hi-head"><h2>' + t("title") + "</h2></div>" +
      (error ? '<div class="hi-msg">' + esc(error) + "</div>" : "") + linkHtml() +
      '<div class="hi-card"><p>' + t("intro", count) + '</p><div class="hi-f"><input type="search" class="hi-search" placeholder="' + esc(t("search")) + '" aria-label="' + esc(t("search")) + '" value="' + esc(query) + '"></div>' +
      '<div class="hi-list">' + listHtml() + "</div></div>" + myHtml() + '<p class="hi-note">' + t("note") + "</p>").removeClass("busy");
    root.find(".hi-list").scrollTop(top || 0);
  }
  root.on("input", ".hi-search", function () {
    query = $(this).val().trim();
    root.find(".hi-list").html(listHtml()).scrollTop(0);
  });
  // FHEMWEB's page is a form
  root.on("keydown", ".hi-search", function (ev) { if (ev.which === 13) ev.preventDefault(); });
  function load(then) {
    api.call("get " + device + " status", function (answer) {
      if (answer.error) { root.removeClass("busy").html('<div class="hi-msg">' + esc(answer.error) + "</div>"); return; }
      data = answer;
      lang = api.lang = data.lang;
      if (catalog) { then(); return; }
      api.call("get " + device + " catalog", function (all) {
        if (all.error) { root.removeClass("busy").html('<div class="hi-msg">' + esc(all.error) + "</div>"); return; }
        catalog = all;
        then();
      });
    });
  }
  function show(domain, added) {
    location.href = FW_root + "?detail=" + encodeURIComponent(find(domain).device) + (added ? "&ha_add=1" : "");
  }
  // the answer of set is empty while fhempy still works on it
  function set(command, done) {
    error = "";
    root.addClass("busy");
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + device + " " + command) + "&XHR=1", function (answer) {
      error = String(answer || "").trim();
      var tries = 0;
      (function wait() {
        load(function () {
          if (error || done() || ++tries > 20) render();
          else setTimeout(wait, 500);
        });
      })();
    });
  }
  function copy() {
    // the clipboard API only exists with https
    var field = $("<textarea>").val(location.origin).appendTo(root).trigger("select");
    document.execCommand("copy");
    field.remove();
    root.find("[data-do=copy]").text(t("copied"));
  }
  root.on("click", "[data-do]", function () {
    var what = $(this).attr("data-do"), domain = $(this).attr("data-domain");
    if (what === "add") {
      set("add " + domain, function () {
        if (!find(domain).device) return false;
        show(domain, true);
        return true;
      });
    } else if (what === "open") show(domain, false);
    else if (what === "cancel") { link = null; fhempyHaDone(); render(); }
    else if (what === "copy") copy();
    else set("my_button " + what, function () { return has(what); });
  });
  fhempyHaCss("fhempyHaOverview");
  load(render);
}
