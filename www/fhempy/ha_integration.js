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
    ".hi-head{display:flex;align-items:center;gap:10px;margin:0 0 14px}.hi-head:last-child,.hi-head:last-child .hi-b{margin:0!important}.hi-head h2{color:inherit;margin:0;font-size:22px;flex:1}" +
    ".hi-state{font-size:13px;border-radius:12px;padding:3px 10px;background:var(--md-high,#E8EBEF);color:var(--md-on-surface-variant,#3A424D)}.hi-state.ok{background:#E3F3E8;color:#1E6B36}.hi-state.bad{background:#FDE8E6;color:#8C1D13}" +
    ".hi-card{background:var(--md-surface,#fff);border:1px solid var(--md-outline-variant,#E3E6EB);border-radius:14px;padding:16px;margin:0 0 12px}.hi-card h3{color:inherit;margin:0 0 6px;font-size:17px}.hi-card p{margin:0 0 14px;color:var(--md-on-surface-variant,#4A525E)}" +
    ".hi-f{margin:0 0 14px}.hi-f label{display:block;font-weight:600;margin:0 0 4px}.hi-f small{display:block;color:var(--md-on-surface-variant,#69717D);margin:4px 0 0}.hi-f .hi-err{color:var(--md-error,#B3261E)}" +
    "#fhempyHa .hi-f input:not([type=checkbox]),#fhempyHa .hi-f select,#fhempyHa .hi-f textarea{width:100%;max-width:none;margin:0;min-height:42px;border-radius:10px;border:1px solid var(--md-outline,#C9CED6);padding:8px 12px;font:inherit;background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128)}" +
    "#fhempyHa .hi-f .hi-bad{border-color:var(--md-error,#B3261E)}.hi-loc{display:flex;gap:10px;flex-wrap:wrap}.hi-f .hi-loc label{flex:1;min-width:130px;font-weight:400}.hi-qr{display:block;width:220px;height:220px;max-width:100%;image-rendering:pixelated}#fhempyHa details{margin:0 0 14px}#fhempyHa summary{cursor:pointer;font-weight:600;margin:0 0 10px}" +
    ".hi-f input[type=checkbox]{width:20px;height:20px;margin:0 8px 0 0;vertical-align:middle}" +
    "#fhempyHa .hi-b{border:1px solid var(--md-outline,#C9CED6);background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128);border-radius:10px;min-height:42px;padding:8px 16px;font:inherit;font-weight:600;cursor:pointer;margin:0 8px 0 0}" +
    "#fhempyHa .hi-b.p{background:var(--md-primary,#2F6DB0);border-color:var(--md-primary,#2F6DB0);color:var(--md-on-primary,#fff)}" +
    ".hi-row{display:flex;align-items:center;gap:8px;padding:10px 0;border-top:1px solid var(--md-outline-variant,#EEF0F3);flex-wrap:wrap}.hi-row:first-of-type{border-top:0}.hi-row .g{flex:1;min-width:150px}.hi-row small{display:block;color:var(--md-on-surface-variant,#69717D)}" +
    ".hi-msg{background:#FDE8E6;color:#8C1D13;border-radius:10px;padding:10px 12px;margin:0 0 12px;white-space:pre-wrap;overflow-wrap:anywhere}.hi-row:last-child{padding-bottom:0}" +
    ".hi-row.hi-part{margin-left:14px;border-top:0;padding-top:2px}.hi-acts{display:flex;flex-wrap:wrap;gap:8px}#fhempyHa .hi-acts .hi-b{margin:0}" +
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
function fhempyHaLines(text) {
  "use strict";
  return String(text || "").split("\n").map(function (l) { return l.trim(); }).filter(Boolean);
}
function fhempyHaLabelOf(f, value) {
  "use strict";
  var o = f.options.find(function (x) { return String(x[0]) === String(value); });
  return o ? o[1] : value;
}
// {hours: 1, minutes: 30} <-> 01:30:00
function fhempyHaDurationText(d) {
  "use strict";
  if (!d || typeof d !== "object") return d || "";
  var total = ((Number(d.days) || 0) * 24 + (Number(d.hours) || 0)) * 3600 + (Number(d.minutes) || 0) * 60 + (Number(d.seconds) || 0);
  var left = Math.abs(total), days = d.days ? Math.floor(left / 86400) : 0;
  left -= days * 86400;
  return (total < 0 ? "-" : "") + (days ? days + " " : "") + [left / 3600, left / 60 % 60, left % 60].map(function (n) { return String(Math.floor(n)).padStart(2, "0"); }).join(":");
}
function fhempyHaDurationOf(text) {
  "use strict";
  var m = /^\s*(-?)(?:(\d+)\s+)?(\d+):(\d{1,2})(?::(\d{1,2}))?\s*$/.exec(text), res = {};
  if (!m) return null;
  ["days", "hours", "minutes", "seconds"].forEach(function (k, i) {
    if (k !== "days" || m[2]) res[k] = (m[1] ? -1 : 1) * Number(m[i + 2] || 0) || 0;
  });
  return res;
}
// names of the fields the integration insists on and nobody can fill in here
function fhempyHaBlockedBy(fields) {
  "use strict";
  return fields.reduce(function (res, f) {
    if (f.type === "section") return res.concat(fhempyHaBlockedBy(f.fields));
    return f.type === "unsupported" && f.required && f["default"] === undefined ? res.concat(f.label) : res;
  }, []);
}
// the form is painted again: what was typed stays
function fhempyHaKeepTyped(fields, before) {
  "use strict";
  fields.forEach(function (f) {
    if (f.type === "section") fhempyHaKeepTyped(f.fields, before[f.name] || {});
    else if (before[f.name] !== undefined) f["default"] = before[f.name];
  });
}
// the integration on the page of one of its devices
function fhempyHaDevice(device) {
  "use strict";
  $("#fhempyHaDevice").html('<div id="fhempyHa"></div>');
  fhempyHa(device, true);
}
function fhempyHa(device, embedded) {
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
      stopped: ["Gestoppt", "Stopped"],
      removed: ["Nicht eingerichtet", "Not set up"]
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
    integration: ["Integration", "Integration"],
    manage: ["Verwalten", "Manage"],
    create: ["Anlegen", "Create"],
    removed: ["Die Integration wurde gelöscht. Nach dem Einrichten funktionieren ihre Geräte wieder.", "The integration was deleted. Its devices work again after the setup."],
    more: ["Weiteres Konto oder Gerät hinzufügen", "Add another account or device"],
    login: ["Neu anmelden", "Log in again"],
    options: ["Einstellungen", "Settings"],
    reconfigure: ["Angaben ändern", "Change details"],
    remove: ["Entfernen", "Remove"],
    removeAsk: ["Wirklich entfernen?", "Really remove?"],
    reload: ["Erneut versuchen", "Try again"],
    next: ["Weiter", "Next"],
    cancel: ["Abbrechen", "Cancel"],
    close: ["Schließen", "Close"],
    done: ["Fertig eingerichtet. Die Geräte erscheinen gleich hier und in FHEM.", "All set. The devices appear here and in FHEM in a moment."],
    doneAdd: ["Fertig eingerichtet. Als Nächstes kannst du hier etwas hinzufügen:", "All set. Next, you can add something here:"],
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
    cause: ["Genauer Grund: {x}", "Exact reason: {x}"],
    wait: ["Bitte warten …", "Please wait …"],
    external: ["Diese Anmeldung läuft über Home Assistant und wird von fhempy noch nicht unterstützt.", "This login runs via Home Assistant, fhempy doesn't support it yet."],
    unsupported: ["Dieses Feld wird noch nicht unterstützt", "This field is not supported yet"],
    // {x}: names of the fields
    blocked: ["Die Einrichtung geht hier leider nicht weiter: Diese Integration braucht Angaben, die fhempy noch nicht abfragen kann ({x}).", "The setup can't go on here: This integration needs details fhempy can't ask for yet ({x})."],
    required: ["Bitte ausfüllen", "Please fill in"],
    nothing: ["Hier gibt es nichts zur Auswahl.", "There is nothing to choose from."],
    lines: ["Ein Eintrag pro Zeile", "One entry per line"],
    others: ["Weitere, ein Eintrag pro Zeile", "Others, one entry per line"],
    latitude: ["Breitengrad", "Latitude"],
    longitude: ["Längengrad", "Longitude"],
    radius: ["Umkreis in Metern", "Radius in metres"],
    duration: ["Stunden:Minuten:Sekunden, z. B. 00:30:00", "Hours:minutes:seconds, e.g. 00:30:00"],
    durationDays: ["Tage Stunden:Minuten:Sekunden, z. B. 1 00:30:00", "Days hours:minutes:seconds, e.g. 1 00:30:00"],
    badDuration: ["Bitte so eingeben: {x}", "Please enter it like this: {x}"],
    devices: ["Geräte", "Devices"],
    found: ["Gefunden", "Found"],
    creating: ["wird angelegt", "being created"],
    notInFhem: ["nicht in FHEM", "not in FHEM"]
  };
  var api = fhempyPageApi(device, embedded ? "get " + device + " integration_apply" : "");
  var root = $("#fhempyHa"), lang = api.lang, data = null, dialog = null, error = "", busy = false, timer = null, typed = null;
  // the user just chose this integration: the dialog opens by itself
  // ha_add: 1 or the id of a device autodiscovery found
  var autoStart = fhempyHaParam("ha_add"), searching = false;
  // on the page of a device only one line, unless there is something to do
  var opened = !embedded || autoStart !== null || fhempyHaParam("ha_open") !== null;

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
  // the integration only knows the codes of countries and languages, e.g. AT, pt_br
  function codeNames(f) {
    var kind = f.codes, names;
    f.codes = null;
    try { names = new Intl.DisplayNames([lang.toLowerCase()], { type: kind }); } catch (e) { return; }
    f.options.forEach(function (o) {
      try { o[1] = names.of(kind === "region" ? o[1] : o[1].replaceAll("_", "-")); } catch (e) { /* no code, stays as it is */ }
    });
    f.options.sort(function (a, b) { return a[1].localeCompare(b[1], lang); });
    // most likely the country or language the browser is set to
    var own = navigator.language || "", here = kind === "region" ? [own.slice(-2)] : [own, own.slice(0, 2)];
    here = here.find(function (code) { return f.options.some(function (o) { return o[0] === code; }); });
    if (f["default"] === undefined && here) f["default"] = here;
  }
  function selectHtml(f, attrs) {
    var d = f["default"], chosen = [].concat(d === undefined ? [] : d).map(String);
    // own values are possible, too
    if (f.custom && !f.multiple) {
      var list = "hi-list-" + f.name;
      return "<input" + attrs + ' type="text" autocomplete="off" list="' + esc(list) + '" value="' + esc(d === undefined ? "" : fhempyHaLabelOf(f, d)) + '"><datalist id="' + esc(list) + '">' +
        f.options.map(function (o) { return '<option value="' + esc(o[1]) + '"></option>'; }).join("") + "</datalist>";
    }
    var opts = !f.multiple && !(f.required && d !== undefined) ? '<option value=""></option>' : "";
    var html = "<select" + attrs + (f.multiple ? " multiple" : "") + ">" + opts + f.options.map(function (o, i) {
      return '<option value="' + i + '"' + (chosen.indexOf(String(o[0])) >= 0 ? " selected" : "") + ">" + esc(o[1]) + "</option>";
    }).join("") + "</select>";
    if (!f.custom) return f.options.length ? html : html + "<small>" + t("nothing") + "</small>";
    var own = chosen.filter(function (v) { return !f.options.some(function (o) { return String(o[0]) === v; }); });
    return (f.options.length ? html : "") + "<small>" + t(f.options.length ? "others" : "lines") + "</small><textarea" + attrs.replace('id="', 'id="more-').replace("data-name", "data-more") + ">" + esc(own.join("\n")) + "</textarea>";
  }
  function locationHtml(f, path) {
    var d = f["default"] || {}, parts = ["latitude", "longitude"];
    if (f.radius) parts.push("radius");
    return '<div class="hi-loc">' + parts.map(function (k, i) {
      var value = d[k] === undefined && k === "radius" ? 1000 : d[k], max = [90, 180][i];
      return '<label><small>' + t(k) + '</small><input type="number" step="any"' + (max ? ' min="-' + max + '" max="' + max + '"' : ' min="0"') +
        (i ? "" : ' id="hi-' + esc(path) + '"') + ' data-name="' + esc(path + "/" + k) + '" value="' + esc(value) + '"></label>';
    }).join("") + "</div>";
  }
  function input(f, path) {
    if (f.codes) codeNames(f);
    // nothing to choose
    if (f.type === "select" && f.required && !f.multiple && !f.custom && f.options.length === 1) f["default"] = f.options[0][0];
    var d = f["default"], value = d === undefined ? "" : d;
    var attrs = ' id="hi-' + esc(path) + '" data-name="' + esc(path) + '"';
    if (f.type === "select") return selectHtml(f, attrs);
    if (f.type === "location") return locationHtml(f, path);
    if (f.type === "duration") return '<input type="text" autocomplete="off"' + attrs + ' value="' + esc(fhempyHaDurationText(d)) + '"><small>' + t(f.days ? "durationDays" : "duration") + "</small>";
    if (f.type === "qr_code") return '<img class="hi-qr" src="' + esc(f.image) + '" alt="QR code">';
    if (f.type === "number") {
      return '<input type="number"' + attrs + ["min", "max", "step"].map(function (k) {
        return f[k] === undefined ? "" : " " + k + '="' + esc(f[k]) + '"';
      }).join("") + ' value="' + esc(value) + '">';
    }
    if (f.type === "unsupported") return "<small>" + t("unsupported") + "</small>";
    if (f.multiple) return "<textarea" + attrs + ">" + esc([].concat(value).join("\n")) + "</textarea><small>" + t("lines") + "</small>";
    if (f.multiline) return "<textarea" + attrs + ">" + esc(value) + "</textarea>";
    return '<input type="' + (f.type === "password" ? "password" : "text") + '"' + attrs + ' autocomplete="off" value="' + esc(value) + '">';
  }
  function hasError(f) {
    return Boolean((dialog.errors || {})[f.name]) || (f.fields || []).some(hasError);
  }
  function fieldHtml(f, prefix) {
    var path = prefix + f.name, err = (dialog.errors || {})[f.name];
    if (f.type === "constant") return "";
    if (f.type === "section") {
      return "<details" + (f.expanded || hasError(f) ? " open" : "") + "><summary>" + esc(f.label) + "</summary>" +
        (f.help ? "<p>" + md(f.help) + "</p>" : "") + (err ? '<small class="hi-err">' + md(err) + "</small>" : "") +
        f.fields.map(function (sub) { return fieldHtml(sub, path + "/"); }).join("") + "</details>";
    }
    var help = (f.help ? "<small>" + md(f.help) + "</small>" : "") + (err ? '<small class="hi-err">' + md(err) + "</small>" : "");
    if (f.type === "boolean") {
      return '<div class="hi-f"><label><input type="checkbox" data-name="' + esc(path) + '"' + (f["default"] ? " checked" : "") + ">" + esc(f.label) + "</label>" + help + "</div>";
    }
    return '<div class="hi-f"><label for="hi-' + esc(path) + '">' + esc(f.label) + "</label>" + input(f, path) + help + "</div>";
  }
  // errors which belong to no visible field, they must not get lost
  function otherErrors() {
    var errors = dialog.errors || {}, known = {};
    (function add(fields) {
      fields.forEach(function (f) { if (f.type !== "constant") known[f.name] = 1; add(f.fields || []); });
    })(dialog.fields);
    return Object.keys(errors).filter(function (k) { return !known[k]; }).map(function (k) { return errors[k]; });
  }
  function byName(name, attr) {
    return root.find("[" + attr + "]").filter(function () { return $(this).attr(attr) === name; });
  }
  function choiceOf(f, path, v) {
    if (f.multiple) return (v || []).map(function (i) { return f.options[i][0]; }).concat(fhempyHaLines(byName(path, "data-more").val()));
    if (!v) return undefined;
    if (!f.custom) return f.options[v][0];
    var known = f.options.find(function (o) { return o[1] === v; });
    return known ? known[0] : v;
  }
  function numberOf(el) {
    var check = el.validity;
    if (check.badInput || check.rangeUnderflow || check.rangeOverflow) return new Error(el.validationMessage);
    return el.value === "" ? undefined : Number(el.value);
  }
  // What was typed: undefined for nothing, an Error with the text for the user
  function valueOf(f, path) {
    if (f.type === "constant") return f.value;
    if (f.type === "unsupported") return f["default"];
    var el = byName(path, "data-name"), v = el.val();
    if (f.type === "boolean") return el.prop("checked");
    if (f.type === "select") return choiceOf(f, path, v);
    if (f.type === "number") return numberOf(el[0]);
    if (f.type === "text" && f.multiple) v = fhempyHaLines(v);
    if (!v.length) return undefined;
    if (f.type !== "duration") return v;
    return fhempyHaDurationOf(v) || new Error(fhempyHaFill(t("badDuration"), t(f.days ? "durationDays" : "duration")));
  }
  function complain(path, text) {
    var el = byName(path, "data-name");
    el.addClass("hi-bad").attr("aria-invalid", "true").after($('<small class="hi-err hi-miss">').text(text));
    // the browser can't show a field in a closed section
    el.parents("details").prop("open", true);
  }
  function locationOf(f, path) {
    var res = {}, wrong = false, empty = true;
    (f.radius ? ["latitude", "longitude", "radius"] : ["latitude", "longitude"]).forEach(function (k) {
      var v = valueOf({ type: "number" }, path + "/" + k);
      if (v instanceof Error) { wrong = true; complain(path + "/" + k, v.message); } else if (v !== undefined) res[k] = v;
      if (v !== undefined && k !== "radius") empty = false;
    });
    if (wrong) return null;
    if (empty && !f.required) return undefined;
    ["latitude", "longitude"].forEach(function (k) {
      if (res[k] === undefined) { wrong = true; complain(path + "/" + k, t("required")); }
    });
    return wrong ? null : res;
  }
  // values as the integration expects them, null if something is missing
  function values(fields, prefix) {
    var res = {}, missing = false;
    fields.forEach(function (f) {
      var path = prefix + f.name, v;
      if (f.type === "qr_code") return;
      if (f.type === "section") v = values(f.fields, path + "/");
      else if (f.type === "location") v = locationOf(f, path);
      else {
        v = valueOf(f, path);
        if (v instanceof Error) { complain(path, v.message); v = null; }
        else if (v === undefined && f.required) { complain(path, t("required")); v = null; }
      }
      if (v === null) missing = true;
      else if (v !== undefined) res[f.name] = v;
    });
    return missing ? null : res;
  }
  // what the integration wrote into its log about the error
  function causeHtml() { return esc(fhempyHaFill(t("cause"), dialog.cause)); }
  function formHtml() {
    var blocked = fhempyHaBlockedBy(dialog.fields), messages = otherErrors().map(md);
    if (blocked.length) messages.push(esc(fhempyHaFill(t("blocked"), blocked.join(", "))));
    if (dialog.cause) messages.push(causeHtml());
    var next = '<button type="submit" class="hi-b p">' + (dialog.fields.length ? t("next") : "OK") + "</button>";
    return messages.map(function (m) { return '<div class="hi-msg">' + m + "</div>"; }).join("") +
      dialog.fields.map(function (f) { return fieldHtml(f, ""); }).join("") + (blocked.length ? "" : next);
  }
  // some accounts have no devices until something is added
  function createdHtml(close) {
    var made = data.entries.find(function (e) { return e.id === dialog.entry; });
    var more = made && !made.parts.length ? addHtml(made, " p") : "", head = "<h3>" + esc(dialog.title || data.title) + "</h3><p>";
    if (!more) return head + t("done") + "</p>" + close;
    return head + t("doneAdd") + "</p>" + more + close.replace(" p\"", "\"");
  }
  function dialogHtml() {
    var buttons = '<button type="button" class="hi-b" data-do="cancel">' + t("cancel") + "</button>";
    var close = '<button type="button" class="hi-b p" data-do="close">' + t("close") + "</button>";
    var body = (dialog.title ? "<h3>" + esc(dialog.title) + "</h3>" : "") + (dialog.description ? "<p>" + md(dialog.description) + "</p>" : "");
    if (dialog.type === "form") {
      body += formHtml() + buttons;
    } else if (dialog.type === "menu") {
      body += dialog.menu.map(function (m, i) { return '<p><button type="button" class="hi-b" data-do="menu" data-i="' + i + '">' + esc(m[1]) + "</button></p>"; }).join("") + buttons;
    } else if (dialog.type === "progress") {
      body += "<p>" + t("wait") + "</p>" + buttons;
    } else if (dialog.type === "external") {
      body += "<p>" + t("external") + "</p>" + buttons;
    } else if (dialog.type === "create_entry") {
      body = createdHtml(close);
    } else {
      if (TEXTS.reasons[dialog.reason]) body = "<p>" + pick(TEXTS.reasons[dialog.reason]) + "</p>";
      if (dialog.cause) body += '<div class="hi-msg">' + causeHtml() + "</div>";
      body += close;
    }
    // novalidate: the browser says nothing about a field it can't show
    return '<form class="hi-card" novalidate>' + body + "</form>";
  }

  // --- page -------------------------------------------------------------------
  // e.g. "Add place", the integration has the texts
  function addHtml(e, cls) {
    return e.add.map(function (a) {
      return '<button type="button" class="hi-b' + (cls || "") + '" data-do="add" data-kind="' + esc(a[0]) + '" data-id="' + esc(e.id) + '">' + esc(a[1]) + "</button>";
    }).join("");
  }
  function partHtml(e, part) {
    var ids = '" data-id="' + esc(e.id) + '" data-part="' + esc(part.id) + '">';
    return '<div class="hi-row hi-part"><div class="g">' + esc(part.title) + "<small>" + esc(part.kind) + '</small></div><div class="hi-acts">' +
      (part.reconfigure ? '<button type="button" class="hi-b" data-do="part' + ids + t("reconfigure") + "</button>" : "") +
      '<button type="button" class="hi-b" data-do="remove' + ids + t("remove") + "</button></div></div>";
  }
  function partsHtml(e) {
    var add = /progress/.test(e.state) ? "" : addHtml(e);
    return e.parts.map(function (part) { return partHtml(e, part); }).join("") +
      (add ? '<div class="hi-row hi-part"><div class="hi-acts">' + add + "</div></div>" : "");
  }
  function entryState(e) {
    if (e.state === "loaded") return pick(TEXTS.states.connected);
    return e.reason || pick(TEXTS.states[/progress|not_loaded/.test(e.state) ? "connecting" : "disconnected"]);
  }
  function entryHtml(e) {
    // also without a connection: its address or password may have changed
    var ok = e.state === "loaded", change = e.reconfigure && !/progress/.test(e.state);
    return '<div class="hi-row"><div class="g"><b>' + esc(e.title || data.title) + "</b><small>" +
      esc(entryState(e)) + '</small></div><div class="hi-acts">' +
      (ok ? "" : '<button type="button" class="hi-b" data-do="reload" data-id="' + esc(e.id) + '">' + t("reload") + "</button>") +
      (e.options && ok ? '<button type="button" class="hi-b" data-do="options" data-id="' + esc(e.id) + '">' + t("options") + "</button>" : "") +
      (change ? '<button type="button" class="hi-b" data-do="reconfigure" data-id="' + esc(e.id) + '">' + t("reconfigure") + "</button>" : "") +
      '<button type="button" class="hi-b" data-do="remove" data-id="' + esc(e.id) + '">' + t("remove") + "</button></div></div>" + partsHtml(e);
  }
  function deviceHtml(d) {
    var name = d.device ? '<a href="' + FW_root + "?detail=" + encodeURIComponent(d.device) + '">' + esc(d.name) + "</a>" : esc(d.name);
    return '<div class="hi-row"><div class="g"><b>' + name + "</b><small>" + esc(d.model || "") + "</small></div>" + (d.device ? "" : "<small>" + t("notInFhem") + '</small><button type="button" class="hi-b" data-do="create" data-id="' + esc(d.key) + '">' + t("create") + "</button>") + "</div>";
  }
  function foundHtml(f) {
    return '<div class="hi-row"><div class="g"><b>' + esc(f.title) + '</b></div><button type="button" class="hi-b p" data-do="found" data-id="' + esc(f.id) + '">' + t("setup") + "</button></div>";
  }
  function isRunning() { return !/^(starting|downloading|installing|installation failed|not possible|stopped|removed)$/.test(data.state); }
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
    else if (/failed|disconnected|stopped|login|not possible|removed/.test(state)) cls = " bad";
    if (/failed|login|not possible|removed|setup required/.test(state)) opened = true;
    var html = '<div class="hi-head"><h2>' + (embedded ? t("integration") + " " : "") + esc(data.title) + '</h2><span class="hi-state' + cls + '">' + esc(pick(TEXTS.states[state]) || state) + "</span>" +
      (opened ? "" : '<button type="button" class="hi-b" data-do="manage">' + t("manage") + "</button>") + "</div>";
    if (!opened) {
      root.html(html);
      return;
    }
    if (state === "removed") html += '<div class="hi-card"><p>' + t("removed") + '</p><button type="button" class="hi-b p" data-do="begin">' + t("setup") + "</button></div>";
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
      var step = dialog && dialog.step;
      if (answer.error) error = answer.error;
      else if (!["remove", "reload", "update", "create", "begin"].includes(request.action)) dialog = answer.dialog || null;
      // the same step again because of an error
      if (typed && dialog && dialog.type === "form" && dialog.step === step) fhempyHaKeepTyped(dialog.fields, typed);
      typed = null;
      load();
    });
  }
  function load() {
    clearTimeout(timer);
    api.call("get " + device + (embedded ? " integration" : " status"), function (answer) {
      if (!root.closest("body").length) return;
      if (answer.error && !embedded && data && goToDevice()) return;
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
      timer = setTimeout(load, opened ? 3000 : 30000);
    });
  }
  // the FHEM device of the setup is deleted when there is a device
  function goToDevice() {
    var created = data.devices.filter(function (d) { return d.device; });
    if (created.length) location.href = FW_root + "?detail=" + encodeURIComponent(created[0].device);
    return created.length > 0;
  }
  function flowKey() { return dialog.flow_id + dialog.step; }
  function paint() {
    render();
    if (dialog) root.find("form").attr("data-flow", flowKey());
  }

  root.on("submit", "form", function (ev) {
    ev.preventDefault();
    root.find(".hi-miss").remove();
    root.find(".hi-bad").removeClass("hi-bad").removeAttr("aria-invalid");
    var v = values(dialog.fields || [], "");
    if (v === null) {
      root.find(".hi-bad").first().trigger("focus");
      return;
    }
    typed = v;
    root.find("form").removeAttr("data-flow");
    send({ action: "step", flow: dialog.flow_id, data: v });
  });
  // the second click removes it
  function remove(el, id) {
    if (el.data("sure")) send({ action: "remove", entry: id, part: el.attr("data-part") });
    else el.data("sure", true).text(t("removeAsk"));
  }
  var ACTIONS = {
    start: function () { send({ action: "start" }); },
    found: function (el, id) { send({ action: "start", found: id }); },
    options: function (el, id) { send({ action: "start", entry: id }); },
    reconfigure: function (el, id) { send({ action: "start", entry: id, reconfigure: true }); },
    add: function (el, id) { send({ action: "part", entry: id, kind: el.attr("data-kind") }); },
    part: function (el, id) { send({ action: "part", entry: id, part: el.attr("data-part") }); },
    login: function () { send({ action: "step", flow: data.reauth[0], data: null }); },
    menu: function (el) { send({ action: "step", flow: dialog.flow_id, data: { next_step_id: dialog.menu[el.attr("data-i")][0] } }); },
    cancel: function () { send({ action: "cancel", flow: dialog.flow_id }); dialog = null; },
    close: function () {
      var isNew = dialog.type === "create_entry";
      dialog = null;
      if (embedded || !isNew || data.devices.length !== 1 || !goToDevice()) load();
    },
    manage: function () { opened = true; load(); },
    begin: function () { autoStart = "1"; send({ action: "begin" }); },
    create: function (el, id) { send({ action: "create", device: id }); },
    update: function () { send({ action: "update" }); },
    reload: function (el, id) { send({ action: "reload", entry: id }); },
    remove: remove
  };
  root.on("click", "[data-do]", function () {
    var el = $(this);
    ACTIONS[el.attr("data-do")](el, el.attr("data-id"));
  });
  fhempyHaCss();
  load();
}
