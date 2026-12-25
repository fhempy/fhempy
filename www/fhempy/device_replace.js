/* Replace a device (fhempy device_replace): three steps, old device, new
   device, check and replace. Everything technical is in small grey text,
   the decisions are in plain words. */
/* global FW_cmd, FW_root, $ */
function fhempyReplace(device) {
  "use strict";
  var T = {
    DE: {
      title: "Gerät ersetzen",
      intro: "Ein Gerät ist kaputt oder du hast ein besseres gekauft? Lerne das neue Gerät wie gewohnt an. Danach übernimmt es hier Namen, Raum, Automationen und Verlauf des alten, auch von einem anderen Hersteller.",
      step1: "Welches Gerät wird ersetzt?", step2: "Welches ist das neue Gerät?", step3: "Bitte kurz prüfen",
      search: "Suchen …", quiet: "seit {d} still", quietH: "seit {h} Std. still", back: "Zurück",
      best: "passt am besten", suggested: "Vorschläge", all: "Alle anderen Geräte",
      notThere: "Das neue Gerät fehlt? Lerne es zuerst an, dann lade diese Seite neu.",
      takes: "„{n}“ übernimmt alles von „{o}“",
      keeps: "Bleibt wie bisher", name: "Name", room: "Raum", noRoom: "kein Raum",
      uses: { automation: "Automationen", history: "Verläufe und Diagramme", group: "Gruppen", view: "Anzeigen", device: "Andere Geräte" },
      use1: { automation: "Automation", history: "Verlauf oder Diagramm", group: "Gruppe", view: "Anzeige", device: "anderes Gerät" }, keepWork1: "läuft mit dem neuen Gerät weiter",
      keepWork: "laufen mit dem neuen Gerät weiter", none: "Nichts in FHEM nutzt das Gerät bisher.",
      values: "Werte", valuesHelp: "Das neue Gerät nennt manche Werte anders. fhempy liefert sie zusätzlich unter dem alten Namen, Verlauf und Automationen gehen nahtlos weiter.",
      check: "bitte prüfen", noMatch: "kein passender Wert", skip: "nicht übernehmen", more: "{n} weitere Werte", more1: "1 weiterer Wert", less: "weniger anzeigen",
      usedHint: "wird verwendet",
      commands: "Befehle", commandsHelp: "Diese Befehle heißen beim neuen Gerät anders. fhempy passt die Automationen an.",
      onoff: "Ein und Aus", onoffHelp: "Das neue Gerät schreibt {a}. fhempy übersetzt das, damit alles wie bisher {b} sieht.",
      stateCheck: "Bitte nach dem Tausch testen, sie prüfen den Zustand direkt und sehen weiterhin {a}:",
      counter: "Der Zähler des neuen Geräts beginnt bei seinem eigenen Stand, im Diagramm ist an dieser Stelle ein Sprung.",
      go: "Jetzt ersetzen", undoNote: "Du kannst es danach mit einem Klick rückgängig machen.",
      working: "Wird ersetzt …", done: "Fertig! „{o}“ ist jetzt das neue Gerät.", doneHelp: "Name, Raum, Automationen und Verlauf laufen weiter. Das alte Gerät ist entfernt.",
      undo: "Rückgängig machen", undone: "Rückgängig gemacht, alles ist wie vorher.", again: "Noch ein Gerät ersetzen",
      save: "Bitte noch in FHEM auf „Save config“ klicken. FHEM speichert bei dir nicht automatisch, nach einem Neustart wäre die Änderung sonst weg.",
      undoneBut: "Rückgängig gemacht. Bitte prüfe noch diese Punkte:",
      history: "Zuletzt ersetzt", replacedBy: "ersetzt durch", warn: "Hinweis", loading: "Lädt …",
      groups: { power: "Leistung", energy: "Energie", energy_today: "Energie heute", voltage: "Spannung", current: "Strom", temperature: "Temperatur",
        humidity: "Luftfeuchte", battery: "Batterie", battery_low: "Batterie schwach", illuminance: "Helligkeit", motion: "Bewegung", contact: "Fenster/Tür",
        pressure: "Luftdruck", co2: "CO₂", desired_temperature: "Wunschtemperatur", valve: "Ventil", brightness: "Helligkeit", position: "Position",
        color_temperature: "Farbtemperatur", water: "Wasser", smoke: "Rauch" }
    },
    EN: {
      title: "Replace a device",
      intro: "A device broke or you bought a better one? Pair the new device as usual. Then it takes over name, room, automations and history of the old one here, also from another manufacturer.",
      step1: "Which device is replaced?", step2: "Which one is the new device?", step3: "Please check",
      search: "Search …", quiet: "silent for {d}", quietH: "silent for {h} h", back: "Back",
      best: "fits best", suggested: "Suggestions", all: "All other devices",
      notThere: "The new device is missing? Pair it first, then reload this page.",
      takes: "“{n}” takes over everything of “{o}”",
      keeps: "Stays as before", name: "Name", room: "Room", noRoom: "no room",
      uses: { automation: "Automations", history: "History and plots", group: "Groups", view: "Views", device: "Other devices" },
      use1: { automation: "Automation", history: "History or plot", group: "Group", view: "View", device: "Other device" }, keepWork1: "keeps working with the new device",
      keepWork: "keep working with the new device", none: "Nothing in FHEM uses the device yet.",
      values: "Values", valuesHelp: "The new device names some values differently. fhempy also provides them under the old name, history and automations go on seamlessly.",
      check: "please check", noMatch: "no matching value", skip: "don't take over", more: "{n} more values", more1: "1 more value", less: "show less",
      usedHint: "in use",
      commands: "Commands", commandsHelp: "These commands have another name on the new device. fhempy adapts the automations.",
      onoff: "On and off", onoffHelp: "The new device writes {a}. fhempy translates it, so everything sees {b} as before.",
      stateCheck: "Please test these after replacing, they read the state directly and still see {a}:",
      counter: "The meter of the new device starts at its own value, the plot shows a jump there.",
      go: "Replace now", undoNote: "You can undo it with one click afterwards.",
      working: "Replacing …", done: "Done! “{o}” is now the new device.", doneHelp: "Name, room, automations and history keep working. The old device is removed.",
      undo: "Undo", undone: "Undone, everything is as before.", again: "Replace another device",
      save: "Please click “Save config” in FHEM. Your FHEM does not save automatically, the change would be lost after a restart.",
      undoneBut: "Undone. Please still check these points:",
      history: "Recently replaced", replacedBy: "replaced by", warn: "Note", loading: "Loading …",
      groups: { power: "Power", energy: "Energy", energy_today: "Energy today", voltage: "Voltage", current: "Current", temperature: "Temperature",
        humidity: "Humidity", battery: "Battery", battery_low: "Battery low", illuminance: "Brightness", motion: "Motion", contact: "Window/door",
        pressure: "Air pressure", co2: "CO₂", desired_temperature: "Desired temperature", valve: "Valve", brightness: "Brightness", position: "Position",
        color_temperature: "Color temperature", water: "Water", smoke: "Smoke" }
    }
  };
  var root = $("#fhempyReplace");
  var lang = "EN", list = null, old = null, cand = null, prev = null, choice = {}, cmds = {}, showMore = false, last = null;

  function tr() { return T[lang] || T.EN; }
  function fmt(text, v) { return text.replace(/\{(\w)\}/g, function (m, k) { return v[k] !== undefined ? v[k] : m; }); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function label(d) { return d.alias || d.name; }
  function b64(obj) {
    return btoa(unescape(encodeURIComponent(JSON.stringify(obj)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function call(cmd, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function (answer) {
      var parsed;
      try { parsed = JSON.parse(answer); } catch (e) { parsed = { error: answer || "?" }; }
      cb(parsed);
    });
  }
  // FHEM answers a set empty when fhempy needs longer than 50 ms, the
  // result is fetched with get reply <rid> then
  function apply(data, cb) {
    var rid = Math.random().toString(36).slice(2), tries = 0;
    data.rid = rid;
    function poll() {
      call("get " + device + " reply " + rid, function (res) {
        if (res.pending && ++tries < 240) { setTimeout(poll, 250); return; }
        cb(res.pending ? { error: "FHEM did not answer" } : res);
      });
    }
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + device + " apply " + b64(data)) + "&XHR=1", function (answer) {
      var parsed = null;
      try { parsed = JSON.parse(answer); } catch (e) { parsed = null; }
      if (parsed && (parsed.history || parsed.error)) {
        call("get " + device + " reply " + rid, function () { /* drop the stored copy */ });
        cb(parsed);
      } else if (answer && String(answer).trim() && !parsed) {
        cb({ error: String(answer) });
      } else {
        poll();
      }
    });
  }

  function css() {
    if ($("#fhempyReplaceCss").length) return;
    $("head").append('<style id="fhempyReplaceCss">' +
      "#fhempyReplace{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:#1C2128;background:#F4F5F7;border-radius:16px;padding:18px;margin:0 0 16px;max-width:860px;text-align:left;font-size:var(--fs-m,15px);line-height:1.45}" +
      "#fhempyReplace *{box-sizing:border-box}#fhempyReplace.busy{opacity:.6;pointer-events:none}" +
      ".dr-h2{margin:0 0 4px;font-size:var(--fs-xl,22px)}.dr-intro{color:#4A525E;margin:0 0 16px}" +
      ".dr-steps{display:flex;gap:6px;margin:0 0 14px}.dr-steps i{flex:1;height:5px;border-radius:3px;background:#DDE1E6}.dr-steps i.on{background:#3D7FC4}" +
      ".dr-q{font-size:var(--fs-l,18px);font-weight:var(--fw-b,700);margin:0 0 10px}" +
      ".dr-in{width:100%;height:42px;border-radius:12px;border:1px solid #D5D9DF;padding:0 14px;font-size:var(--fs-m,15px);margin:0 0 10px;background:#fff}" +
      ".dr-list{background:#fff;border:1px solid #E3E6EB;border-radius:14px;overflow:hidden;max-height:460px;overflow-y:auto}" +
      ".dr-it{display:flex;align-items:center;gap:10px;padding:11px 14px;border-top:1px solid #EEF0F3;cursor:pointer;width:100%;background:none;border-left:0;border-right:0;border-bottom:0;text-align:left;font:inherit;color:inherit}" +
      ".dr-it:first-child{border-top:0}.dr-it:hover{background:#F3F7FC}.dr-it b{display:block;font-weight:600}.dr-it small{color:#69717D}.dr-it .dr-grow{flex:1;min-width:0}" +
      ".dr-badge{font-size:var(--fs-s,12px);border-radius:10px;padding:2px 8px;white-space:nowrap}.dr-badge.q{background:#FFF4DF;color:#6E4300}.dr-badge.g{background:#E3F3E8;color:#1E6B36}" +
      ".dr-sec{font-size:var(--fs-s,12px);color:#69717D;text-transform:uppercase;letter-spacing:.07em;font-weight:700;margin:16px 0 8px}" +
      ".dr-card{background:#fff;border:1px solid #E3E6EB;border-radius:14px;padding:14px;margin:0 0 12px}.dr-card h3{margin:0 0 6px;font-size:var(--fs-m,16px)}" +
      ".dr-help{color:#69717D;font-size:var(--fs-s,13px);margin:0 0 10px}.dr-big{font-size:var(--fs-l,19px);font-weight:700;margin:0 0 14px}" +
      ".dr-row{display:flex;align-items:center;gap:10px;padding:8px 0;border-top:1px solid #EEF0F3;flex-wrap:wrap}.dr-row:first-of-type{border-top:0}" +
      ".dr-row .dr-grow{flex:1;min-width:150px}.dr-row small{color:#69717D;display:block}" +
      ".dr-row select{height:34px;border-radius:10px;border:1px solid #D5D9DF;padding:0 8px;background:#fff;font-size:var(--fs-m,14px);max-width:230px}" +
      ".dr-row.warn select{border-color:#E0A030;background:#FFFBF2}" +
      ".dr-kv{display:grid;grid-template-columns:auto 1fr;gap:4px 14px}.dr-kv span{color:#69717D}" +
      ".dr-uses{margin:8px 0 0;padding:0;list-style:none}.dr-uses li{padding:3px 0}.dr-uses small{color:#69717D}" +
      ".dr-b{height:38px;padding:0 16px;border-radius:19px;border:1px solid #D5D9DF;background:#fff;font-weight:600;font-size:var(--fs-m,14px);cursor:pointer;color:#1C2128}" +
      ".dr-b.p{background:#3D7FC4;border-color:#3D7FC4;color:#fff;height:46px;padding:0 26px;font-size:var(--fs-l,16px)}.dr-b.l{border:0;background:none;color:#3D7FC4;padding:0 4px}" +
      ".dr-act{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:14px 0 0}.dr-act small{color:#69717D}" +
      ".dr-ok{background:#E3F3E8;color:#1E6B36;border-radius:14px;padding:16px;margin:0 0 12px}.dr-ok b{font-size:var(--fs-l,18px);display:block;margin:0 0 4px}" +
      ".dr-err{background:#FDECEC;color:#8A1F1F;border-radius:10px;padding:10px 12px;margin:8px 0}" +
      ".dr-warn{background:#FFF4DF;color:#6E4300;border-radius:10px;padding:10px 12px;margin:10px 0 0}" +
      ".dr-note{color:#69717D;font-size:var(--fs-s,13px);margin:10px 0 0}" +
      "@media (max-width:600px){#fhempyReplace{border-radius:0;padding:12px}.dr-row select{max-width:100%;width:100%}}" +
      "</style>");
  }

  function steps(n) {
    return '<div class="dr-steps">' + [1, 2, 3].map(function (i) { return '<i class="' + (i <= n ? "on" : "") + '"></i>'; }).join("") + "</div>";
  }
  function head() {
    var t = tr();
    return '<h2 class="dr-h2">' + esc(t.title) + '</h2><p class="dr-intro">' + esc(t.intro) + "</p>";
  }
  function quiet(d) {
    if (!d.offline || d.age === null || d.age === undefined) return "";
    var t = tr(), h = Math.round(d.age / 3600), days = Math.round(d.age / 86400);
    var text = h < 48 ? fmt(t.quietH, { h: h }) : fmt(t.quiet, { d: days + (lang === "DE" ? " Tagen" : " days") });
    return '<span class="dr-badge q">' + esc(text) + "</span>";
  }
  function item(d, extra) {
    return '<button type="button" class="dr-it" data-name="' + esc(d.name) + '"><span class="dr-grow"><b>' + esc(label(d)) + "</b><small>" +
      esc((d.room ? d.room + " · " : "") + d.name + " · " + d.type) + "</small></span>" + (extra || "") + quiet(d) + "</button>";
  }
  function filterList(input, box) {
    input.on("input", function () {
      var q = $(this).val().toLowerCase();
      box.find(".dr-it").each(function () { $(this).toggle($(this).text().toLowerCase().indexOf(q) >= 0); });
    });
  }
  function historyHtml() {
    var t = tr();
    if (!list || !list.history || !list.history.length) return "";
    return '<div class="dr-sec">' + esc(t.history) + '</div><div class="dr-card">' + list.history.map(function (h) {
      return '<div class="dr-row"><span class="dr-grow">' + esc(h.alias || h.old) + " " + esc(t.replacedBy) + " " + esc(h.new) +
        "<small>" + esc(h.time) + "</small></span>" + (h.undo === false ? "" : '<button type="button" class="dr-b" data-undo="' + esc(h.id) + '">' + esc(t.undo) + "</button>") + "</div>";
    }).join("") + "</div>";
  }
  function bindUndo() {
    root.find("[data-undo]").on("click", function () { undo($(this).data("undo")); });
  }
  function error(text) { return '<div class="dr-err">' + esc(text) + "</div>"; }

  function start() {
    root.addClass("busy");
    call("get " + device + " devices", function (res) {
      root.removeClass("busy");
      if (res.error) { root.html(head() + error(res.error)); return; }
      list = res; lang = res.lang || lang; old = null; cand = null; prev = null; choice = {}; cmds = {}; showMore = false;
      step1();
    });
  }

  function step1() {
    var t = tr();
    root.html(head() + steps(1) + '<div class="dr-q">' + esc(t.step1) + '</div><input class="dr-in" type="search" placeholder="' +
      esc(t.search) + '"><div class="dr-list">' + list.devices.map(function (d) { return item(d); }).join("") + "</div>" + historyHtml());
    filterList(root.find(".dr-in"), root.find(".dr-list"));
    root.find(".dr-it").on("click", function () { chooseOld($(this).data("name")); });
    bindUndo();
  }

  function chooseOld(name) {
    root.addClass("busy");
    call("get " + device + " candidates " + name, function (res) {
      root.removeClass("busy");
      if (res.error) { root.append(error(res.error)); return; }
      old = res.old; cand = res.candidates;
      step2();
    });
  }

  function step2() {
    var t = tr();
    var top = cand.slice(0, 4).filter(function (c) { return c.score >= 30; });
    var rest = cand.filter(function (c) { return top.indexOf(c) < 0; });
    var h = head() + steps(2) + '<div class="dr-q">' + esc(t.step2) + '</div><p class="dr-help">' + esc(label(old)) + " → ?</p>";
    if (top.length) {
      h += '<div class="dr-sec">' + esc(t.suggested) + '</div><div class="dr-list dr-top">' + top.map(function (c, i) {
        return item(c, i === 0 ? '<span class="dr-badge g">' + esc(t.best) + "</span>" : "");
      }).join("") + "</div>";
    }
    h += '<div class="dr-sec">' + esc(t.all) + '</div><input class="dr-in" type="search" placeholder="' + esc(t.search) + '">' +
      '<div class="dr-list dr-rest">' + rest.map(function (c) { return item(c); }).join("") + "</div>" +
      '<p class="dr-note">' + esc(t.notThere) + '</p><div class="dr-act"><button type="button" class="dr-b l" data-back="1">← ' + esc(t.back) + "</button></div>";
    root.html(h);
    filterList(root.find(".dr-in"), root.find(".dr-rest"));
    root.find(".dr-it").on("click", function () { chooseNew($(this).data("name")); });
    root.find("[data-back]").on("click", step1);
  }

  function chooseNew(name) {
    root.addClass("busy");
    call("get " + device + " preview " + old.name + " " + name, function (res) {
      root.removeClass("busy");
      if (res.error) { root.append(error(res.error)); return; }
      prev = res; choice = {}; cmds = {}; showMore = false;
      prev.readings.forEach(function (r) { choice[r.old] = r.sure ? r.new : (r.new && r.used ? r.new : ""); });
      prev.commands.forEach(function (c) { cmds[c.old] = c.new; });
      step3();
    });
  }

  function readingName(r) {
    var g = tr().groups[r.group];
    return g ? g : r.old;
  }
  function options(all, selected, emptyText) {
    return '<option value="">' + esc(emptyText) + "</option>" + all.map(function (n) {
      return '<option value="' + esc(n) + '"' + (n === selected ? " selected" : "") + ">" + esc(n) + "</option>";
    }).join("");
  }

  function step3() {
    var t = tr();
    var o = prev.old, n = prev.new, room = (prev.attrs.room || o.room || "").split(",").filter(function (r) { return r !== n.type; }).join(", ");
    var h = head() + steps(3) + '<div class="dr-q">' + esc(t.step3) + "</div>";
    h += '<div class="dr-big">' + esc(fmt(t.takes, { n: label(n), o: label(o) })) + "</div>";
    // what stays
    h += '<div class="dr-card"><h3>✓ ' + esc(t.keeps) + '</h3><div class="dr-kv"><span>' + esc(t.name) + "</span><b>" + esc(label(o)) +
      "</b><span>" + esc(t.room) + "</span><b>" + esc(room || t.noRoom) + "</b></div>";
    if (prev.uses.length) {
      var kinds = {};
      prev.uses.forEach(function (u) { (kinds[u.kind] = kinds[u.kind] || []).push(u); });
      h += '<ul class="dr-uses">' + Object.keys(kinds).map(function (k) {
        var one = kinds[k].length === 1;
        return "<li>✓ <b>" + kinds[k].length + " " + esc((one ? t.use1 : t.uses)[k] || k) + "</b> " + esc(one ? t.keepWork1 : t.keepWork) + "<br><small>" +
          esc(kinds[k].map(function (u) { return u.alias || u.name; }).join(", ")) + "</small></li>";
      }).join("") + "</ul>";
    } else {
      h += '<p class="dr-note">' + esc(t.none) + "</p>";
    }
    h += "</div>";
    // values
    var main = prev.readings.filter(function (r) { return r.used || r.new; });
    var other = prev.readings.filter(function (r) { return !(r.used || r.new); });
    if (prev.readings.length) {
      h += '<div class="dr-card"><h3>' + esc(t.values) + '</h3><p class="dr-help">' + esc(t.valuesHelp) + "</p>";
      var row = function (r) {
        var unsure = r.used && (!choice[r.old] || !r.sure);
        return '<div class="dr-row' + (unsure ? " warn" : "") + '"><span class="dr-grow"><b>' + esc(readingName(r)) + "</b>" +
          (unsure ? ' <span class="dr-badge q">' + esc(r.new ? t.check : t.noMatch) + "</span>" : "") +
          "<small>" + esc(r.old + (r.old_value !== "" ? " (" + r.old_value + ")" : "")) + (r.used ? " · " + esc(t.usedHint) : "") + "</small></span>" +
          "<span>→</span><select data-reading=\"" + esc(r.old) + '">' + options(prev.new_readings, choice[r.old], t.skip) + "</select></div>";
      };
      h += main.map(row).join("");
      if (main.some(function (r) { return r.group === "energy" && r.new; })) h += '<p class="dr-note">' + esc(t.counter) + "</p>";
      if (other.length) {
        h += showMore ? other.map(row).join("") + '<button type="button" class="dr-b l" data-more="0">' + esc(t.less) + "</button>"
          : '<button type="button" class="dr-b l" data-more="1">' + esc(other.length === 1 ? t.more1 : fmt(t.more, { n: other.length })) + "</button>";
      }
      h += "</div>";
    }
    if (prev.commands.length) {
      h += '<div class="dr-card"><h3>' + esc(t.commands) + '</h3><p class="dr-help">' + esc(t.commandsHelp) + "</p>" + prev.commands.map(function (c) {
        return '<div class="dr-row' + (cmds[c.old] ? "" : " warn") + '"><span class="dr-grow"><b>' + esc(c.old) + "</b></span><span>→</span>" +
          '<select data-command="' + esc(c.old) + '">' + options(prev.new_commands, cmds[c.old], t.skip) + "</select></div>";
      }).join("") + "</div>";
    }
    if (prev.event_map) {
      var pairs = prev.event_map.split("/").filter(Boolean).map(function (p) { return p.split(":"); });
      h += '<div class="dr-card"><h3>' + esc(t.onoff) + '</h3><p class="dr-help" style="margin:0">' + esc(fmt(t.onoffHelp, {
        a: pairs.map(function (p) { return p[0]; }).join("/"), b: pairs.map(function (p) { return p[1]; }).join("/") })) + "</p>" +
        ((prev.state_check || []).length ? '<div class="dr-warn">' + esc(fmt(t.stateCheck, { a: pairs.map(function (p) { return p[0]; }).join("/") })) +
          " <b>" + esc(prev.state_check.join(", ")) + "</b></div>" : "") + "</div>";
    }
    h += '<div class="dr-act"><button type="button" class="dr-b p" data-go="1">' + esc(t.go) + "</button><small>" + esc(t.undoNote) +
      '</small></div><div class="dr-act"><button type="button" class="dr-b l" data-back="1">← ' + esc(t.back) + "</button></div>";
    root.html(h);
    root.find("[data-reading]").on("change", function () { choice[$(this).data("reading")] = $(this).val(); });
    root.find("[data-command]").on("change", function () { cmds[$(this).data("command")] = $(this).val(); });
    root.find("[data-more]").on("click", function () { showMore = $(this).data("more") === 1; step3(); });
    root.find("[data-back]").on("click", step2);
    root.find("[data-go]").on("click", go);
  }

  function go() {
    var t = tr();
    root.find("[data-go]").text(t.working);
    root.addClass("busy");
    apply({ action: "replace", old: prev.old.name, new: prev.new.name, readings: choice, commands: cmds }, function (res) {
      root.removeClass("busy");
      if (res.error || !res.done) {
        root.append(error(res.error || (res.errors || []).join("\n") || "?"));
        root.find("[data-go]").text(t.go);
        return;
      }
      if (list) list.history = res.history;
      last = { id: res.id, old: prev.old };
      var h = head() + '<div class="dr-ok"><b>✓ ' + esc(fmt(t.done, { o: label(prev.old) })) + "</b>" + esc(t.doneHelp) + "</div>";
      if (res.errors && res.errors.length) h += '<div class="dr-err"><b>' + esc(t.warn) + ":</b> " + esc(res.errors.join(" · ")) + "</div>";
      h += saveHint(res);
      h += '<div class="dr-act"><button type="button" class="dr-b" data-undo="' + esc(res.id) + '">' + esc(t.undo) +
        '</button><button type="button" class="dr-b l" data-again="1">' + esc(t.again) + "</button></div>";
      root.html(h);
      bindUndo();
      root.find("[data-again]").on("click", start);
    });
  }

  function saveHint(res) {
    return res.saved === false ? '<div class="dr-warn">' + esc(tr().save) + "</div>" : "";
  }

  function undo(id) {
    var t = tr();
    root.addClass("busy");
    apply({ action: "undo", id: id }, function (res) {
      root.removeClass("busy");
      if (res.error || !res.undone) { root.append(error(res.error || (res.errors || []).join("\n") || "?")); return; }
      root.html(head() + '<div class="dr-ok"><b>↩ ' + esc(res.errors && res.errors.length ? t.undoneBut : t.undone) + "</b>" + esc((res.errors || []).join(" · ")) + "</div>" + saveHint(res) + '<div class="dr-act"><button type="button" class="dr-b" data-again="1">' +
        esc(t.again) + "</button></div>");
      root.find("[data-again]").on("click", start);
    });
  }

  css();
  root.html('<p class="dr-note">' + esc(T.EN.loading) + "</p>");
  start();
}
