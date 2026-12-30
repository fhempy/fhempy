/* Rooms (fhempy home_organizer): the devices on the left, the rooms always
   visible on the right (at the bottom on a phone). Tap one or many devices,
   tap the room, done. The page changes at once and saves in the background,
   everything can be taken back. */
/* global fhempyPageApi, $ */
function fhempyRooms(device) {
  "use strict";
  // every text as [German, English]
  var TEXTS = {
    title: ["Räume einrichten", "Set up rooms"],
    loading: ["Lädt …", "Loading …"],
    failed: ["Die Räume konnten nicht geladen werden. Bitte die Seite neu laden.", "The rooms could not be loaded. Please reload the page."],
    old: ["Diese Seite ist neuer als das laufende fhempy. Bitte fhempy aktualisieren, dann die Seite neu laden.",
      "This page is newer than the running fhempy. Please update fhempy, then reload the page."],
    progress: ["{n} von {a} Geräten haben einen Raum", "{n} of {a} devices have a room"],
    saving: ["Speichert …", "Saving …"],
    undo: ["Rückgängig", "Undo"],
    search: ["Gerät suchen …", "Search device …"],
    without: ["Ohne Raum", "Without room"],
    all: ["Alle", "All"],
    noRoom: ["Braucht keinen Raum", "Needs no room"],
    help: ["Ein oder mehrere Geräte antippen, dann den Raum antippen.", "Tap one or more devices, then tap the room."],
    selectAll: ["Alle {n} auswählen", "Select all {n}"],
    deselect: ["Auswahl aufheben", "Clear selection"],
    suggestions: ["Vorschläge", "Suggestions"],
    accept: ["Alle Vorschläge übernehmen ({n})", "Accept all suggestions ({n})"],
    toRoom: ["Nach {r}", "To {r}"],
    wrong: ["Vorschlag passt nicht", "Suggestion doesn't fit"],
    rest: ["Noch offen", "Still open"],
    done: ["Alle Geräte haben einen Raum. 🎉", "Every device has a room. 🎉"],
    nothing: ["Kein Gerät gefunden.", "No device found."],
    empty: ["Noch kein Gerät in diesem Raum.", "No device in this room yet."],
    rooms: ["Räume im Haus", "Rooms of the home"],
    chosen: ["{n} Geräte kommen nach …", "Put {n} devices into …"],
    chosen1: ["{d} kommt nach …", "Put {d} into …"],
    newRoom: ["Neuer Raum", "New room"],
    newName: ["Name des Raums", "Name of the room"],
    ok: ["OK", "OK"],
    cancel: ["Abbrechen", "Cancel"],
    takeOut: ["Aus dem Raum nehmen", "Take out of the room"],
    needsRoom: ["Braucht doch einen Raum", "Needs a room after all"],
    keys: ["Tastatur: Anfang des Raums tippen, dann Enter. Umschalt + Klick wählt einen Bereich.",
      "Keyboard: type the start of the room, then Enter. Shift + click selects a range."],
    rename: ["Umbenennen", "Rename"],
    isGroup: ["Ist kein Raum", "Is no room"],
    remove: ["Leeren Raum entfernen", "Remove empty room"],
    ask: ["Ist das ein Raum im Haus?", "Is this a room of the home?"],
    more: ["noch {n} weitere", "{n} more"],
    yes: ["Ja, Raum", "Yes, a room"],
    no: ["Nein", "No"],
    groups: ["Technische Gruppen", "Technical groups"],
    groupsHelp: ["Zigbee, Logs und Ähnliches sind Gruppen, keine Räume. Die Geräte bleiben darin, auch wenn sie einen Raum bekommen. Das Dashboard zeigt nur die Räume.",
      "Zigbee, logs and the like are groups, no rooms. The devices stay in them when they get a room. The dashboard only shows the rooms."],
    isRoom: ["Ist ein Raum", "Is a room"],
    devices: ["{n} Geräte", "{n} devices"],
    device: ["1 Gerät", "1 device"],
    moved: ["{d} → {r}", "{d} → {r}"],
    movedOut: ["{d} aus dem Raum genommen", "{d} taken out of the room"],
    markedNo: ["{d}: braucht keinen Raum", "{d}: needs no room"],
    markedYes: ["{d}: braucht einen Raum", "{d}: needs a room"],
    undone: ["Rückgängig gemacht", "Undone"],
    accepted: ["{d} in ihre Räume verteilt", "{d} put into their rooms"],
    identify: ["Zeigen, welches Gerät das ist", "Show which device this is"],
    showing: ["{d} meldet sich", "{d} shows itself"],
    askSwitch: ["{d} schaltet kurz um, auch was daran hängt.", "{d} switches briefly, with everything connected to it."],
    doSwitch: ["Umschalten", "Switch"],
    values: { on: ["an", "on"], off: ["aus", "off"], open: ["offen", "open"], closed: ["zu", "closed"], tilted: ["gekippt", "tilted"],
      occupied: ["Bewegung", "motion"], quiet: ["keine Bewegung", "no motion"], alarm: ["Alarm", "alarm"], ok: ["kein Alarm", "no alarm"],
      locked: ["versperrt", "locked"], unlocked: ["entsperrt", "unlocked"], playing: ["spielt", "playing"], target: ["Soll", "target"],
      openAt: ["offen", "open"], unreachable: ["nicht erreichbar", "not reachable"] },
    kinds: { light: ["Licht", "Lights"], power: ["Schalter", "Switches"], climate: ["Klima", "Climate"], blind: ["Rollos", "Blinds"],
      sensor: ["Sensoren", "Sensors"], media: ["Musik & TV", "Media"], other: ["Sonstige", "Other"] },
    why: { sibling: ["gehört zu einem Gerät in diesem Raum", "belongs to a device in this room"], same: ["ein Gerät mit diesem Namen ist in diesem Raum", "a device with this name is in this room"],
      name: ["am Namen erkannt", "recognized by the name"], word: ["ähnlich benannte Geräte sind in diesem Raum", "devices with similar names are in this room"] },
    reasons: { user: ["von dir festgelegt", "set by you"], system: ["von FHEM", "by FHEM"], module: ["Name eines Modultyps", "name of a module type"],
      name: ["am Namen erkannt", "recognized by the name"], logic: ["nur Logik und Gateways", "only logic and gateways"],
      overlap: ["die Geräte sind auch in echten Räumen", "its devices are in real rooms too"], guess: ["vermutet", "guessed"] }
  };
  var ICON = { light: "💡", dimmer: "💡", blind: "🪟", thermostat: "🌡️", switch: "🔌", outlet: "🔌", contact: "🚪", motion: "🏃",
    temperature: "🌡️", humidity: "💧", media: "🎵", lock: "🔒", fan: "🌀", smoke: "🔥", water: "💧", inputs: "🎛️",
    vacuum: "🧹", car: "🚗", wallbox: "⚡", heatpump: "♨️", irrigation: "🌱" };
  var KINDS = { light: "light", dimmer: "light", switch: "power", outlet: "power", fan: "climate", thermostat: "climate", temperature: "climate",
    humidity: "climate", heatpump: "climate", blind: "blind", contact: "sensor", motion: "sensor", smoke: "sensor", water: "sensor", lock: "sensor",
    inputs: "sensor", media: "media" };
  var KIND_ORDER = ["light", "power", "climate", "blind", "sensor", "media", "other"];
  // questions "Is this a room?" shown at once
  var MAX_QUESTIONS = 3;
  var TOAST_TIME = 8000;
  // values older than this are read again when the page is used
  var VALUES_AGE = 20000;

  var api = fhempyPageApi(device);
  var root = $("#fhempyRooms");
  var data = null;
  // view: "open", "all", "none" or "room" (then room is its name)
  var S = { view: "open", room: "", kind: "", find: "", picked: {}, last: "", wrong: {}, edit: "", typed: "", questions: false, groups: false };
  // changes: one is sent, the others wait. undo: changes which can be taken back
  var queue = [], sending = false, fresh = null, undo = [], errors = [], toastTimer = null;
  // current values of the devices: {id: {temperature: 8.2, ...}}
  var values = {}, valuesTime = 0, valuesAsked = false;

  function t(key, values, group) {
    var text = (group ? TEXTS[group] : TEXTS)[key];
    if (!text) return key;
    text = text[api.lang === "DE" ? 0 : 1];
    return text.replace(/\{(\w)\}/g, function (m, k) { return values && values[k] !== undefined ? values[k] : m; });
  }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replaceAll('"', "&quot;"); }
  function lower(v) { return String(v || "").toLowerCase(); }
  function plain(v) { return lower(v).replace(/[\s_.-]/g, ""); }
  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function byName(a, b) { return lower(a.name) < lower(b.name) ? -1 : 1; }
  function count(n) { return n === 1 ? t("device") : t("devices", { n: n }); }
  function ids(list) { return list.map(function (d) { return d.id; }); }

  // --- data ------------------------------------------------------------------

  // every device once, inRooms: the rooms it is in
  function allDevices() {
    var seen = {}, list = [];
    data.rooms.forEach(function (r) {
      r.devices.forEach(function (d) {
        if (!seen[d.id]) { seen[d.id] = $.extend({}, d, { inRooms: [] }); list.push(seen[d.id]); }
        seen[d.id].inRooms.push(r.name);
      });
    });
    return list.concat(data.unassigned, data.no_room);
  }
  function roomOf(name) { return data.rooms.filter(function (r) { return r.name === name; })[0]; }
  function pickedIds() { return Object.keys(S.picked); }
  function named(list) {
    if (list.length !== 1) return count(list.length);
    var found = allDevices().filter(function (d) { return d.id === list[0]; })[0];
    return found ? found.name : list[0];
  }

  // the same change in the data of the page, before FHEM has it
  function change(op) {
    if (op.op === "move" || op.op === "needs_room") {
      var moved = [];
      allDevices().forEach(function (d) {
        if (op.devices.indexOf(d.id) >= 0) { d = $.extend({}, d); delete d.inRooms; delete d.suggestion; moved.push(d); }
      });
      var stays = function (d) { return op.devices.indexOf(d.id) < 0; };
      data.rooms.forEach(function (r) { r.devices = r.devices.filter(stays); });
      data.unassigned = data.unassigned.filter(stays);
      data.no_room = data.no_room.filter(stays);
      var target = data.unassigned;
      if (op.op === "needs_room" && !op.needed) target = data.no_room;
      if (op.room) {
        if (!roomOf(op.room)) addRoom(op.room);
        target = roomOf(op.room).devices;
      }
      moved.forEach(function (d) { target.push(d); });
      target.sort(byName);
    } else if (op.op === "kind") {
      var room = roomOf(op.room), group = data.technical.filter(function (g) { return g.name === op.room; })[0];
      if (op.kind === "real") {
        if (room) { room.sure = true; room.reason = "user"; } else addRoom(op.room);
        data.technical = data.technical.filter(function (g) { return g !== group; });
      } else {
        data.rooms = data.rooms.filter(function (r) { return r !== room; });
        if (group) { group.sure = true; group.reason = "user"; }
        else if (room && op.kind === "technical") data.technical.push({ name: op.room, sure: true, reason: "user", count: room.devices.length, examples: [] });
      }
    } else if (op.op === "rename") {
      var source = roomOf(op.from), into = roomOf(op.to);
      if (!source) return;
      if (into) {
        into.devices = into.devices.concat(source.devices).sort(byName);
        data.rooms = data.rooms.filter(function (r) { return r !== source; });
      } else { source.name = op.to; data.rooms.sort(byName); }
    }
  }
  function addRoom(name) {
    data.rooms.push({ name: name, sure: true, reason: "user", devices: [] });
    data.rooms.sort(byName);
  }

  function run(ops, text) {
    if (!ops.length) return;
    var entry = { ops: ops, before: clone(data) };
    ops.forEach(change);
    queue.push(entry);
    undo.push(entry);
    if (undo.length > 20) undo.shift();
    finish(text);
  }
  function takeBack() {
    var last = undo.pop();
    if (!last) return;
    data = clone(last.before);
    // not sent yet: FHEM never hears of it
    if (queue.indexOf(last) >= 0 && !last.rid) queue.splice(queue.indexOf(last), 1);
    else queue.push({ undo: last });
    finish(t("undone"), true);
  }
  function finish(text, noUndo) {
    S.picked = {}; S.typed = ""; S.edit = ""; errors = []; fresh = null;
    if (S.view === "room" && !roomOf(S.room)) S.view = "open";
    render();
    toast(text, noUndo);
    send();
    loadValues();
  }
  function send() {
    if (sending || !queue.length) return;
    var entry = queue[0];
    var payload = { ops: entry.undo ? [{ op: "undo", rid: entry.undo.rid }] : entry.ops };
    sending = true;
    api.apply(payload, function (answer) {
      sending = false;
      queue.shift();
      if (answer.error || !answer.rooms) {
        // unknown what FHEM has now: read it again
        queue = []; undo = [];
        errors = [answer.error || t("failed")];
        api.call("get " + device + " overview", receive);
        return;
      }
      if ((answer.errors || []).length) errors = answer.errors;
      receive(answer);
      send();
    });
    // the name of this change for undo
    entry.rid = payload.rid;
  }

  function receive(answer) {
    if (answer.lang) api.lang = answer.lang;
    if (answer.error || !answer.rooms || !answer.no_room) {
      root.html('<div class="ho-err">' + esc(answer.error || t(answer.rooms ? "old" : "failed")) + "</div>");
      return;
    }
    // the user is choosing: nothing moves under the finger
    if (data && (pickedIds().length || S.edit)) { fresh = answer; head(); return; }
    fresh = null;
    data = answer;
    queue.forEach(function (entry) {
      if (entry.undo) data = clone(entry.undo.before);
      else { entry.before = clone(data); entry.ops.forEach(change); }
    });
    if (S.view === "room" && !roomOf(S.room)) S.view = "open";
    render();
  }

  // --- values and identify ---------------------------------------------------

  function loadValues(now) {
    if (valuesAsked || document.hidden || (!now && Date.now() - valuesTime < VALUES_AGE)) return;
    valuesAsked = true;
    api.call("get " + device + " values", function (answer) {
      valuesAsked = false;
      valuesTime = Date.now();
      if (!answer.values) return;
      values = answer.values;
      root.find(".ho-dev[data-dev]").each(function () { $(this).find(".ho-val").text(valueText($(this).attr("data-dev"))); });
    });
  }
  function num(v, unit) {
    var text = String(Math.round(v * 10) / 10);
    return (api.lang === "DE" ? text.replace(".", ",") : text) + "\u00a0" + unit;
  }
  function word(key) { return t(key, null, "values"); }
  // [part of the values, its text]
  var VALUE_TEXTS = [
    ["unreachable", function () { return word("unreachable"); }],
    ["temperature", function (v) { return num(v, "°C"); }],
    ["current", function (v) { return num(v, "°C"); }],
    ["target", function (v) { return word("target") + " " + num(v, "°C"); }],
    ["humidity", function (v) { return num(v, "%"); }],
    ["co2", function (v) { return num(v, "ppm"); }],
    ["on", function (v, all) { return all.playing ? "" : word(v ? "on" : "off"); }],
    ["level", function (v, all) { return all.on === false ? "" : num(v, "%"); }],
    ["percent", function (v, all) { return all.on === false ? "" : num(v, "%"); }],
    ["power", function (v) { return num(v, "W"); }],
    ["closed", function (v, all) { return word(v ? "closed" : all.tilted ? "tilted" : "open"); }],
    ["occupied", function (v) { return word(v ? "occupied" : "quiet"); }],
    ["position", function (v) { return v === 0 ? word("closed") : v === 100 ? word("open") : num(v, "%") + " " + word("openAt"); }],
    ["alarm", function (v) { return word(v ? "alarm" : "ok"); }],
    ["locked", function (v) { return word(v ? "locked" : "unlocked"); }],
    ["playing", function (v) { return v ? word("playing") : ""; }],
    ["title", function (v, all) { return all.playing ? v : ""; }],
    ["text", function (v) { return v; }]
  ];
  function valueText(id) {
    var all = values[id];
    if (!all) return "";
    return VALUE_TEXTS.map(function (e) { return all[e[0]] === undefined ? "" : e[1](all[e[0]], all); }).filter(Boolean).slice(0, 3).join(" · ");
  }
  function identify(id) {
    clearTimeout(toastTimer);
    root.find(".ho-toasts").empty();
    var tileBox = $(tileOf(id)).addClass("show");
    setTimeout(function () { tileBox.removeClass("show"); loadValues(true); }, 6000);
    api.apply({ identify: id }, function (answer) {
      if (answer.error) { tileBox.removeClass("show"); toast(answer.error, true); }
      else toast(t("showing", { d: named([id]) }), true);
    });
  }

  // --- actions ---------------------------------------------------------------

  function assign(room, list) {
    list = list || pickedIds();
    // devices which are only in this room already stay
    var there = {};
    allDevices().forEach(function (d) { if (d.inRooms && d.inRooms.length === 1 && d.inRooms[0] === room) there[d.id] = true; });
    list = list.filter(function (id) { return !there[id]; });
    if (!list.length) { clearPicked(); return; }
    run([{ op: "move", devices: list, room: room }], room ? t("moved", { d: named(list), r: room }) : t("movedOut", { d: named(list) }));
  }
  function clearPicked() {
    S.picked = {}; S.typed = ""; S.edit = "";
    if (fresh) receive(fresh); else render();
  }
  function open(view, room) {
    S.view = view; S.room = room || ""; S.kind = ""; S.find = ""; S.last = "";
    root.find(".ho-find").val("");
    clearPicked();
    loadValues();
    // the start of the list, when the page is scrolled further down
    var top = root[0].getBoundingClientRect().top;
    if (top < 0) window.scrollBy(0, top - 8);
  }
  function suggested() {
    return data.unassigned.filter(function (d) { return d.suggestion && !S.wrong[d.id]; });
  }
  function acceptAll() {
    var rooms = {}, list = suggested();
    list.forEach(function (d) { (rooms[d.suggestion] = rooms[d.suggestion] || []).push(d.id); });
    run(Object.keys(rooms).map(function (r) { return { op: "move", devices: rooms[r], room: r }; }), t("accepted", { d: count(list.length) }));
  }
  function saveName(name) {
    name = String(name || "").trim();
    if (!name) { ACTIONS.cancelName(); return; }
    if (/[,;|"\\]/.test(name) || name.length > 40) { root.find(".ho-name").addClass("bad"); return; }
    if (S.edit === "rename") {
      var from = S.room;
      if (name === from) { ACTIONS.cancelName(); return; }
      S.room = name;
      run([{ op: "rename", from: from, to: name }], t("moved", { d: from, r: name }));
    } else if (pickedIds().length) {
      assign(name);
    } else {
      run([{ op: "kind", room: name, kind: "real" }], "+ " + name);
    }
  }

  // --- page ------------------------------------------------------------------

  function css() {
    $("#fhempyRoomsCss").remove();
    $("head").append('<style id="fhempyRoomsCss">' +
      "#fhempyRooms{--c-bg:var(--md-low,#F4F5F7);--c-card:var(--surface,#fff);--c-line:var(--md-outline-variant,#DFE2E8);--c-tx:var(--md-on-surface,#1C2128);--c-mu:var(--md-on-surface-variant,#5F6773);" +
      "--c-ac:var(--md-primary,#2F6FB3);--c-onac:var(--md-on-primary,#fff);--c-soft:var(--md-secondary-container,#DCE9F7);--c-onsoft:var(--md-on-secondary-container,#143A61);" +
      "--c-inv:var(--md-on-surface,#1C2128);--c-oninv:var(--md-surface,#fff);" +
      "font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--c-tx);background:var(--c-bg);border-radius:16px;padding:18px;margin:0 0 16px;max-width:1500px;text-align:left;font-size:var(--fs-m,14px);line-height:1.35}" +
      ".fhth-modpage:has(#fhempyRooms){overflow:visible;background:transparent;padding:0;box-shadow:none}html.fhth #fhempyRooms{background:transparent;padding:0;max-width:none}" +
      "#fhempyRooms *{box-sizing:border-box}#fhempyRooms button,#fhempyRooms input{font-family:inherit;font-size:var(--fs-m,14px);color:inherit;margin:0;box-shadow:none;text-shadow:none}" +
      "#fhempyRooms button{cursor:pointer;touch-action:manipulation}#fhempyRooms :focus-visible{outline:2px solid var(--c-ac);outline-offset:1px}" +
      ".ho-h{display:flex;align-items:center;gap:6px 14px;flex-wrap:wrap;min-height:34px}.ho-h h2{margin:0;font-size:var(--fs-xl,22px);font-weight:600;color:var(--c-tx)}.ho-sum{color:var(--c-mu)}#fhempyRooms .ho-h .ho-b,#fhempyRooms .ho-sec .ho-b,#fhempyRooms .ho-kinds .ho-link{margin-left:auto}" +
      ".ho-prog{height:6px;border-radius:3px;background:var(--c-line);margin:8px 0 14px;overflow:hidden}.ho-prog i{display:block;height:100%;background:var(--c-ac);border-radius:3px;transition:width .3s}" +
      ".ho-cols{display:grid;grid-template-columns:minmax(0,1fr) 330px;gap:18px;align-items:start}" +
      "#fhempyRooms .ho-b{height:34px;padding:0 14px;border-radius:17px;border:1px solid var(--c-line);background:var(--c-card);font-weight:600;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}#fhempyRooms .ho-b:hover{border-color:var(--c-ac)}" +
      "#fhempyRooms .ho-b.p{background:var(--c-ac);border-color:var(--c-ac);color:var(--c-onac)}#fhempyRooms .ho-b:disabled{opacity:.4;cursor:default}" +
      ".ho-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}" +
      "#fhempyRooms .ho-find{flex:1 1 190px;min-width:0;height:36px;border-radius:18px;border:1px solid var(--c-line);background:var(--c-card);padding:0 14px}" +
      ".ho-tabs{display:flex;gap:2px;background:var(--c-card);border:1px solid var(--c-line);border-radius:18px;padding:2px;max-width:100%;overflow-x:auto}" +
      "#fhempyRooms .ho-tab{height:30px;border:0;border-radius:15px;background:transparent;padding:0 12px;white-space:nowrap;color:var(--c-mu);font-weight:600}#fhempyRooms .ho-tab.on{background:var(--c-soft);color:var(--c-onsoft)}" +
      ".ho-kinds{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px;align-items:center}#fhempyRooms .ho-kind{height:28px;padding:0 10px;border-radius:8px;border:1px solid var(--c-line);background:transparent;color:var(--c-mu);white-space:nowrap}" +
      "#fhempyRooms .ho-kind.on{background:var(--c-soft);border-color:transparent;color:var(--c-onsoft)}#fhempyRooms .ho-link{border:0;background:transparent;color:var(--c-ac);font-weight:600;padding:4px 6px;height:28px}" +
      ".ho-sec{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:16px 0 8px;font-weight:600}.ho-sec:first-child{margin-top:0}.ho-sec span{color:var(--c-mu);font-weight:400}" +
      ".ho-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(225px,1fr));gap:6px}" +
      ".ho-dev{position:relative;display:flex;align-items:center;gap:9px;min-height:46px;padding:5px 10px;border-radius:10px;border:1px solid var(--c-line);background:var(--c-card);cursor:pointer;user-select:none;-webkit-user-select:none;min-width:0}" +
      ".ho-dev:hover{border-color:var(--c-ac)}.ho-dev.sel{background:var(--c-soft);color:var(--c-onsoft);border-color:var(--c-ac);box-shadow:inset 0 0 0 1px var(--c-ac)}" +
      ".ho-ic{flex:0 0 22px;text-align:center;font-size:var(--fs-l,16px)}.ho-dev.sel .ho-ic{font-size:0}.ho-dev.sel .ho-ic::before{content:'✓';display:inline-block;width:20px;height:20px;border-radius:10px;background:var(--c-ac);color:var(--c-onac);font-size:13px;line-height:20px;font-weight:700}" +
      ".ho-tx{flex:1;min-width:0}.ho-tx b,.ho-tx i{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ho-tx b{font-weight:600}.ho-tx i{font-style:normal;font-size:var(--fs-s,12px);color:var(--c-mu)}" +
      ".ho-val{color:var(--c-tx);font-weight:600}.ho-val:not(:empty)::after{content:' · ';font-weight:400}.ho-dev.show{animation:hoShow .6s ease-in-out infinite alternate}@keyframes hoShow{to{background:var(--c-soft);border-color:var(--c-ac)}}" +
      "#fhempyRooms .ho-x+.ho-x{margin-left:-6px}#fhempyRooms .ho-x{flex:0 0 28px;height:28px;border:0;border-radius:14px;background:transparent;color:var(--c-mu);padding:0}#fhempyRooms .ho-x:hover{background:var(--c-line)}" +
      ".ho-sug{display:grid;grid-template-columns:190px minmax(0,1fr);gap:8px;padding:6px 0;border-top:1px solid var(--c-line);align-items:start}#fhempyRooms .ho-sug>.ho-b{width:100%;height:46px;border-radius:10px;color:var(--c-ac)}#fhempyRooms .ho-sug>.ho-b:hover{background:var(--c-soft);color:var(--c-onsoft)}" +
      ".ho-ask{border-radius:12px;background:var(--c-card);border:1px solid var(--c-line);border-left:4px solid var(--on,#E09A1A);padding:10px 12px;margin-bottom:14px}.ho-ask>b{display:block;margin-bottom:4px}.ho-q{display:flex;align-items:center;gap:8px;padding:4px 0}#fhempyRooms .ho-ask .ho-link{padding-left:0}" +
      ".ho-side{position:sticky;top:12px;background:var(--c-card);border:1px solid var(--c-line);border-radius:16px;padding:12px;max-height:calc(100vh - 24px);overflow-y:auto}.ho-side.sel{border-color:var(--c-ac);box-shadow:0 0 0 3px color-mix(in srgb,var(--c-ac) 20%,transparent)}" +
      "html.fhth .ho-side{top:76px;max-height:calc(100vh - 92px)}" +
      ".ho-st{display:flex;align-items:center;gap:8px;min-height:30px;margin-bottom:8px;font-weight:600}.ho-st span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ho-rooms{display:grid;grid-template-columns:1fr 1fr;gap:6px}#fhempyRooms .ho-room{display:flex;align-items:center;gap:6px;height:38px;min-width:0;padding:0 10px;border-radius:10px;border:1px solid var(--c-line);background:transparent;text-align:left}" +
      ".ho-room span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}.ho-room i{font-style:normal;color:var(--c-mu);font-size:var(--fs-s,12px)}" +
      "#fhempyRooms .ho-room:hover,#fhempyRooms .ho-room.over,#fhempyRooms .ho-room.hit{border-color:var(--c-ac);background:var(--c-soft);color:var(--c-onsoft)}#fhempyRooms .ho-room.on{background:var(--c-soft);color:var(--c-onsoft);border-color:transparent}#fhempyRooms .ho-room.dim{opacity:.35}.ho-side.sel .ho-room{border-color:color-mix(in srgb,var(--c-ac) 45%,var(--c-line))}" +
      ".ho-acts{display:grid;gap:6px;margin-top:8px}.ho-acts .ho-b{width:100%}#fhempyRooms .ho-acts .ho-b{border-style:dashed}.ho-key{color:var(--c-mu);font-size:var(--fs-s,12px);margin-top:10px}" +
      ".ho-edit{display:flex;gap:6px;margin-top:8px}#fhempyRooms .ho-name{flex:1;min-width:0;height:34px;border-radius:10px;border:1px solid var(--c-ac);background:var(--c-card);padding:0 10px}#fhempyRooms .ho-name.bad{border-color:#C62828}" +
      ".ho-tech{margin-top:22px;border-top:1px solid var(--c-line);padding-top:12px}.ho-tech summary{cursor:pointer;font-weight:600}.ho-tech summary span{color:var(--c-mu);font-weight:400}.ho-tech p{color:var(--c-mu);max-width:760px;margin:8px 0}" +
      ".ho-tech .ho-dev{cursor:default}.ho-empty{color:var(--c-mu);padding:18px 4px}.ho-err{background:#FDECEC;color:#8A1F1F;border-radius:10px;padding:8px 12px;margin:0 0 10px}" +
      ".ho-toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:40;display:flex;align-items:center;gap:14px;max-width:calc(100vw - 24px);background:var(--c-inv);color:var(--c-oninv);border-radius:12px;padding:10px 16px;box-shadow:0 4px 16px rgba(0,0,0,.3)}.ho-toast span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ho-toast[role=alertdialog] span{white-space:normal}" +
      "#fhempyRooms .ho-toast button{border:0;background:transparent;color:inherit;font-weight:700;text-decoration:underline;padding:4px}" +
      ".ho-drag{position:absolute;top:-200px;left:0;background:var(--md-primary,#2F6FB3);color:var(--md-on-primary,#fff);border-radius:12px;padding:8px 14px;font:600 14px sans-serif}" +
      "@media (max-width:800px){#fhempyRooms{border-radius:0;padding:12px}.ho-cols{display:flex;flex-direction:column;align-items:stretch;gap:12px}.ho-grid,.ho-sug{grid-template-columns:minmax(0,1fr)}#fhempyRooms .ho-sug>.ho-b{height:38px}.ho-key{display:none}" +
      // nothing chosen: the rooms are one line above the list. Chosen: a sheet at the bottom
      "html .ho-side,html.fhth .ho-side{order:-1;position:static;max-height:none;border:0;background:transparent;padding:0}.ho-side .ho-rooms{display:flex;overflow-x:auto;padding-bottom:4px}.ho-side .ho-room{flex:0 0 auto;max-width:200px}.ho-st{margin-bottom:4px}" +
      "html .ho-side.sel,html.fhth .ho-side.sel{position:fixed;top:auto;left:0;right:0;bottom:0;z-index:36;max-height:50vh;background:var(--c-card);border-top:1px solid var(--c-line);border-radius:20px 20px 0 0;padding:12px 12px calc(12px + env(safe-area-inset-bottom));box-shadow:0 -6px 24px rgba(0,0,0,.22)}" +
      ".ho-side.sel .ho-rooms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));overflow:visible;gap:5px}.ho-side.sel .ho-room{max-width:none}#fhempyRooms .ho-side.sel .ho-room{height:40px;padding:0 8px}.ho-side.sel .ho-room i{display:none}.ho-side.sel .ho-acts{grid-template-columns:1fr 1fr}#fhempyRooms.picking{padding-bottom:52vh}" +
      ".ho-toast{bottom:16px;width:max-content}html.fhth .ho-toast{bottom:calc(62px + env(safe-area-inset-bottom))}}" +
      "</style>");
  }

  function frame() {
    root.html('<div class="ho-top"></div><div class="ho-cols"><div class="ho-main"><div class="ho-asks"></div><div class="ho-tools"><input type="search" class="ho-find" autocomplete="off"><div class="ho-tabs"></div></div>' +
      '<div class="ho-list"></div></div><div class="ho-side"></div></div><details class="ho-tech"></details><div class="ho-toasts"></div>');
    root.find(".ho-find").attr("placeholder", t("search")).attr("aria-label", t("search"));
  }
  function button(act, text, cls, attrs) {
    return '<button type="button" class="' + (cls || "ho-b") + '" data-act="' + act + '"' + (attrs || "") + ">" + text + "</button>";
  }
  function attr(name, value) { return " data-" + name + '="' + esc(value) + '"'; }

  function head() {
    var all = allDevices().length - data.no_room.length, done = all - data.unassigned.length;
    root.find(".ho-top").html('<div class="ho-h"><h2>' + esc(t("title")) + '</h2><span class="ho-sum">' + esc(t("progress", { n: done, a: all })) +
      (queue.length ? " · " + esc(t("saving")) : "") + "</span>" +
      button("undo", "↶ " + esc(t("undo")), "ho-b", undo.length ? "" : " disabled") + "</div>" +
      '<div class="ho-prog"><i style="width:' + (all ? Math.round(done * 100 / all) : 100) + '%"></i></div>' +
      errors.map(function (e) { return '<div class="ho-err">' + esc(e) + "</div>"; }).join(""));
  }

  function tile(d, extra) {
    // the name made from the device name says nothing new
    var info = [plain(d.id) === plain(d.name) ? "" : d.id].concat(d.groups || []);
    if (S.view === "all" && d.inRooms && d.inRooms.length > 1) info = d.inRooms;
    info = info.filter(Boolean).join(" · ") || d.type;
    return '<div class="ho-dev' + (S.picked[d.id] ? " sel" : "") + '" role="checkbox" tabindex="0" aria-checked="' + !!S.picked[d.id] + '" draggable="true"' + attr("dev", d.id) +
      ' title="' + esc(d.name + "\n" + d.id + " · " + d.type + ((d.groups || []).length ? "\n" + d.groups.join(", ") : "") + (extra ? "\n→ " + d.suggestion + ": " + t(d.why, null, "why") : "")) + '">' +
      '<span class="ho-ic">' + (ICON[d.kind] || "▫️") + '</span><span class="ho-tx"><b>' + esc(d.name) + '</b><i><span class="ho-val">' + esc(valueText(d.id)) + "</span>" + esc(info) + "</i></span>" +
      (d.identify ? button("identify", "🔦", "ho-x", attr("id", d.id) + attr("how", d.identify) + ' title="' + esc(t("identify")) + '" aria-label="' + esc(t("identify")) + '"') : "") + (extra || "") + "</div>";
  }
  function grid(list) { return '<div class="ho-grid">' + list.map(function (d) { return tile(d); }).join("") + "</div>"; }
  function section(title, n, right) { return '<div class="ho-sec">' + esc(title) + " <span>" + n + "</span>" + (right || "") + "</div>"; }

  function inView() {
    if (S.view === "open") return data.unassigned;
    if (S.view === "none") return data.no_room;
    if (S.view === "room") return roomOf(S.room).devices;
    return allDevices();
  }
  function matches(d) {
    var text = lower([d.name, d.id, d.type, (d.groups || []).join(" "), (d.inRooms || []).join(" ")].join(" "));
    return lower(S.find).split(/\s+/).every(function (w) { return text.indexOf(w) >= 0; });
  }
  function kindOf(d) { return KINDS[d.kind] || "other"; }

  function tabs() {
    var list = [["open", t("without"), data.unassigned.length], ["all", t("all"), allDevices().length]];
    if (data.no_room.length || S.view === "none") list.push(["none", t("noRoom"), data.no_room.length]);
    root.find(".ho-tabs").html(list.map(function (v) {
      return button("view", esc(v[1]) + " " + v[2], "ho-tab" + (S.view === v[0] ? " on" : ""), attr("view", v[0]));
    }).join(""));
  }

  function list() {
    var found = inView().filter(matches), h = "", kinds = {};
    if (S.view === "room") {
      var room = roomOf(S.room);
      h += '<div class="ho-sec">' + esc(room.name) + " <span>" + esc(count(room.devices.length)) + "</span></div>";
      h += S.edit === "rename" ? editor(room.name) : '<div class="ho-tools">' + button("rename", esc(t("rename"))) +
        (room.devices.length || room.reason !== "user" ? button("kind", esc(t("isGroup")), "ho-b", attr("kind", "technical") + attr("room", room.name))
          : button("kind", esc(t("remove")), "ho-b", attr("kind", "auto") + attr("room", room.name))) + "</div>";
    }
    found.forEach(function (d) { kinds[kindOf(d)] = (kinds[kindOf(d)] || 0) + 1; });
    if (S.kind && !kinds[S.kind]) S.kind = "";
    if (S.kind) found = found.filter(function (d) { return kindOf(d) === S.kind; });
    var order = KIND_ORDER.filter(function (k) { return kinds[k]; });
    if (found.length) {
      h += '<div class="ho-kinds">' + (order.length > 1 ? order.map(function (k) {
        return button("filter", esc(t(k, null, "kinds")) + " " + kinds[k], "ho-kind" + (S.kind === k ? " on" : ""), attr("kind", k));
      }).join("") : "") + (found.length < 2 && !pickedIds().length ? "" : button(pickedIds().length ? "clear" : "all", esc(pickedIds().length ? t("deselect") : t("selectAll", { n: found.length })), "ho-link")) + "</div>";
    }
    if (S.view === "open") h += openList(found);
    else if (S.view === "all") h += roomList(found);
    else h += grid(found);
    if (!found.length) {
      var key = S.find ? "nothing" : { open: "done", room: "empty" }[S.view] || "nothing";
      h += '<div class="ho-empty">' + esc(t(key)) + "</div>";
    }
    root.find(".ho-list").html(h);
  }
  function openList(found) {
    var groups = {}, h = "", rest = [], n = 0;
    found.forEach(function (d) {
      if (d.suggestion && !S.wrong[d.id]) { (groups[d.suggestion] = groups[d.suggestion] || []).push(d); n++; } else rest.push(d);
    });
    if (n) {
      var filtered = S.find || S.kind;
      h += section(t("suggestions"), n, filtered ? "" : button("accept", esc(t("accept", { n: n })), "ho-b p"));
      Object.keys(groups).sort(function (a, b) { return lower(a) < lower(b) ? -1 : 1; }).forEach(function (r) {
        var devs = groups[r];
        h += '<div class="ho-sug">' + button("take", esc(t("toRoom", { r: r })) + " ✓", "ho-b", attr("room", r) + attr("devs", JSON.stringify(ids(devs)))) +
          '<div class="ho-grid">' + devs.map(function (d) {
            return tile(d, button("wrong", "✕", "ho-x", attr("id", d.id) + ' title="' + esc(t("wrong")) + '" aria-label="' + esc(t("wrong")) + '"'));
          }).join("") + "</div></div>";
      });
      if (rest.length) h += section(t("rest"), rest.length);
    }
    return h + (rest.length ? grid(rest) : "");
  }
  function roomList(found) {
    var h = "", inRoom = {}, open = [];
    found.forEach(function (d) {
      if (d.inRooms) (inRoom[d.inRooms[0]] = inRoom[d.inRooms[0]] || []).push(d); else open.push(d);
    });
    if (open.length) h += section(t("without"), open.length) + grid(open);
    data.rooms.forEach(function (r) {
      if (inRoom[r.name]) h += section(r.name, inRoom[r.name].length) + grid(inRoom[r.name]);
    });
    return h;
  }

  function editor(value) {
    return '<div class="ho-edit"><input type="text" class="ho-name" maxlength="40" value="' + esc(value) + '" placeholder="' + esc(t("newName")) + '" aria-label="' + esc(t("newName")) + '">' +
      button("saveName", esc(t("ok")), "ho-b p") + button("cancelName", "✕", "ho-b", ' aria-label="' + esc(t("cancel")) + '"') + "</div>";
  }
  function hits() {
    if (!S.typed) return [];
    return data.rooms.filter(function (r) { return lower(r.name).indexOf(S.typed) === 0; });
  }
  function side() {
    var picked = pickedIds(), n = picked.length, hit = hits();
    var inRoom = n && allDevices().some(function (d) { return S.picked[d.id] && d.inRooms; });
    var noRoom = n && data.no_room.some(function (d) { return S.picked[d.id]; });
    var h = '<div class="ho-st"><span>' + esc(!n ? t("rooms") + " (" + data.rooms.length + ")" : n === 1 ? t("chosen1", { d: named(picked) }) : t("chosen", { n: n })) + "</span>" +
      (n ? button("clear", "✕", "ho-x", ' title="' + esc(t("deselect")) + '" aria-label="' + esc(t("deselect")) + '"') : "") + "</div>";
    h += '<div class="ho-rooms">' + data.rooms.map(function (r) {
      var cls = "ho-room" + (S.view === "room" && S.room === r.name && !n ? " on" : "") + (S.typed ? (r === hit[0] ? " hit" : hit.indexOf(r) < 0 ? " dim" : "") : "");
      return button("room", "<span>" + esc(r.name) + "</span><i>" + r.devices.length + "</i>", cls, attr("room", r.name) + ' title="' + esc(r.name) + '"');
    }).join("") + "</div>";
    h += S.edit === "new" ? editor("") : "";
    h += '<div class="ho-acts">' + (S.edit === "new" ? "" : button("new", "+ " + esc(t("newRoom")))) +
      (inRoom ? button("takeOut", esc(t("takeOut"))) : "") +
      (n ? button("needs", esc(t(noRoom ? "needsRoom" : "noRoom")), "ho-b", attr("needed", noRoom ? 1 : "")) : "") + "</div>";
    if (n) h += '<div class="ho-key">' + esc(t("keys")) + "</div>";
    else if (data.unassigned.length) h += '<div class="ho-key">' + esc(t("help")) + "</div>";
    var box = root.find(".ho-side"), top = box.scrollTop(), across = box.find(".ho-rooms").scrollLeft();
    box.toggleClass("sel", n > 0).html(h).scrollTop(top).find(".ho-rooms").scrollLeft(across);
    root.toggleClass("picking", n > 0);
  }

  // rooms and groups fhempy isn't sure about
  function asks() {
    var list = data.rooms.concat(data.technical).filter(function (r) { return !r.sure; });
    var shown = S.questions ? list : list.slice(0, MAX_QUESTIONS);
    root.find(".ho-asks").html(!list.length || S.view !== "open" ? "" : '<div class="ho-ask"><b>' + esc(t("ask")) + "</b>" + shown.map(function (r) {
      var examples = r.devices ? r.devices.map(function (d) { return d.name; }) : r.examples;
      return '<div class="ho-q"><span class="ho-tx"><b>' + esc(r.name) + "</b><i>" + esc(count(r.devices ? r.devices.length : r.count) + (examples.length ? ": " + examples.slice(0, 4).join(", ") : "")) + "</i></span>" +
        button("kind", esc(t("yes")), "ho-b", attr("kind", "real") + attr("room", r.name)) + button("kind", esc(t("no")), "ho-b", attr("kind", "technical") + attr("room", r.name)) + "</div>";
    }).join("") + (list.length > shown.length ? button("questions", esc(t("more", { n: list.length - shown.length })), "ho-link") : "") + "</div>");
  }
  function groups() {
    root.find(".ho-tech").prop("open", S.groups).html("<summary>" + esc(t("groups")) + " <span>" + data.technical.length + "</span></summary><p>" + esc(t("groupsHelp")) + '</p><div class="ho-grid">' +
      data.technical.map(function (g) {
        return '<div class="ho-dev" title="' + esc((g.examples || []).join(", ")) + '"><span class="ho-tx"><b>' + esc(g.name) + "</b><i>" + esc(count(g.count) + " · " + t(g.reason, null, "reasons")) + "</i></span>" +
          button("kind", esc(t("isRoom")), "ho-link", attr("kind", "real") + attr("room", g.name)) + "</div>";
      }).join("") + "</div>");
  }

  // a device in view stays where it is while the list around it changes
  function anchor() {
    var found = null;
    root.find(".ho-list .ho-dev").each(function () {
      var box = this.getBoundingClientRect();
      if (box.top >= 0 && box.top < window.innerHeight && !$(this).closest(".ho-sug").length) { found = { id: $(this).attr("data-dev"), top: box.top }; return false; }
    });
    return found;
  }
  function render() {
    var scrolled = root[0].getBoundingClientRect().top < 0, keep = scrolled ? anchor() : null;
    head(); asks(); tabs(); list(); side(); groups();
    if (keep) {
      var now = tileOf(keep.id);
      if (now && !$(now).closest(".ho-sug").length) window.scrollBy(0, now.getBoundingClientRect().top - keep.top);
    }
  }
  function tileOf(id) {
    return root.find(".ho-list .ho-dev").filter(function () { return $(this).attr("data-dev") === id; })[0];
  }
  // only the marks change, the tiles stay the same elements (drag, focus)
  function picksChanged() {
    if (!pickedIds().length && fresh) { receive(fresh); return; }
    root.find(".ho-list .ho-dev").each(function () {
      var on = !!S.picked[$(this).attr("data-dev")];
      $(this).toggleClass("sel", on).attr("aria-checked", on);
    });
    var n = pickedIds().length;
    root.find(".ho-kinds .ho-link").attr("data-act", n ? "clear" : "all").text(n ? t("deselect") : t("selectAll", { n: root.find(".ho-list .ho-dev").length }));
    root.find(".ho-toasts").empty();
    side();
  }
  function toast(text, noUndo) {
    clearTimeout(toastTimer);
    root.find(".ho-toasts").html('<div class="ho-toast" role="status"><span>' + esc(text) + "</span>" + (noUndo ? "" : button("undo", esc(t("undo")), "")) + "</div>");
    toastTimer = setTimeout(function () { root.find(".ho-toasts").empty(); }, TOAST_TIME);
  }

  // --- events ----------------------------------------------------------------

  function pick(id, range) {
    if (range && S.last) {
      var shown = root.find(".ho-list .ho-dev").map(function () { return $(this).attr("data-dev"); }).get();
      var a = shown.indexOf(S.last), b = shown.indexOf(id);
      if (a >= 0 && b >= 0) shown.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(function (x) { S.picked[x] = true; });
    } else if (S.picked[id]) delete S.picked[id];
    else S.picked[id] = true;
    S.last = id; S.typed = "";
    picksChanged();
    loadValues();
    // on a phone the sheet with the rooms must not cover the device
    var box = tileOf(id), sheet = root.find(".ho-side.sel")[0];
    if (box && sheet && getComputedStyle(sheet).position === "fixed") {
      var hidden = box.getBoundingClientRect().bottom + 8 - sheet.getBoundingClientRect().top;
      if (hidden > 0) window.scrollBy({ top: hidden, behavior: "smooth" });
    }
  }

  var ACTIONS = {
    undo: takeBack,
    clear: clearPicked,
    accept: acceptAll,
    take: function (b) { assign(b.attr("data-room"), JSON.parse(b.attr("data-devs"))); },
    identify: function (b) {
      var id = b.attr("data-id");
      if (b.attr("data-how") !== "ask") { identify(id); return; }
      clearTimeout(toastTimer);
      root.find(".ho-toasts").html('<div class="ho-toast" role="alertdialog"><span>' + esc(t("askSwitch", { d: named([id]) })) + "</span>" +
        button("switch", esc(t("doSwitch")), "", attr("id", id)) + button("noSwitch", esc(t("cancel")), "") + "</div>");
    },
    switch: function (b) { identify(b.attr("data-id")); },
    noSwitch: function () { root.find(".ho-toasts").empty(); },
    wrong: function (b) { S.wrong[b.attr("data-id")] = true; render(); },
    view: function (b) { open(b.attr("data-view")); },
    filter: function (b) { S.kind = S.kind === b.attr("data-kind") ? "" : b.attr("data-kind"); S.last = ""; render(); },
    all: function () { root.find(".ho-list .ho-dev").each(function () { S.picked[$(this).attr("data-dev")] = true; }); picksChanged(); },
    room: function (b) { if (pickedIds().length) assign(b.attr("data-room")); else open("room", b.attr("data-room")); },
    kind: function (b) {
      var room = b.attr("data-room"), kind = b.attr("data-kind");
      run([{ op: "kind", room: room, kind: kind }], room + ": " + t({ real: "isRoom", technical: "isGroup", auto: "remove" }[kind]));
    },
    questions: function () { S.questions = true; asks(); },
    rename: function () { S.edit = "rename"; list(); side(); root.find(".ho-name").trigger("focus").trigger("select"); },
    new: function () { S.edit = "new"; side(); root.find(".ho-name").trigger("focus"); },
    saveName: function () { saveName(root.find(".ho-name").val()); },
    cancelName: function () { S.edit = ""; if (fresh) receive(fresh); else render(); },
    takeOut: function () { assign(""); },
    needs: function (b) {
      var needed = !!b.attr("data-needed"), list = pickedIds();
      var ops = [{ op: "needs_room", devices: list, needed: needed }];
      // out of its rooms first, otherwise it still is in one
      if (!needed && allDevices().some(function (d) { return S.picked[d.id] && d.inRooms; })) ops.unshift({ op: "move", devices: list, room: "" });
      run(ops, t(needed ? "markedYes" : "markedNo", { d: named(list) }));
    }
  };

  function keys(e) {
    if (!document.contains(root[0])) { $(document).off(".fhempyRooms"); document.removeEventListener("keydown", keys, true); return; }
    if (!data || !root.is(":visible") || $(e.target).is("input,textarea,select,[contenteditable]")) return;
    var used = true, picking = pickedIds().length > 0, mod = e.ctrlKey || e.metaKey;
    if (mod && !e.shiftKey && lower(e.key) === "z" && undo.length) takeBack();
    else if (mod && lower(e.key) === "a" && picking) ACTIONS.all();
    else if (mod || e.altKey) used = false;
    else if (e.key === " " && $(e.target).is(".ho-dev[data-dev]")) pick($(e.target).attr("data-dev"), e.shiftKey);
    else if (!picking) used = false;
    else if (e.key === "Escape") { if (S.typed) { S.typed = ""; side(); } else clearPicked(); }
    else if (e.key === "Enter" && hits().length) assign(hits()[0].name);
    else if (e.key === "Backspace" && S.typed) { S.typed = S.typed.slice(0, -1); side(); }
    else if (e.key.length === 1 && e.key !== " ") {
      var before = S.typed;
      S.typed += lower(e.key);
      // no room starts like this: the letter begins a new search
      if (!hits().length) { S.typed = lower(e.key); if (!hits().length) S.typed = before; }
      side();
    } else used = false;
    if (used) { e.preventDefault(); e.stopPropagation(); }
  }

  function bind() {
    root.off();
    root.on("click", "button[data-act]", function (e) {
      e.preventDefault(); e.stopPropagation();
      ACTIONS[$(this).attr("data-act")]($(this));
    });
    root.on("click", ".ho-dev[data-dev]", function (e) { pick($(this).attr("data-dev"), e.shiftKey); });
    root.on("input", ".ho-find", function () { S.find = $(this).val().trim(); S.last = ""; list(); });
    root.on("keydown", ".ho-find", function (e) {
      if (e.key === "Enter") { e.preventDefault(); ACTIONS.all(); this.blur(); }
      if (e.key === "Escape" && S.find) { S.find = ""; $(this).val(""); list(); }
    });
    root.on("keydown", ".ho-name", function (e) {
      if (e.key === "Enter") { e.preventDefault(); saveName($(this).val()); }
      if (e.key === "Escape") { e.stopPropagation(); ACTIONS.cancelName(); }
    });
    // "toggle" doesn't bubble
    root.find(".ho-tech")[0].addEventListener("toggle", function () { S.groups = this.open; });
    root.on("dragstart", ".ho-dev[data-dev]", function (e) {
      var id = $(this).attr("data-dev"), transfer = e.originalEvent.dataTransfer;
      if (!S.picked[id]) { S.picked = {}; S.picked[id] = true; S.last = id; }
      var ghost = $('<div class="ho-drag">').text(named(pickedIds())).appendTo("body");
      transfer.setData("text/plain", id);
      transfer.effectAllowed = "move";
      transfer.setDragImage(ghost[0], 12, 12);
      // Chrome stops the drag when the page changes in dragstart
      setTimeout(function () { ghost.remove(); picksChanged(); }, 0);
    });
    root.on("dragover", ".ho-room", function (e) { e.preventDefault(); $(this).addClass("over"); });
    root.on("dragleave", ".ho-room", function () { $(this).removeClass("over"); });
    root.on("drop", ".ho-room", function (e) { e.preventDefault(); if (pickedIds().length) assign($(this).attr("data-room")); });
    document.addEventListener("keydown", keys, true);
    $(document).off(".fhempyRooms").on("visibilitychange.fhempyRooms", function () { if (document.contains(root[0])) loadValues(); });
  }

  css();
  root.html('<div class="ho-empty">' + esc(t("loading")) + "</div>");
  api.call("get " + device + " overview", function (answer) {
    if (answer.lang) api.lang = answer.lang;
    if (answer.rooms && answer.no_room) { frame(); bind(); }
    receive(answer);
    if (data) loadValues(true);
  });
}
