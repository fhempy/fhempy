/*
 * fhempy autodiscovery for FHEMWEB.
 * fhempyDiscovery.popup(dev, devices): new devices were found, sent by the
 *   autodiscovery device to all open FHEMWEB pages
 * fhempyDiscovery.list(dev): all found devices (detail page button)
 * fhempyDiscovery.inline(dev, selector): found devices inside another dialog,
 *   e.g. the dialog after the fhempy installation
 * fhempyDiscovery.residents(dev): adds a resident with the phone in the
 *   network and via Bluetooth
 * fhempyDiscovery.tag(dev): adds a Bluetooth tag held next to the Raspberry Pi
 *
 * The device is created with set <dev> create <id> [name=...] [p0=...].
 * FHEM gets the reply of the set after a few ms, the device is created in the
 * background: fhempyDiscovery.finished(dev, key, {error, device}) is sent to
 * the open pages when it's done, the tile then links to the new device.
 * MQTT devices show what they can do and their current values (details of
 * the candidate): up to 4 chips on the tile, all values below "Details",
 * refreshed every 10 seconds while the dialog is open.
 * Devices of an integration of Home Assistant (ha: its name) go on with the
 * setup dialog on the page of the integration. If there is something better for
 * the same device (alternative_to) they are collapsed below.
 * The list has a search, devices in FHEM and ignored devices are collapsed
 * below the new ones. Devices deleted in FHEM are new again.
 */
