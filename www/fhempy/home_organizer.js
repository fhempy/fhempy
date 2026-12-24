/* Rooms (fhempy home_organizer): rooms of the home, technical groups and
   devices without room on one page. Devices are dragged into rooms (or
   tapped and then the room is tapped), their technical rooms stay. */
/* global FW_cmd, FW_root, $ */
function fhempyRooms(device) {
  "use strict";
  var T = {
    DE: {
      title: "Räume einrichten", intro: "FHEM nutzt das Attribut room für zwei Dinge: echte Räume im Haus und technische Gruppen wie Zigbee oder Logs. Hier ist beides getrennt. Technische Gruppen bleiben erhalten, das Dashboard zeigt nur die echten Räume.",
      rooms: "Räume im Haus", groups: "Technische Gruppen", unassigned: "Geräte ohne Raum",
      none: "Alle Geräte haben einen Raum. 🎉", accept: "Alle Vorschläge übernehmen", newRoom: "Neuer Raum",
      newRoomName: "Name des neuen Raums", isGroup: "Kein Raum", isGroupHelp: "Ist kein Raum, sondern eine technische Gruppe", isRoom: "Ist ein Raum", remove: "Leeren Raum entfernen", rename: "Umbenennen",
      renameTo: "Neuer Name für {r}", empty: "Geräte hierher ziehen", devices: "{n} Geräte", device: "1 Gerät", check: "bitte prüfen",
      drop: "Ziehen oder antippen, dann Raum antippen", chosen: "{d} gewählt: jetzt den Raum antippen", cancel: "Abbrechen",
      to: "nach", other: "Raum wählen …", noRoom: "aus dem Raum nehmen", also: "auch in",
      reasons: { user: "von dir festgelegt", system: "von FHEM", module: "Name eines Modultyps", name: "am Namen erkannt",
        logic: "nur Logik und Gateways", overlap: "die Geräte sind auch in echten Räumen", guess: "vermutet" },
      why: { sibling: "wie das Gerät daneben", name: "am Namen erkannt" },
      summary: "{r} Räume · {g} technische Gruppen · {u} Geräte ohne Raum", loading: "Lädt …"
    },
    EN: {
      title: "Set up rooms", intro: "FHEM uses the attribute room for two things: rooms of the home and technical groups like Zigbee or Logs. This page keeps them apart. Technical groups stay, the dashboard only shows the rooms of the home.",
      rooms: "Rooms of the home", groups: "Technical groups", unassigned: "Devices without room",
      none: "Every device has a room. 🎉", accept: "Accept all suggestions", newRoom: "New room",
      newRoomName: "Name of the new room", isGroup: "Not a room", isGroupHelp: "Is no room but a technical group", isRoom: "Is a room", remove: "Remove empty room", rename: "Rename",
      renameTo: "New name for {r}", empty: "Drag devices here", devices: "{n} devices", device: "1 device", check: "please check",
      drop: "Drag, or tap and then tap the room", chosen: "{d} chosen: now tap the room", cancel: "Cancel",
      to: "to", other: "Choose room …", noRoom: "take out of the room", also: "also in",
      reasons: { user: "set by you", system: "by FHEM", module: "name of a module type", name: "recognized by the name",
        logic: "only logic and gateways", overlap: "its devices are in real rooms too", guess: "guessed" },
      why: { sibling: "like the device next to it", name: "recognized by the name" },
      summary: "{r} rooms · {g} technical groups · {u} devices without room", loading: "Loading …"
    }
  };
  var ICON = { light: "💡", dimmer: "💡", blind: "🪟", thermostat: "🌡️", switch: "🔌", outlet: "🔌", contact: "🚪", motion: "🏃",
    temperature: "🌡️", humidity: "💧", media: "🎵", lock: "🔒", fan: "🌀", smoke: "🔥", water: "💧", inputs: "🎛️" };
  var root = $("#fhempyRooms");
  var data = null, lang = "EN", chosen = null;

  function tr() { return T[lang] || T.EN; }
  function fmt(text, values) { return text.replace(/\{(\w)\}/g, function (m, k) { return values[k] !== undefined ? values[k] : m; }); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function b64(obj) {
    return btoa(unescape(encodeURIComponent(JSON.stringify(obj)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function call(cmd, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function (answer) {
      var parsed;
      try { parsed = JSON.parse(answer); } catch (e) { parsed = { error: answer }; }
      cb(parsed);
    });
  }
  function load() { call("get " + device + " overview", show); }
  // FHEM answers a set empty when fhempy needs longer than 50 ms, the result
  // is fetched with get reply <rid> then
  function apply(ops) {
    root.addClass("busy");
    var rid = Math.random().toString(36).slice(2);
    var tries = 0;
    function poll() {
      call("get " + device + " reply " + rid, function (res) {
        if (res.pending && ++tries < 80) { setTimeout(poll, 250); return; }
        show(res.pending ? { error: "FHEM did not answer" } : res);
      });
    }
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + device + " apply " + b64({ ops: ops, rid: rid })) + "&XHR=1", function (answer) {
      var parsed = null;
      try { parsed = JSON.parse(answer); } catch (e) { parsed = null; }
      if (parsed && parsed.rooms) {
        call("get " + device + " reply " + rid, function () { /* drop the stored copy */ });
        show(parsed);
      } else if (answer && String(answer).trim() && !parsed) {
        show({ error: String(answer) });
      } else {
        poll();
      }
    });
  }

  function css() {
    if ($("#fhempyRoomsCss").length) return;
    $("head").append('<style id="fhempyRoomsCss">' +
      "#fhempyRooms{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:#1C2128;background:#F4F5F7;border-radius:16px;padding:18px;margin:0 0 16px;max-width:1200px;text-align:left;font-size:var(--fs-m,14px)}" +
      "#fhempyRooms *{box-sizing:border-box}#fhempyRooms.busy{opacity:.7}" +
      ".ho-h{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}.ho-h h2{margin:0;font-size:var(--fs-xl,22px);color:#1C2128}.ho-sum{color:#69717D}" +
      ".ho-intro{color:#4A525E;margin:6px 0 16px;max-width:820px;line-height:1.45}" +
      ".ho-sec{font-size:var(--fs-s,12px);color:#69717D;text-transform:uppercase;letter-spacing:.07em;font-weight:var(--fw-b,700);margin:20px 0 8px;display:flex;align-items:center;gap:10px}" +
      ".ho-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}" +
      ".ho-room{background:#fff;border:1px solid #E3E6EB;border-radius:14px;padding:12px;min-height:96px;transition:border-color .15s,box-shadow .15s}" +
      ".ho-room.over,.ho-room.target{border-color:#3D7FC4;box-shadow:0 0 0 3px rgba(61,127,196,.18)}.ho-room.target{cursor:pointer}" +
      ".ho-rt{display:flex;align-items:center;gap:6px;margin-bottom:8px}.ho-rt b{flex:1;font-size:var(--fs-m,15px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".ho-n{color:#69717D;font-size:var(--fs-s,12px)}.ho-m{border:0;background:transparent;cursor:pointer;color:#69717D;font-size:var(--fs-l,16px);padding:2px 6px;border-radius:8px}.ho-m:hover{background:#EEF0F3}.ho-m.t{font-size:var(--fs-s,11px);font-weight:600;border:1px solid #E3E6EB;border-radius:10px;padding:2px 7px}" +
      ".ho-chips{display:flex;flex-wrap:wrap;gap:5px}.ho-chip{display:inline-flex;align-items:center;gap:5px;height:28px;padding:0 10px;border-radius:14px;background:#EEF0F3;font-size:var(--fs-m,13px);cursor:grab;user-select:none;max-width:100%}" +
      ".ho-chip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ho-chip.sel{background:#3D7FC4;color:#fff}.ho-empty{color:#9AA1AB;font-size:var(--fs-m,13px);padding:6px 0}" +
      ".ho-check{font-size:var(--fs-s,11px);background:#FFF4DF;color:#6E4300;border-radius:8px;padding:1px 6px}" +
      ".ho-groups{display:flex;flex-wrap:wrap;gap:8px}.ho-g{background:#fff;border:1px dashed #C9CED6;border-radius:12px;padding:8px 10px;display:flex;align-items:center;gap:8px;max-width:100%}" +
      ".ho-g b{font-size:var(--fs-m,13px)}.ho-g i{font-style:normal;color:#69717D;font-size:var(--fs-s,12px)}" +
      ".ho-b{height:30px;padding:0 12px;border-radius:15px;border:1px solid #E3E6EB;background:#fff;font-weight:600;font-size:var(--fs-m,13px);cursor:pointer;color:#1C2128;white-space:nowrap}" +
      ".ho-b.p{background:#3D7FC4;border-color:#3D7FC4;color:#fff}.ho-b.s{height:26px;padding:0 10px;font-size:var(--fs-s,12px)}" +
      ".ho-list{background:#fff;border:1px solid #E3E6EB;border-radius:14px;overflow:hidden}" +
      ".ho-row{display:flex;align-items:center;gap:10px;padding:8px 12px;border-top:1px solid #EEF0F3;flex-wrap:wrap}.ho-row:first-child{border-top:0}" +
      ".ho-row .ho-dn{flex:1;min-width:160px}.ho-row .ho-dn i{display:block;font-style:normal;color:#69717D;font-size:var(--fs-s,12px)}" +
      ".ho-row select{height:30px;border-radius:15px;border:1px solid #E3E6EB;padding:0 8px;background:#fff;font-size:var(--fs-m,13px);max-width:180px}" +
      ".ho-bar{position:sticky;bottom:8px;margin-top:12px;background:#1C2128;color:#fff;border-radius:12px;padding:10px 14px;display:flex;gap:10px;align-items:center}" +
      ".ho-bar span{flex:1}.ho-err{background:#FDECEC;color:#8A1F1F;border-radius:10px;padding:8px 10px;margin:8px 0}" +
      "@media (max-width:700px){#fhempyRooms{border-radius:0;padding:12px}.ho-grid{grid-template-columns:1fr 1fr}}" +
      "@media (max-width:440px){.ho-grid{grid-template-columns:1fr}}" +
      "</style>");
  }

  function chip(d) {
    return '<span class="ho-chip' + (chosen === d.id ? " sel" : "") + '" draggable="true" data-dev="' + esc(d.id) + '" title="' + esc(d.id + " · " + d.type) + '">' +
      (ICON[d.kind] || "▫️") + "<span>" + esc(d.name) + "</span></span>";
  }

  function show(answer) {
    root.removeClass("busy");
    if (answer.error || !answer.rooms) { root.html('<div class="ho-err">' + esc(answer.error || "?") + "</div>"); return; }
    data = answer;
    if (answer.lang) lang = answer.lang;
    var t = tr();
    var h = '<div class="ho-h"><h2>' + esc(t.title) + '</h2><span class="ho-sum">' +
      esc(fmt(t.summary, { r: data.rooms.length, g: data.technical.length, u: data.unassigned.length })) + "</span></div>";
    h += '<div class="ho-intro">' + esc(t.intro) + "</div>";
    (data.errors || []).forEach(function (e) { h += '<div class="ho-err">' + esc(e) + "</div>"; });

    // devices without room first: that's the work to do
    var suggested = data.unassigned.filter(function (d) { return d.suggestion; });
    h += '<div class="ho-sec">' + esc(t.unassigned) + " (" + data.unassigned.length + ")" +
      (suggested.length ? '<button type="button" class="ho-b p s" data-act="accept">' + esc(t.accept) + " (" + suggested.length + ")</button>" : "") + "</div>";
    if (!data.unassigned.length) {
      h += '<div class="ho-empty">' + esc(t.none) + "</div>";
    } else {
      h += '<div class="ho-list">' + data.unassigned.map(function (d) {
        var opts = '<option value="">' + esc(t.other) + "</option>" + data.rooms.map(function (r) {
          return '<option value="' + esc(r.name) + '">' + esc(r.name) + "</option>";
        }).join("") + '<option value="__new">+ ' + esc(t.newRoom) + "</option>";
        return '<div class="ho-row">' + chip(d) + '<div class="ho-dn"><i>' + esc(d.id) +
          (d.groups.length ? " · " + esc(t.also) + " " + esc(d.groups.join(", ")) : "") + "</i></div>" +
          (d.suggestion ? '<button type="button" class="ho-b p s" data-act="suggest" data-dev="' + esc(d.id) + '" data-room="' + esc(d.suggestion) +
            '" title="' + esc(t.why[d.why] || "") + '">' + esc(t.to) + " " + esc(d.suggestion) + " ✓</button>" : "") +
          '<select data-dev="' + esc(d.id) + '">' + opts + "</select></div>";
      }).join("") + "</div>";
    }

    h += '<div class="ho-sec">' + esc(t.rooms) + " (" + data.rooms.length + ')<button type="button" class="ho-b s" data-act="new">+ ' + esc(t.newRoom) + "</button></div>";
    h += '<div class="ho-grid">' + data.rooms.map(function (r) {
      return '<div class="ho-room" data-room="' + esc(r.name) + '"><div class="ho-rt"><b>' + esc(r.name) + "</b>" +
        (r.sure ? "" : '<span class="ho-check" title="' + esc(t.reasons[r.reason] || "") + '">' + esc(t.check) + "</span>") +
        '<span class="ho-n">' + r.devices.length + "</span>" +
        '<button type="button" class="ho-m" data-act="rename" data-room="' + esc(r.name) + '" title="' + esc(t.rename) + '">✎</button>' +
        (r.devices.length || r.reason !== "user"
          ? '<button type="button" class="ho-m t" data-act="kind" data-kind="technical" data-room="' + esc(r.name) + '" title="' + esc(t.isGroupHelp) + '">' + esc(t.isGroup) + '</button>'
          : '<button type="button" class="ho-m" data-act="kind" data-kind="auto" data-room="' + esc(r.name) + '" title="' + esc(t.remove) + '">✕</button>') + "</div>" +
        '<div class="ho-chips">' + (r.devices.length ? r.devices.map(chip).join("") : '<span class="ho-empty">' + esc(t.empty) + "</span>") + "</div></div>";
    }).join("") + "</div>";

    h += '<div class="ho-sec">' + esc(t.groups) + " (" + data.technical.length + ")</div>";
    h += '<div class="ho-groups">' + data.technical.map(function (g) {
      return '<div class="ho-g" title="' + esc(g.examples.join(", ")) + '"><div><b>' + esc(g.name) + "</b> " +
        (g.sure ? "" : '<span class="ho-check">' + esc(t.check) + "</span>") +
        "<i>" + esc(g.count === 1 ? t.device : fmt(t.devices, { n: g.count })) + " · " + esc(t.reasons[g.reason] || g.reason) + "</i></div>" +
        '<button type="button" class="ho-b s" data-act="kind" data-kind="real" data-room="' + esc(g.name) + '">' + esc(t.isRoom) + "</button></div>";
    }).join("") + "</div>";

    if (chosen) {
      h += '<div class="ho-bar"><span>' + esc(fmt(t.chosen, { d: chosen })) + '</span><button type="button" class="ho-b s" data-act="cancel">' + esc(t.cancel) + "</button></div>";
    }
    root.html(h);
    root.find(".ho-room").toggleClass("target", !!chosen);
  }

  function bind() {
    root.on("click", "button[data-act]", function (e) {
      e.preventDefault();
      var b = $(this), act = b.data("act"), room = b.attr("data-room");
      if (act === "accept") {
        apply(data.unassigned.filter(function (d) { return d.suggestion; }).map(function (d) { return { op: "move", device: d.id, room: d.suggestion }; }));
      } else if (act === "suggest") {
        apply([{ op: "move", device: b.attr("data-dev"), room: room }]);
      } else if (act === "kind") {
        apply([{ op: "kind", room: room, kind: b.data("kind") }]);
      } else if (act === "rename") {
        var name = window.prompt(fmt(tr().renameTo, { r: room }), room);
        if (name && name !== room) apply([{ op: "rename", from: room, to: name }]);
      } else if (act === "new") {
        newRoom(chosen);
      } else if (act === "cancel") {
        chosen = null; show(data);
      }
    });
    root.on("change", "select[data-dev]", function () {
      var dev = $(this).attr("data-dev"), room = $(this).val();
      if (room === "__new") { newRoom(dev); return; }
      if (room) apply([{ op: "move", device: dev, room: room }]);
    });
    root.on("click", ".ho-chip", function (e) {
      e.stopPropagation();
      var dev = $(this).attr("data-dev");
      chosen = chosen === dev ? null : dev;
      show(data);
    });
    root.on("click", ".ho-room", function (e) {
      if (!chosen || $(e.target).closest("button").length) return;
      var dev = chosen; chosen = null;
      apply([{ op: "move", device: dev, room: $(this).attr("data-room") }]);
    });
    root.on("dragstart", ".ho-chip", function (e) {
      e.originalEvent.dataTransfer.setData("text/plain", $(this).attr("data-dev"));
      e.originalEvent.dataTransfer.effectAllowed = "move";
    });
    root.on("dragover", ".ho-room", function (e) { e.preventDefault(); $(this).addClass("over"); });
    root.on("dragleave", ".ho-room", function () { $(this).removeClass("over"); });
    root.on("drop", ".ho-room", function (e) {
      e.preventDefault();
      $(this).removeClass("over");
      var dev = e.originalEvent.dataTransfer.getData("text/plain");
      if (dev) apply([{ op: "move", device: dev, room: $(this).attr("data-room") }]);
    });
  }

  function newRoom(dev) {
    var name = window.prompt(tr().newRoomName, "");
    if (!name) return;
    if (dev) { chosen = null; apply([{ op: "move", device: dev, room: name }]); return; }
    apply([{ op: "kind", room: name, kind: "real" }]);
  }

  css();
  root.html('<div class="ho-empty">' + esc(tr().loading) + "</div>");
  bind();
  load();
}
