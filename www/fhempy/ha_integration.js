/* Page of ha_integration: state, setup dialog and devices of an integration
   of Home Assistant. The dialog comes from the integration (ha_forms.py). */
/* global $, fhempyPageApi, FW_root */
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

  function pick(entry) { return entry ? entry[lang === "DE" ? 0 : 1] : ""; }
  function t(key) { return pick(TEXTS[key]); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replace(/"/g, "&quot;"); }
  // the texts of the integrations use a little Markdown
  function md(text) {
    return esc(text)
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\n/g, "<br>");
  }
  function css() {
    if ($("#fhempyHaCss").length) return;
    $("head").append('<style id="fhempyHaCss">' +
      "#fhempyHa{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:#1C2128;background:#F4F5F7;border-radius:16px;padding:18px;margin:0 0 16px;max-width:720px;text-align:left;font-size:15px;line-height:1.45}" +
      "#fhempyHa *{box-sizing:border-box}#fhempyHa.busy{opacity:.6;pointer-events:none}" +
      ".hi-head{display:flex;align-items:center;gap:10px;margin:0 0 14px}.hi-head h2{margin:0;font-size:22px;flex:1}" +
      ".hi-state{font-size:13px;border-radius:12px;padding:3px 10px;background:#E8EBEF;color:#3A424D}.hi-state.ok{background:#E3F3E8;color:#1E6B36}.hi-state.bad{background:#FDE8E6;color:#8C1D13}" +
      ".hi-card{background:#fff;border:1px solid #E3E6EB;border-radius:14px;padding:16px;margin:0 0 12px}.hi-card h3{margin:0 0 6px;font-size:17px}.hi-card p{margin:0 0 14px;color:#4A525E}" +
      ".hi-f{margin:0 0 14px}.hi-f label{display:block;font-weight:600;margin:0 0 4px}.hi-f small{display:block;color:#69717D;margin:4px 0 0}.hi-f .hi-err{color:#B3261E}" +
      "#fhempyHa .hi-f input:not([type=checkbox]),#fhempyHa .hi-f select,#fhempyHa .hi-f textarea{width:100%;min-height:42px;border-radius:10px;border:1px solid #C9CED6;padding:8px 12px;font:inherit;background:#fff;color:#1C2128}" +
      ".hi-f input[type=checkbox]{width:20px;height:20px;margin:0 8px 0 0;vertical-align:middle}" +
      "#fhempyHa .hi-b{border:1px solid #C9CED6;background:#fff;color:#1C2128;border-radius:10px;min-height:42px;padding:8px 16px;font:inherit;font-weight:600;cursor:pointer;margin:0 8px 0 0}" +
      "#fhempyHa .hi-b.p{background:#2F6DB0;border-color:#2F6DB0;color:#fff}" +
      ".hi-row{display:flex;align-items:center;gap:8px;padding:10px 0;border-top:1px solid #EEF0F3;flex-wrap:wrap}.hi-row:first-of-type{border-top:0}.hi-row .g{flex:1;min-width:150px}.hi-row small{display:block;color:#69717D}" +
      ".hi-msg{background:#FDE8E6;color:#8C1D13;border-radius:10px;padding:10px 12px;margin:0 0 12px;white-space:pre-wrap;overflow-wrap:anywhere}.hi-note{color:#69717D;font-size:13px;margin:4px 0 0}" +
      "</style>");
  }

  // --- setup dialog -----------------------------------------------------------
  function input(f, path) {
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
        if (f.required) { missing = true; el.css("border-color", "#B3261E"); }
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
      body += '<button type="submit" class="hi-b p">' + t("next") + "</button>" + buttons;
    } else if (dialog.type === "menu") {
      body += dialog.menu.map(function (m, i) { return '<p><button type="button" class="hi-b" data-do="menu" data-i="' + i + '">' + esc(m[1]) + "</button></p>"; }).join("") + buttons;
    } else if (dialog.type === "progress") {
      body += "<p>" + t("wait") + "</p>" + buttons;
    } else if (dialog.type === "external") {
      body += "<p>" + t("external") + "</p>" + buttons;
    } else if (dialog.type === "create_entry") {
      body = "<h3>" + esc(dialog.title) + "</h3><p>" + t("done") + "</p>" + close;
    } else {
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
    else if (what === "close") { dialog = null; load(); paint(); }
    else if (what === "reload") send({ action: "reload", entry: id });
    else if (what === "remove") {
      if (el.data("sure")) send({ action: "remove", entry: id });
      else el.data("sure", true).text(t("removeAsk"));
    }
  });
  css();
  load();
}