(function () {
  "use strict";

  /* every popup loads this script again: an open dialog goes on with its
     devices and what the user started there */
  if (window.fhempyDiscovery && $(".fhempyDiscovery .fdResults").length) return;

  var base = (typeof FW_root !== "undefined" ? FW_root : "/fhem") + "/fhempy/";
  var dev = "";
  var devices = [];
  /* id -> state of a tile: busy, created (device name), error */
  var state = {};
  /* text of the search field */
  var filter = "";

  function esc(t) { return $("<div>").text(t === undefined || t === null ? "" : String(t)).html(); }
  var german = /^de/i.test((navigator.languages && navigator.languages[0]) || navigator.language || "");
  function tr(en, de) { return german ? de : en; }

  /* a click opens the detail page of the device */
  function deviceLink(name) {
    return '<a href="' + FW_root + "?detail=" + encodeURIComponent(name) + '">' + esc(name) + "</a>";
  }
  /* button below the done message which opens the device in FHEM */
  function openButton(name) {
    return '<div class="fdBtns"><a class="fdBtn fdOpen" href="' + FW_root + "?detail=" + encodeURIComponent(name) + '">' +
      esc(tr("Open " + name, name + " öffnen")) + " ›</a></div>";
  }
  /* the integration goes on with its setup dialog, its page exists as soon as
     fhempy loaded the module */
  function openIntegration(name, id, tries) {
    cmd("get " + name + " status", function (r) {
      if (tries && !/^\s*\{/.test(r)) setTimeout(function () { openIntegration(name, id, tries - 1); }, 500);
      else location.href = FW_root + "?detail=" + encodeURIComponent(name) + "&ha_add=" + encodeURIComponent(id);
    });
  }
  /* shows the button to the created resident or tag below the done message */
  function showCreated(d, name) {
    if (name) d.find(".fdDone").first().after(openButton(name));
  }

  /* sets which create something wait for fhempyDiscovery.finished, kept
     when the script is loaded again by a popup */
  var waiting = window.fhempyDiscoveryWaiting = window.fhempyDiscoveryWaiting || {};
  var WAIT_MS = 180000;

  /* runs the set and calls cb({error, device}) when it's done in fhempy;
     without an answer (e.g. fhempy restarted) the name is asked once */
  function runSet(command, key, cb) {
    var done = false, timer;
    function finish(res) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      if (waiting[key] === finish) delete waiting[key];
      cb(res);
    }
    waiting[key] = finish;
    timer = setTimeout(function () {
      cmd("get " + dev + " device " + arg(key), function (name) { finish({ error: "", device: (name || "").trim() }); });
    }, WAIT_MS);
    cmd(command, function (r) {
      if (r) finish({ error: r.replace(/<br>/g, "\n").replace(/<[^>]+>/g, ""), device: "" });
    });
  }

  /* FHEM command argument: quoted if needed, ; doubled for the command line */
  function arg(v) {
    v = String(v).replace(/;/g, ";;");
    return /[\s"]/.test(v) ? '"' + v.replace(/"/g, '\\"') + '"' : v;
  }

  function cmd(command, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(command) + "&XHR=1", function (r) {
      cb((r || "").replace(/[\r\n]+$/, ""));
    });
  }

  function css() {
    if ($("#fhempyDiscoveryCss").length) return;
    $("head").append('<style id="fhempyDiscoveryCss">' +
      ".fhempyDiscovery{max-height:calc(100vh - 170px)!important;overflow-y:auto;font-family:var(--font,'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif);line-height:1.35}" +
      ".fhempyDiscovery .fdIntro{margin:2px 0 12px}" +
      ".fhempyDiscovery .fdList{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px}" +
      ".fhempyDiscovery .fdTile{border:1px solid rgba(128,128,128,0.35);border-radius:12px;padding:10px;display:flex;gap:10px;align-items:flex-start}" +
      ".fhempyDiscovery .fdOff{opacity:0.55}" +
      ".fhempyDiscovery .fdLogo{flex:none;width:44px;height:44px;border-radius:10px;background:#fff;display:inline-flex;align-items:center;justify-content:center;box-shadow:0 0 0 1px rgba(128,128,128,0.25);font-size:var(--fs-xl,24px);overflow:hidden}" +
      ".fhempyDiscovery .fdLogo img{width:34px;height:34px;object-fit:contain}" +
      ".fhempyDiscovery .fdTitle{font-weight:600;overflow:hidden;text-overflow:ellipsis}" +
      ".fhempyDiscovery .fdInfo{font-size:var(--fs-s,12px);opacity:0.7}" +
      ".fhempyDiscovery .fdHint{font-size:var(--fs-s,12px);opacity:0.85;margin-top:3px}" +
      ".fhempyDiscovery .fdBtns{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap;align-items:center}" +
      ".fhempyDiscovery .fdBtn{display:inline-block;padding:3px 12px;border-radius:12px;background:#4B8BBE;color:#fff;font-size:var(--fs-m,13px);cursor:pointer;border:none;white-space:nowrap}" +
      ".fhempyDiscovery .fdBtn.fdGrey{background:rgba(128,128,128,0.35);color:inherit}" +
      ".fhempyDiscovery .fdBtn[disabled]{opacity:0.6;cursor:default}" +
      ".fhempyDiscovery input[type=text],.fhempyDiscovery input[type=password]{width:100%;margin:3px 0 0;box-sizing:border-box;padding:5px 8px;border-radius:8px;border:1px solid rgba(128,128,128,0.45);font-size:var(--fs-m,13px);background:transparent;color:inherit}" +
      ".fhempyDiscovery label{font-size:var(--fs-s,12px);font-weight:600;display:block;margin-top:5px}" +
      ".fhempyDiscovery .fdDone{font-size:var(--fs-s,12px);color:#3fa34d;font-weight:600}" +
      ".fhempyDiscovery .fdDone a{color:inherit;text-decoration:underline}" +
      ".fhempyDiscovery a.fdBtn.fdOpen{color:#fff!important;text-decoration:none;display:inline-block}" +
      ".fhempyDiscovery .fdErr{font-size:var(--fs-s,12px);color:#d64545;white-space:pre-wrap}" +
      ".fhempyDiscovery .fdZigbee{margin:0 0 12px;padding:10px 14px;border-radius:12px;border:1px solid rgba(75,139,190,0.6);background:rgba(75,139,190,0.12)}" +
      ".fhempyDiscovery .fdZigbee.fdOn{border-color:#e0a000;background:rgba(224,160,0,0.14)}" +
      ".fhempyDiscovery .fdZigbee .fdZbText{margin-bottom:4px}" +
      ".fhempyDiscovery .fdEmpty{opacity:0.75;margin:16px 0;text-align:center}" +
      ".fhempyDiscovery input.fdSearch{margin:0 0 10px}" +
      ".fhempyDiscovery details.fdMore{margin-top:12px}" +
      ".fhempyDiscovery details.fdMore summary{cursor:pointer;font-weight:600;font-size:var(--fs-m,13px);opacity:0.8;margin-bottom:8px}" +
      ".fhempyDiscovery .fdChoice{display:flex;gap:8px;align-items:center;padding:7px 9px;border:1px solid rgba(128,128,128,0.35);border-radius:10px;margin:6px 0;cursor:pointer}" +
      ".fhempyDiscovery .fdChoice input{margin:0}" +
      ".fhempyDiscovery .fdStep{font-weight:600;font-size:var(--fs-m,15px);margin:4px 0 8px}" +
      ".fhempyDiscovery .fdTile.fdWide{grid-column:1/-1}" +
      ".fhempyDiscovery .fdTop{display:flex;align-items:baseline;gap:8px}" +
      ".fhempyDiscovery .fdTop .fdTitle{flex:1;min-width:0;white-space:nowrap}" +
      ".fhempyDiscovery .fdHealth{flex:none;font-size:var(--fs-s,11.5px);opacity:0.65;display:inline-flex;gap:8px;white-space:nowrap}" +
      ".fhempyDiscovery svg.fdIc{width:13px;height:13px;vertical-align:-2px;margin-right:2px;flex:none}" +
      ".fhempyDiscovery .fdChips{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}" +
      ".fhempyDiscovery .fdChip{display:inline-flex;align-items:center;gap:3px;font-size:var(--fs-s,12px);padding:2px 8px 2px 6px;border-radius:10px;background:rgba(75,139,190,0.13);white-space:nowrap}" +
      ".fhempyDiscovery .fdChip svg.fdIc{color:#4B8BBE}" +
      ".fhempyDiscovery .fdChip.fdMoreChip{background:none;border:1px dashed rgba(128,128,128,0.5);padding:1px 7px;opacity:0.75}" +
      ".fhempyDiscovery .fdToggle{font-size:var(--fs-s,12.5px);color:#4B8BBE;margin-left:auto;cursor:pointer;white-space:nowrap}" +
      ".fhempyDiscovery .fdDet{margin-top:10px;border-top:1px solid rgba(128,128,128,0.25);padding-top:10px;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px 18px}" +
      ".fhempyDiscovery .fdGrp h4{margin:0 0 5px;font-size:var(--fs-s,11px);letter-spacing:0.06em;text-transform:uppercase;opacity:0.55}" +
      ".fhempyDiscovery .fdRow{display:flex;gap:7px;align-items:baseline;font-size:var(--fs-m,13px);padding:2px 0}" +
      ".fhempyDiscovery .fdRow svg.fdIc{width:14px;height:14px;color:#4B8BBE;align-self:center}" +
      ".fhempyDiscovery .fdRow .fdK{flex:1;min-width:0}" +
      ".fhempyDiscovery .fdRow .fdV{font-weight:600;white-space:nowrap}" +
      ".fhempyDiscovery .fdRow .fdR{font-size:var(--fs-s,11.5px);opacity:0.6;text-align:right}" +
      ".fhempyDiscovery .fdSmall{font-size:var(--fs-s,12px);opacity:0.75}" +
      ".fhempyDiscovery .fdFhem{grid-column:1/-1;background:rgba(63,163,77,0.1);border-radius:8px;padding:7px 10px;font-size:var(--fs-s,12.5px)}" +
      ".fhempyDiscovery .fdFhem b{color:#3fa34d}" +
      "@keyframes fdSpin{to{transform:rotate(360deg)}}" +
      ".fhempyDiscovery .fdSpin{display:inline-block;width:12px;height:12px;border-radius:50%;border:2px solid #4B8BBE;border-top-color:transparent;animation:fdSpin 1s linear infinite;vertical-align:-2px;margin-right:6px}" +
      "</style>");
  }

  /* --- what a MQTT device can do (details) --- */

  var ICONS = {
    power: '<path d="M18.4 6.6a9 9 0 1 1-12.8 0M12 2v10"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    ctemp: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>',
    palette: '<path d="M12 22a10 10 0 1 1 10-10c0 2.8-2.2 4-4 4h-2a2 2 0 0 0-1.4 3.4A1.7 1.7 0 0 1 12 22z"/><circle cx="7.5" cy="11" r="1"/><circle cx="11" cy="7" r="1"/><circle cx="16" cy="8.5" r="1"/>',
    spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    therm: '<path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0z"/>',
    drop: '<path d="M12 2.7l5.7 5.6a8 8 0 1 1-11.4 0z"/>',
    gauge: '<path d="M12 14l4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
    batt: '<rect x="2" y="7" width="17" height="10" rx="2"/><path d="M22 11v2M5 10v4M8 10v4M11 10v4"/>',
    plug: '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
    sig: '<path d="M4 20v-3M9 20v-7M14 20v-11M19 20V4"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    walk: '<circle cx="13" cy="4" r="2"/><path d="M8 22l3-7 3 3v4M7 12l3-4 4 1 3 4M11 15l-1-5"/>',
    door: '<path d="M5 22V3h11v19M3 22h18M13 12h.01"/>',
    alarm: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
    air: '<path d="M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    cover: '<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M4 8h16M4 12h16M4 16h16"/>',
    fan: '<circle cx="12" cy="12" r="2"/><path d="M12 10c-1-4 0-7 3-7 2 0 2 3-3 7zM14 12c4-1 7 0 7 3 0 2-3 2-7-3zM12 14c1 4 0 7-3 7-2 0-2-3 3-7zM10 12c-4 1-7 0-7-3 0-2 3-2 7 3z"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    push: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
    list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    slider: '<path d="M4 12h16"/><circle cx="14" cy="12" r="3"/>',
    dot: '<circle cx="12" cy="12" r="3"/>'
  };

  function icon(name) {
    return '<svg class="fdIc" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
      (ICONS[name] || ICONS.dot) + "</svg>";
  }

  /* battery or mains and signal next to the title */
  function health(x) {
    if (!x) return "";
    var h = (x.battery ? "<span>" + icon("batt") + esc(x.battery) + "</span>" : "") +
      (x.power ? "<span>" + icon("plug") + esc(x.power) + "</span>" : "") +
      (x.signal ? '<span title="Signal">' + icon("sig") + esc(x.signal) + "</span>" : "");
    return h ? '<span class="fdHealth">' + h + "</span>" : "";
  }

  function chips(x) {
    if (!x || !(x.chips || []).length) return "";
    return '<div class="fdChips">' + x.chips.map(function (c) {
      /* the value if known, otherwise what it can do */
      var text = !c.value ? esc(c.label) : (c.icon == "power" ? esc(c.value) : '<b style="font-weight:600">' + esc(c.value) + "</b>");
      return '<span class="fdChip" title="' + esc(c.label + (c.range ? " (" + c.range + ")" : "")) + '">' + icon(c.icon) + text + "</span>";
    }).join("") + (x.more ? '<span class="fdChip fdMoreChip">+' + x.more + "</span>" : "") + "</div>";
  }

  function ago(t) {
    var s = Math.max(0, Math.round(Date.now() / 1000 - t));
    if (s < 60) return "just now";
    if (s < 3600) return Math.round(s / 60) + " min ago";
    return Math.round(s / 3600) + " h ago";
  }

  function detailsHtml(x) {
    var html = (x.groups || []).map(function (g) {
      return '<div class="fdGrp"><h4>' + esc(g.title) + "</h4>" + g.items.map(function (i) {
        return '<div class="fdRow">' + icon(i.icon) + '<span class="fdK">' + esc(i.label) + "</span>" +
          (i.range ? '<span class="fdR">' + esc(i.range) + "</span>" : "") +
          (i.value ? '<span class="fdV">' + esc(i.value) + "</span>" : "") + "</div>";
      }).join("") + (g.title == "Status" && x.last_message ?
        '<div class="fdRow">' + icon("clock") + '<span class="fdK">Last message</span><span class="fdV">' + ago(x.last_message) + "</span></div>" : "") +
        "</div>";
    }).join("");
    var dv = x.device || {};
    /* the description is in the model line already */
    var lines = [[dv.manufacturer, dv.model].filter(Boolean).join(" · "),
      [dv.via ? "via " + dv.via : "", dv.firmware ? "Firmware " + dv.firmware : ""].filter(Boolean).join(" · ")].filter(Boolean);
    if (lines.length) html += '<div class="fdGrp"><h4>Device</h4><div class="fdSmall">' + lines.map(esc).join("<br>") + "</div></div>";
    var cmds = x.commands || [];
    html += '<div class="fdFhem"><b>In FHEM:</b> MQTT2_DEVICE ' + (cmds.length ? "with the commands " + esc(cmds.join(", ")) :
      "that only reports values, no commands") + ". Values appear as readings as soon as the device sends them.</div>";
    return '<div class="fdDet">' + html + "</div>";
  }

  /* model line: manufacturer and description of Zigbee2MQTT if known */
  function infoLine(d) {
    var dv = (d.details || {}).device || {};
    if (dv.description) return [dv.manufacturer, dv.description].filter(Boolean).join(" ");
    var info = [d.kind, d.model, d.ip].filter(function (x) { return x && x != d.title; });
    return info.join(" · ");
  }

  function logo(d) {
    /* Home Assistant's own collection, the symbol stays without internet */
    var inner = d.ha ? '<img src="https://brands.home-assistant.io/' + encodeURIComponent(d.ha) +
      '/icon.png" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.replaceWith(\'🧩\')">' : d.logo ? '<img src="' + base + d.logo + '" alt="">' : (d.icon || "🧩");
    return '<span class="fdLogo">' + inner + "</span>";
  }

  /* --- dialog --- */

  function dialog(id, title) {
    css();
    var d = $("#" + id);
    if (d.length && d.dialog("instance")) return d;
    d.remove();
    d = $('<div id="' + id + '" class="fhempyDiscovery"></div>');
    $("body").append(d);
    d.dialog({
      modal: true,
      title: title,
      width: Math.min(760, $(window).width() - 20),
      close: function () { $(this).remove(); }
    });
    return d;
  }

  function buttons(d, list) {
    if (!d.dialog("instance")) return;
    d.dialog("option", "buttons", list);
    d.dialog("option", "position", { my: "center", at: "center", of: window });
  }

  /* --- Zigbee2MQTT pairing, shown only while Zigbee2MQTT is running --- */

  function zigbee(box) {
    if (!box.length || !document.body.contains(box[0])) return;
    cmd("get " + dev + " zigbee", function (r) {
      var z;
      try { z = JSON.parse(r || "{}"); } catch (e) { z = {}; }
      drawZigbee(box, z);
    });
  }

  function drawZigbee(box, z) {
    clearInterval(box.data("timer"));
    if (!z.running) { box.hide().empty(); return; }
    var on = !!z.pairing;
    box.addClass("fdZigbee").toggleClass("fdOn", on).show().html(
      '<div class="fdZbText"></div><div class="fdBtns">' +
      '<span class="fdBtn ' + (on ? "fdGrey " : "") + 'fdZbBtn"></span></div><div class="fdErr"></div>');
    var text = box.find(".fdZbText"), btn = box.find(".fdZbBtn");
    if (!on) {
      text.html("&#128029; <b>Zigbee2MQTT</b> " + tr("is running. Add new Zigbee devices:", "läuft. Neue Zigbee-Geräte anlernen:"));
      btn.text(tr("Start pairing", "Anlernen starten"));
    } else {
      btn.text(tr("Stop pairing", "Anlernen beenden"));
      var tick = function () {
        var left = z.until ? Math.max(0, Math.round(z.until - Date.now() / 1000)) : null;
        var time = left === null ? "" : " (" + Math.floor(left / 60) + ":" + ("0" + left % 60).slice(-2) + ")";
        text.html("&#128029; <b>" + tr("Pairing is on", "Anlernen läuft") + esc(time) + "</b><br>" +
          tr("Now put the Zigbee device into pairing mode (often: press its button for a few seconds or switch it on and off several times). " +
            "It shows up here as new device.",
            "Jetzt das Zigbee-Gerät in den Pairing-Modus bringen (oft: Knopf einige Sekunden drücken oder mehrmals ein- und ausschalten). " +
            "Es erscheint dann hier als neues Gerät."));
        if (left === 0) { clearInterval(box.data("timer")); setTimeout(function () { zigbee(box); }, 2000); }
      };
      tick();
      box.data("timer", setInterval(tick, 1000));
    }
    btn.click(function () {
      btn.attr("disabled", true);
      cmd("set " + dev + " zigbeePairing " + (on ? "off" : "on"), function (r) {
        if (r) { btn.attr("disabled", false); box.find(".fdErr").text(r); return; }
        /* Zigbee2MQTT confirms with its new state */
        setTimeout(function () { zigbee(box); }, 1500);
      });
    });
  }

  /* --- found devices --- */

  function tile(d, i) {
    var st = state[d.id] || {};
    /* current values only for devices which aren't in FHEM yet */
    var x = d.status == "new" && !st.created && d.details && (d.details.groups || []).length ? d.details : null;
    var html = '<div class="fdTile' + (d.status == "ignored" ? " fdOff" : "") + (x && st.open ? " fdWide" : "") + '" data-i="' + i + '">' +
      logo(d) + '<div style="min-width:0;flex:1"><div class="fdTop"><span class="fdTitle">' + esc(d.title) + "</span>" + health(x) + "</div>" +
      '<div class="fdInfo">' + esc(infoLine(d)) + "</div>" + chips(x) + (x && st.open ? detailsHtml(x) : "");
    if (!st.created && (d.status == "exists" || d.status == "created")) {
      /* in FHEM already: link to the device, MQTT devices can be set up again */
      html += '<div class="fdDone">✓ ' + (st.recreated ? tr("set up again", "neu eingerichtet") : tr("in FHEM", "in FHEM")) +
        (d.device ? ": " + deviceLink(d.device) : "") + "</div>";
      if (d.can_recreate && d.device) {
        html += '<div class="fdBtns"><span class="fdBtn fdGrey fdRecreate" title="Readings, commands, state, alias and icon like a new device. ' +
          'The name and the other attributes (room, group...) stay.">' +
          (st.busy ? '<span class="fdSpin"></span>' : "") + "Set up again</span></div>" +
          (st.error ? '<div class="fdErr">' + esc(st.error) + "</div>" : "");
      }
      return html + "</div></div>";
    }
    html += (d.deleted && !st.created ? '<div class="fdHint">Deleted in FHEM, Create sets it up again.</div>' : "") +
      (d.replaces && !st.created ? '<div class="fdHint"><b>' +
        tr("Switch over: ", "Umstieg: ") + "</b>" + esc(d.replaces) + " " +
        tr("uses an old FHEM module. It is defined again with the same name for this module, attributes " +
          "and readings are kept, so notifies and DOIFs keep working. Save the configuration afterwards.",
          "nutzt ein altes FHEM-Modul. Es wird mit gleichem Namen für dieses Modul neu definiert, Attribute " +
          "und Readings bleiben erhalten, notify und DOIF funktionieren weiter. Danach die Konfiguration speichern.") + "</div>" : "") +
      (d.hint && !x && !(st.created && d.setup_page) ? '<div class="fdHint">' + esc(d.hint) + "</div>" : "");
    if (st.created && st.device && d.setup_page) {
      /* the module shows its own progress, see setupPages() */
      return html + '<div class="fdSetup" data-i="' + i + '"></div>' + openButton(st.device) + "</div></div>";
    }
    if (d.ha) {
      if (d.alternative_to) {
        html += '<div class="fdHint">' + tr("Already covered by: ", "Dafür gibt es schon: ") + "<b>" + esc(d.alternative_to) + "</b></div>";
      }
      if (!d.tested) html += '<div class="fdHint">' + tr("Not tested with fhempy yet.", "Noch nicht mit fhempy getestet.") + "</div>";
    }
    if (st.created) {
      /* a click on the link opens the new device */
      var done = d.action == "set" ? tr("pairing started, see the " + d.kind + " device", "Anlernen gestartet, siehe " + d.kind + "-Gerät") :
        d.replaces ? tr("switched over", "umgestellt") : tr("created, see the room fhempy", "angelegt, siehe Raum fhempy");
      if (st.device) {
        done = d.action == "set" ? tr("pairing started", "Anlernen gestartet") : tr("created", "angelegt");
      }
      return html + '<div class="fdDone">✓ ' + esc(done) + "</div>" + (st.device ? openButton(st.device) : "") + "</div></div>";
    }
    if (d.status == "ignored") {
      return html + '<div class="fdBtns"><span class="fdBtn fdGrey fdUnignore">' + tr("Offer again", "Wieder anbieten") + "</span></div></div></div>";
    }
    (d.params || []).forEach(function (p, j) {
      html += "<label>" + esc(p.label) + (p.optional ? ' <span style="font-weight:normal;opacity:0.6">(optional)</span>' : "") +
        '<input type="' + (p.secret ? "password" : "text") + '" class="fdParam" data-j="' + j + '" placeholder="' + esc(p.placeholder) + '"' +
        (p.help ? ' title="' + esc(p.help) + '"' : "") + "></label>";
    });
    var label = d.action == "installer" ? tr("Set up...", "Einrichten...") : d.replaces ? tr("Switch over", "Umsteigen") :
      d.ha ? tr("Add", "Hinzufügen") : tr("Create", "Anlegen");
    html += '<div class="fdBtns"><span class="fdBtn fdCreate">' +
      (st.busy ? '<span class="fdSpin" style="border-color:#fff;border-top-color:transparent"></span>' : "") + label +
      '</span><span class="fdBtn fdGrey fdIgnore">' + tr("Ignore", "Ignorieren") + "</span>" +
      (x ? '<span class="fdToggle">' + (st.open ? tr("Less", "Weniger") + " ▴" : "Details ▾") + "</span>" : "") + "</div>" +
      (st.error ? '<div class="fdErr">' + esc(st.error) + "</div>" : "");
    return html + "</div></div>";
  }

  /* the device contains all words of the search */
  function matches(d) {
    var x = d.details || {}, dv = x.device || {};
    var can = (x.groups || []).map(function (g) { return g.items.map(function (i) { return i.label; }).join(" "); });
    var text = [d.title, d.kind, d.model, d.ip, d.module, d.device, dv.manufacturer, dv.description, dv.via].concat(can).join(" ").toLowerCase();
    return filter.toLowerCase().split(/\s+/).every(function (w) { return text.indexOf(w) >= 0; });
  }

  /* new devices on top, devices in FHEM and ignored devices collapsed below;
     tiles changed in this dialog stay where they are */
  function section(d) {
    if ((state[d.id] && !state[d.id].recreate) || d.status == "new") return "new";
    return d.status == "ignored" ? "ignored" : "fhem";
  }
  function isAlternative(d) {
    return d.alternative_to && !state[d.id] && d.status == "new";
  }

  function render(container, empty) {
    var search = container.children(".fdSearch");
    var results = container.children(".fdResults");
    if (!results.length) {
      search = $('<input type="text" class="fdSearch" placeholder="' + tr("Search (name, type, IP...)", "Suchen (Name, Art, IP...)") + '">').val(filter);
      results = $('<div class="fdResults"></div>');
      container.empty().append(search, results);
      search.on("input", function () {
        filter = $(this).val().trim();
        render(container, empty);
      });
    }
    var open = {};
    results.find("details.fdMore").each(function () { open[$(this).data("s")] = this.open; });
    search.toggle(devices.length > 1);
    if (!devices.length) {
      results.html('<div class="fdEmpty">' + (empty || tr("No new devices found yet.", "Noch keine neuen Geräte gefunden.")) + "</div>");
      return;
    }
    var groups = { "new": "", ha: "", fhem: "", ignored: "" }, count = { "new": 0, ha: 0, fhem: 0, ignored: 0 };
    devices.forEach(function (d, i) {
      if (!matches(d)) return;
      var s = isAlternative(d) ? "ha" : section(d);
      groups[s] += tile(d, i);
      count[s]++;
    });
    function more(s, title) {
      if (!count[s]) return "";
      /* opened by the search, otherwise as the user left it */
      var isOpen = filter ? true : open[s];
      return '<details class="fdMore" data-s="' + s + '"' + (isOpen ? " open" : "") + "><summary>" + title +
        " (" + count[s] + ")</summary>" + (s == "fhem" ? recreateAll() : "") + '<div class="fdList">' + groups[s] + "</div></details>";
    }
    function recreateAll() {
      var list = devices.filter(function (d) { return d.can_recreate && d.device && section(d) == "fhem" && matches(d); });
      if (list.length < 2) return "";
      return '<div class="fdBtns" style="margin:0 0 8px"><span class="fdBtn fdGrey fdRecreateAll" ' +
        'title="Sets up these MQTT devices again like new ones, the names stay.">Set up all ' + list.length + " again</span></div>";
    }
    var html = count["new"] ? '<div class="fdList">' + groups["new"] + "</div>" :
      '<div class="fdEmpty">' + (filter ? tr("No device matches the search.", "Kein Gerät passt zur Suche.") : (empty || tr("No new devices found yet.", "Noch keine neuen Geräte gefunden."))) + "</div>";
    if (devices.some(function (d) { return d.ha && section(d) == "new" && !isAlternative(d); })) {
      html += '<div class="fdHint" style="margin-top:8px">' +
        tr("Home Assistant: fhempy runs the original integration. The first one takes some minutes to install.",
          "Home Assistant: fhempy verwendet die Original-Integration. Die erste braucht einige Minuten zum Installieren.") + "</div>";
    }
    results.html(html + more("ha", tr("Also possible with Home Assistant", "Auch mit Home Assistant möglich")) + more("fhem", tr("Already in FHEM", "Schon in FHEM")) + more("ignored", tr("Ignored", "Ignoriert")));
    setupPages(results);
    results.find(".fdToggle").click(function () {
      var d = devices[$(this).closest(".fdTile").data("i")];
      var st = state[d.id] = state[d.id] || {};
      st.open = !st.open;
      render(container, empty);
    });
    results.find(".fdCreate").click(function () { create(container, devices[$(this).closest(".fdTile").data("i")]); });
    results.find(".fdRecreate").click(function () { recreate(container, devices[$(this).closest(".fdTile").data("i")], empty); });
    results.find(".fdRecreateAll").click(function () {
      devices.forEach(function (d) {
        if (d.can_recreate && d.device && section(d) == "fhem" && matches(d)) recreate(container, d, empty);
      });
    });
    results.find(".fdIgnore").click(function () {
      var d = devices[$(this).closest(".fdTile").data("i")];
      cmd("set " + dev + " ignore " + arg(d.id), function () {
        d.status = "ignored";
        delete state[d.id];
        render(container, empty);
      });
    });
    results.find(".fdUnignore").click(function () {
      var d = devices[$(this).closest(".fdTile").data("i")];
      cmd("set " + dev + " unignore " + arg(d.id), function () {
        d.status = "new";
        render(container, empty);
      });
    });
  }

  /* modules which need some time after the define (manifest: setup_page)
     draw their progress into the tile: fhempySetupPages[module](element, device) */
  function setupPages(results) {
    results.find(".fdSetup").each(function () {
      var div = this, d = devices[$(div).data("i")], device = state[d.id].device;
      function draw() { window.fhempySetupPages[d.module](div, device); }
      if ((window.fhempySetupPages || {})[d.module]) draw();
      else $.getScript(base + d.setup_page, draw);
    });
  }

  /* readings, commands and state like a new device, the name stays */
  function recreate(container, d, empty) {
    var st = state[d.id] = state[d.id] || {};
    if (st.busy) return;
    st.recreate = true;
    st.busy = true;
    st.error = "";
    render(container, empty);
    runSet("set " + dev + " recreate " + arg(d.id), d.id, function (res) {
      st.busy = false;
      if (res.error) st.error = res.error;
      else st.recreated = true;
      render(container, empty);
    });
  }

  function create(container, d) {
    var st = state[d.id] = state[d.id] || {};
    if (st.busy) return;
    if (d.action == "installer") {
      /* the module installer asks for the rest, e.g. keys of the account */
      $.getScript(FW_root + "/fhempy/modules.js", function () {
        $(".fhempyDiscovery").each(function () { if ($(this).dialog("instance")) $(this).dialog("close"); });
        fhempyModules("", { id: d.module, prefill: d.prefill || {} });
      });
      return;
    }
    var tileDiv = container.find('.fdTile[data-i="' + devices.indexOf(d) + '"]');
    var command = "set " + dev + " create " + arg(d.id);
    var missing = [];
    tileDiv.find(".fdParam").each(function () {
      var j = $(this).data("j"), v = $(this).val().trim();
      if (v) command += " p" + j + "=" + arg(v);
      else if (!d.params[j].optional) missing.push(d.params[j].label);
    });
    if (missing.length) {
      st.error = "Please fill in: " + missing.join(", ");
      render(container);
      return;
    }
    st.busy = true;
    st.error = "";
    render(container);
    runSet(command, d.id, function (res) {
      st.busy = false;
      if (res.error) {
        st.error = res.error;
        render(container);
        return;
      }
      st.device = res.device || d.device || "";
      if (d.ha && st.device) {
        st.busy = true;
        openIntegration(st.device, d.id, 40);
        return;
      }
      st.created = true;
      render(container);
    });
  }

  function createAll(container) {
    devices.forEach(function (d) {
      if (d.status == "new" && !(d.params || []).length && d.action == "define" && !d.replaces && !(state[d.id] || {}).created) {
        create(container, d);
      }
    });
  }

  function load(cb) {
    cmd("get " + dev + " candidates", function (r) {
      try { devices = JSON.parse(r || "[]"); } catch (e) { devices = []; }
      cb();
    });
  }

  /* current values of the MQTT devices while the dialog is open; the tiles
     are rendered again only if nothing is typed into them */
  function refreshDetails(d, container, empty) {
    setTimeout(function () {
      if (!document.body.contains(container[0])) return;
      cmd("get " + dev + " candidates", function (r) {
        var fresh;
        try { fresh = JSON.parse(r || "[]"); } catch (e) { fresh = []; }
        var byId = {}, changed = false;
        fresh.forEach(function (f) { byId[f.id] = f; });
        devices.forEach(function (x) {
          var f = byId[x.id];
          if (f && JSON.stringify(f.details) != JSON.stringify(x.details)) { x.details = f.details; changed = true; }
        });
        var typing = container.find(".fdParam").filter(function () { return $(this).val(); }).length ||
          container.find(".fdSearch").is(":focus");
        if (changed && !typing) render(container, empty);
        /* Zigbee2MQTT started or stopped meanwhile */
        var zb = d.find(".fdZigbee");
        if (zb.length && !zb.find(".fdBtn[disabled]").length) zigbee(zb);
        refreshDetails(d, container, empty);
      });
    }, 10000);
  }

  function showDevices(title, empty) {
    filter = "";
    var d = dialog("fhempyDiscoveryList", title);
    var container = $('<div class="fdIntro"></div>');
    d.html('<div class="fdIntro">' + tr("These devices were found in your network and via Bluetooth. One click sets them up in FHEM.",
      "Diese Geräte wurden im Netzwerk und über Bluetooth gefunden. Ein Klick richtet sie in FHEM ein.") + "</div>");
    var zb = $('<div class="fdZigbee" style="display:none"></div>');
    d.append(zb).append(container);
    zigbee(zb);
    render(container, empty);
    refreshDetails(d, container, empty);
    var list = [{ text: tr("Later", "Später"), click: function () { $(this).dialog("close"); } }];
    var simple = devices.filter(function (x) { return x.status == "new" && !(x.params || []).length && x.action == "define" && !x.replaces; });
    if (simple.length > 1) list.unshift({ text: tr("Create all", "Alle anlegen"), click: function () { createAll(container); } });
    buttons(d, list);
  }

  var api = {};

  /* Zigbee2MQTT pairing on the detail page */
  api.zigbee = function (name, selector) {
    dev = name;
    css();
    zigbee($(selector));
  };

  api.popup = function (name, found) {
    dev = name;
    /* another popup is open already: add the new devices */
    var known = {};
    devices.forEach(function (d) { known[d.id] = 1; });
    if ($("#fhempyDiscoveryList").length) {
      found.forEach(function (d) { if (!known[d.id]) devices.push(d); });
      var open = $("#fhempyDiscoveryList .fdResults").parent();
      if (open.length) { render(open); return; }
    } else {
      devices = found;
    }
    showDevices(found.length == 1 ? tr("New device found", "Neues Gerät gefunden") : tr("New devices found", "Neue Geräte gefunden"));
  };

  api.list = function (name) {
    dev = name;
    load(function () { showDevices(tr("Found devices", "Gefundene Geräte"),
      tr("No new devices found. New devices show up here and as popup as soon as they are switched on.",
        "Keine neuen Geräte gefunden. Neue Geräte erscheinen hier und als Popup, sobald sie eingeschaltet sind.")); });
  };

  /* found devices inside another dialog, refreshed while it is open */
  api.inline = function (name, selector) {
    dev = name;
    var container = $(selector);
    css();
    container.addClass("fhempyDiscovery").css("max-height", "none");
    filter = "";
    function refresh(count) {
      if (!document.body.contains(container[0])) return;
      load(function () {
        render(container, '<span class="fdSpin"></span>Searching your network and Bluetooth...');
        if (count < 40) setTimeout(function () { refresh(count + 1); }, 3000);
      });
    }
    refresh(0);
  };

  /* --- residents --- */

  function poll(kind, cb) {
    cmd("get " + dev + " search " + kind, function (r) {
      var res;
      try { res = JSON.parse(r); } catch (e) { res = { state: "failed", error: r }; }
      if (res.state == "searching") setTimeout(function () { poll(kind, cb); }, 1500);
      else cb(res);
    });
  }

  function search(kind, cb) {
    cmd("set " + dev + " search" + kind.charAt(0).toUpperCase() + kind.slice(1), function (r) {
      if (r) cb({ state: "failed", error: r });
      else setTimeout(function () { poll(kind, cb); }, 1500);
    });
  }

  function choices(list, label, extra) {
    if (!list.length) return "";
    return list.map(function (x, i) {
      return '<label class="fdChoice' + (x.used ? " fdOff" : "") + '" style="font-weight:normal;font-size:var(--fs-m,14px)">' +
        '<input type="radio" name="fdChoice" value="' + i + '"' + (x.used ? " disabled" : "") + "> " +
        "<span><b>" + esc(label(x)) + '</b><br><span class="fdInfo">' + esc(extra(x)) +
        (x.used ? " · in use already" : "") + "</span></span></label>";
    }).join("");
  }

  api.residents = function (name) {
    dev = name;
    var d = dialog("fhempyDiscoveryResidents", "Add resident");
    var resident = { person: "", mac: "", bt: "" };

    function stepNetwork() {
      d.html('<div class="fdStep">1. Phone in the network</div>' +
        "<div><span class=\"fdSpin\"></span>Searching phones in your network for 15 seconds...</div>");
      buttons(d, [{ text: "Cancel", click: function () { $(this).dialog("close"); } }]);
      search("phones", function (res) {
        var phones = res.result || [];
        d.html('<div class="fdStep">1. Phone in the network</div>' +
          '<label>Name of the resident<input type="text" id="fdPerson" placeholder="Anna" value="' + esc(resident.person) + '"></label>' +
          '<div class="fdIntro" style="margin-top:10px">Which phone belongs to this resident? The phone has to be in the WiFi.</div>' +
          (res.state == "failed" ? '<div class="fdErr">' + esc(res.error) + "</div>" : "") +
          (choices(phones, function (p) { return p.name; }, function (p) { return p.ip + " · " + p.mac; }) ||
            '<div class="fdEmpty">No phone found. Unlock the phone so it uses the WiFi and search again.</div>') +
          '<div class="fdErr" id="fdError"></div>');
        $("#fdPerson").focus();
        buttons(d, [
          { text: "Next", click: function () {
            resident.person = $("#fdPerson").val().trim();
            var i = $("input[name=fdChoice]:checked").val();
            resident.mac = i === undefined ? "" : phones[i].mac;
            if (!resident.person) { $("#fdError").text("Please enter the name of the resident"); return; }
            stepBluetooth();
          } },
          { text: "Search again", click: stepNetwork },
          { text: "Cancel", click: function () { $(this).dialog("close"); } }
        ]);
      });
    }

    function stepBluetooth() {
      d.html('<div class="fdStep">2. Phone via Bluetooth</div>' +
        "<div class=\"fdIntro\">With Bluetooth the resident is also detected while the phone's WiFi sleeps. " +
        "<b>Open the Bluetooth settings on the phone now</b> and keep them open, then click Search.</div>");
      buttons(d, [
        { text: "Search", click: function () {
          d.html('<div class="fdStep">2. Phone via Bluetooth</div>' +
            "<div><span class=\"fdSpin\"></span>Searching for 20 seconds, keep the Bluetooth settings of the phone open...</div>");
          buttons(d, []);
          search("bluetooth", function (res) {
            var list = res.result || [];
            d.html('<div class="fdStep">2. Phone via Bluetooth</div>' +
              (res.state == "failed" ? '<div class="fdErr">' + esc(res.error) + "</div>" : "") +
              (choices(list, function (b) { return b.name; }, function (b) { return b.address; }) ||
                '<div class="fdEmpty">No phone found. Are the Bluetooth settings open on the phone?</div>'));
            buttons(d, [
              { text: "Next", click: function () {
                var i = $("input[name=fdChoice]:checked").val();
                resident.bt = i === undefined ? "" : list[i].address;
                finish();
              } },
              { text: "Search again", click: stepBluetooth },
              { text: "Skip", click: function () { resident.bt = ""; finish(); } }
            ]);
          });
        } },
        { text: "Skip", click: function () { resident.bt = ""; finish(); } }
      ]);
    }

    function finish() {
      if (!resident.mac && !resident.bt) {
        d.html('<div class="fdErr">Please choose the phone in the network or via Bluetooth.</div>');
        buttons(d, [{ text: "Back", click: stepNetwork }]);
        return;
      }
      d.html("<div><span class=\"fdSpin\"></span>Creating the resident...</div>");
      buttons(d, []);
      var command = "set " + dev + " addResident person=" + arg(resident.person) +
        (resident.mac ? " mac=" + arg(resident.mac) : "") + (resident.bt ? " bt=" + arg(resident.bt) : "");
      runSet(command, "resident", function (res) {
        if (res.error) {
          d.html('<div class="fdErr">' + esc(res.error) + "</div>");
          buttons(d, [{ text: "Back", click: stepNetwork }]);
          return;
        }
        d.html('<div class="fdDone" style="font-size:var(--fs-l,16px);margin:10px 0">✓ ' + esc(resident.person) + " was added</div>" +
          "<div>" + esc(resident.person) + " is at home as soon as the phone is seen " +
          (resident.mac && resident.bt ? "in the network or via Bluetooth" : (resident.mac ? "in the network" : "via Bluetooth")) +
          ". The residents are in the room Residents.</div>");
        buttons(d, [
          { text: "Add another resident", click: function () { resident = { person: "", mac: "", bt: "" }; stepNetwork(); } },
          { text: "Close", click: function () { $(this).dialog("close"); } }
        ]);
        showCreated(d, res.device);
      });
    }

    stepNetwork();
  };

  /* --- Bluetooth tag --- */

  api.tag = function (name) {
    dev = name;
    var d = dialog("fhempyDiscoveryTag", "Add Bluetooth tag");
    function start() {
      d.html('<div class="fdIntro"><b>Hold the tag right next to the Raspberry Pi</b> ' +
        "(or the Bluetooth stick) and click Search. Press its button if it has one.</div>" +
        '<div class="fdInfo">AirTags, Samsung SmartTags and other Find My tags change their address ' +
        "all the time and can't be used.</div>");
      buttons(d, [
        { text: "Search", click: function () {
          d.html("<div><span class=\"fdSpin\"></span>Searching for 15 seconds, keep the tag next to the Raspberry Pi...</div>");
          buttons(d, []);
          search("tag", function (res) {
            var tag = res.result;
            if (!tag) {
              d.html('<div class="fdErr">' + esc(res.error || "No tag found, or several devices are equally close. Hold only the tag next to the Raspberry Pi.") + "</div>");
              buttons(d, [{ text: "Search again", click: start }, { text: "Cancel", click: function () { $(this).dialog("close"); } }]);
              return;
            }
            d.html('<div class="fdDone" style="font-size:var(--fs-m,15px)">✓ Found ' + esc(tag.name || "a tag") + "</div>" +
              '<div class="fdInfo">' + esc(tag.address) + " · signal " + esc(tag.rssi) + " dBm" + (tag.used ? " · in use already" : "") + "</div>" +
              '<label>What is it attached to?<input type="text" id="fdTagTitle" placeholder="Keys Anna"></label><div class="fdErr" id="fdError"></div>');
            $("#fdTagTitle").focus();
            buttons(d, [
              { text: "Create", click: function () {
                var title = $("#fdTagTitle").val().trim();
                if (!title) { $("#fdError").text("Please enter a name"); return; }
                buttons(d, []);
                $("#fdError").html('<span class="fdSpin"></span>');
                runSet("set " + dev + " addTag title=" + arg(title) + " address=" + arg(tag.address), "tag", function (res) {
                  if (res.error) {
                    $("#fdError").text(res.error);
                    buttons(d, [{ text: "Search again", click: start }, { text: "Cancel", click: function () { $(this).dialog("close"); } }]);
                    return;
                  }
                  d.html('<div class="fdDone" style="font-size:var(--fs-l,16px);margin:10px 0">✓ ' + esc(title) + " was added</div>");
                  buttons(d, [{ text: "Add another tag", click: start }, { text: "Close", click: function () { $(this).dialog("close"); } }]);
                  showCreated(d, res.device);
                });
              } },
              { text: "Search again", click: start }
            ]);
          });
        } },
        { text: "Cancel", click: function () { $(this).dialog("close"); } }
      ]);
    }
    start();
  };

  /* a set of this page is done in fhempy */
  api.finished = function (name, key, res) {
    if (name == dev && waiting[key]) waiting[key](res || {});
  };

  window.fhempyDiscovery = api;
})();
