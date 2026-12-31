/*
 * fhempy autodiscovery for FHEMWEB.
 * fhempyDiscovery.popup(dev, devices): new devices were found, sent by the
 *   autodiscovery device to all open FHEMWEB pages
 * fhempyDiscovery.page(dev, selector, language): the detail page with all found
 *   devices, no popup while it is open
 * fhempyDiscovery.list(dev): all found devices in a dialog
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

  function attr(t) { return esc(t).replace(/"/g, "&quot;"); }
  function esc(t) { return $("<div>").text(t === undefined || t === null ? "" : String(t)).html(); }
  var german = /^de/i.test((navigator.languages && navigator.languages[0]) || navigator.language || "");
  function tr(en, de) { return german ? de : en; }

  /* a click opens the detail page of the device */
  function deviceLink(name) {
    return '<a href="' + FW_root + "?detail=" + encodeURIComponent(name) + '">' + esc(name) + "</a>";
  }
  /* button below the done message which opens the device in FHEM */
  function openButton(name) {
    return '<div class="fdBtns"><a class="fdBtn fdTonal fdOpen" href="' + FW_root + "?detail=" + encodeURIComponent(name) + '">' + icon("open") +
      esc(tr("Open " + name, name + " öffnen")) + "</a></div>";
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
    /* the colours of the Fresh UI, the classic styles keep their own */
    $("head").append('<style id="fhempyDiscoveryCss">' +
      ".fhempyDiscovery{--fd-ac:var(--md-primary,#2F6FB3);--fd-onac:var(--md-on-primary,#fff);--fd-soft:var(--md-secondary-container,rgba(47,111,179,0.16));--fd-onsoft:var(--md-on-secondary-container,inherit);--fd-line:var(--md-outline-variant,rgba(128,128,128,0.35));" +
        "--fd-mu:var(--md-on-surface-variant,inherit);--fd-ok:var(--ok-text,#2E8B45);--fd-err:var(--md-error,#D64545);max-height:calc(100vh - 170px)!important;overflow-y:auto;font-family:var(--font,'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif);line-height:1.4;text-align:left}" +
      ".fhempyDiscovery.fdPage,.fhempyDiscovery.fdInline{max-height:none!important;overflow:visible}" +
      ".fhempyDiscovery.fdPage{margin:0 0 16px;font-size:var(--fs-m,14px)}.fhempyDiscovery *{box-sizing:border-box}" +
      /* in the Fresh UI the devices are cards of the page */
      ".fhth-modpage:has(.fdPage){background:transparent;padding:0;box-shadow:none;overflow:visible}" +
      ".fhempyDiscovery svg.fdIc,.fhempyDiscovery svg.fdIc *{fill:currentColor}.fhempyDiscovery svg.fdIc{width:18px;height:18px;flex:none;vertical-align:-4px}.fhempyDiscovery svg[hidden]{display:none}" +
      ".fhempyDiscovery .fdIntro{margin:2px 0 12px}" +
      ".fhempyDiscovery .fdTools{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px}" +
      ".fhempyDiscovery .fdHead{display:flex;flex-wrap:wrap;align-items:center;gap:8px;min-height:36px;margin:0 0 10px}.fhempyDiscovery .fdHead h2{margin:0;font-size:var(--fs-l,16px);font-weight:600;color:inherit;background:none;border:0;padding:0}" +
      ".fhempyDiscovery .fdHead .fdCount{min-width:24px;height:24px;border-radius:12px;padding:0 8px;display:inline-flex;align-items:center;justify-content:center;background:var(--fd-soft);color:var(--fd-onsoft);font-size:var(--fs-s,12px);font-weight:600}.fhempyDiscovery .fdHead .fdAll{margin-left:auto}" +
      ".fhempyDiscovery .fdList{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(280px,100%),1fr));gap:10px}" +
      ".fhempyDiscovery .fdTile{border:1px solid var(--fd-line);border-radius:16px;padding:14px;display:flex;gap:12px;align-items:flex-start;background:var(--surface,transparent);min-width:0}" +
      "html.fhth .fhempyDiscovery.fdPage .fdTile{border-color:transparent}" +
      ".fhempyDiscovery .fdBody{min-width:0;flex:1;display:flex;flex-direction:column;align-self:stretch}.fhempyDiscovery .fdBody>.fdBtns:last-child{margin-top:auto;padding-top:12px}" +
      ".fhempyDiscovery .fdOff{opacity:0.6}" +
      ".fhempyDiscovery .fdLogo{flex:none;width:44px;height:44px;border-radius:12px;background:var(--fd-soft);color:var(--fd-onsoft);display:inline-flex;align-items:center;justify-content:center;overflow:hidden}.fhempyDiscovery .fdLogo svg.fdIc{width:26px;height:26px}" +
      ".fhempyDiscovery .fdLogo:has(img){background:#fff;box-shadow:inset 0 0 0 1px var(--fd-line)}" +
      ".fhempyDiscovery .fdLogo img{width:32px;height:32px;object-fit:contain}" +
      ".fhempyDiscovery .fdTitle{font-weight:600;overflow:hidden;text-overflow:ellipsis}" +
      ".fhempyDiscovery .fdInfo{font-size:var(--fs-s,12px);color:var(--fd-mu);overflow-wrap:anywhere}" +
      ".fhempyDiscovery .fdHint{font-size:var(--fs-s,12px);color:var(--fd-mu);margin-top:4px}" +
      ".fhempyDiscovery .fdBtns{margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}" +
      ".fhempyDiscovery .fdBtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:36px;margin:0;padding:0 16px 0 12px;border-radius:18px;background:var(--fd-ac);color:var(--fd-onac);font:600 var(--fs-m,14px)/1.2 var(--font,inherit);cursor:pointer;border:0;box-shadow:none;white-space:nowrap;text-decoration:none}" +
      ".fhempyDiscovery .fdBtn:hover{filter:brightness(1.08)}.fhempyDiscovery .fdBtn:focus-visible{outline:2px solid var(--fd-ac);outline-offset:2px}" +
      ".fhempyDiscovery .fdBtn.fdTonal{background:var(--fd-soft);color:var(--fd-onsoft)}" +
      ".fhempyDiscovery .fdBtn.fdGrey,.fhempyDiscovery .fdBtn.fdToggle{background:transparent;color:var(--fd-ac);padding:0 10px 0 8px}.fhempyDiscovery .fdBtn.fdGrey:hover,.fhempyDiscovery .fdBtn.fdToggle:hover{background:var(--fd-soft);color:var(--fd-onsoft)}" +
      ".fhempyDiscovery .fdChips .fdToggle{min-height:24px;padding:0 8px 0 4px;gap:2px;font-size:var(--fs-s,12px)}" +
      ".fhempyDiscovery .fdBtn[disabled]{opacity:0.6;cursor:default}" +
      ".fhempyDiscovery input[type=text],.fhempyDiscovery input[type=password]{width:100%;max-width:none;margin:4px 0 0;padding:8px 12px;min-height:40px;border-radius:10px;border:1px solid var(--md-outline,rgba(128,128,128,0.55));font:400 var(--fs-m,14px)/1.3 var(--font,inherit);background:transparent;color:inherit}" +
      ".fhempyDiscovery label{font-size:var(--fs-s,12px);font-weight:600;display:block;margin-top:8px}" +
      ".fhempyDiscovery .fdDone{font-size:var(--fs-s,12px);color:var(--fd-ok);font-weight:600;margin-top:4px}" +
      ".fhempyDiscovery .fdDone a{color:inherit!important;text-decoration:underline}" +
      ".fhempyDiscovery a.fdBtn.fdOpen{color:var(--fd-onsoft)!important;text-decoration:none}" +
      ".fhempyDiscovery .fdErr{font-size:var(--fs-s,12px);color:var(--fd-err);white-space:pre-wrap;margin-top:4px}" +
      ".fhempyDiscovery .fdZigbee{margin:0 0 16px;padding:12px 14px;border-radius:16px;background:var(--fd-soft);color:var(--fd-onsoft);display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px}" +
      ".fhempyDiscovery .fdZigbee.fdOn{box-shadow:inset 0 0 0 2px var(--fd-ac)}.fhempyDiscovery .fdZigbee>svg.fdIc{width:24px;height:24px}" +
      ".fhempyDiscovery .fdZigbee .fdZbText{flex:1 1 220px}.fhempyDiscovery .fdZigbee .fdBtns{margin:0}.fhempyDiscovery .fdZigbee .fdErr{flex-basis:100%}.fhempyDiscovery .fdZigbee .fdErr:empty{display:none}" +
      ".fhempyDiscovery .fdEmpty{color:var(--fd-mu);margin:20px 0;text-align:center}.fhempyDiscovery .fdEmpty>svg.fdIc{display:block;width:40px;height:40px;margin:0 auto 8px}" +
      ".fhempyDiscovery .fdSearch{position:relative;margin:0 0 12px}.fhempyDiscovery .fdSearch svg.fdIc{position:absolute;left:14px;top:11px;color:var(--fd-mu);pointer-events:none}.fhempyDiscovery .fdSearch input[type=text]{margin:0;padding-left:40px;border-radius:20px}html.fhth .fhempyDiscovery.fdPage .fdSearch input[type=text]{border-color:transparent;background:var(--surface,transparent)}" +
      ".fhempyDiscovery details.fdMore{margin-top:16px}" +
      ".fhempyDiscovery details.fdMore summary{cursor:pointer;display:flex;align-items:center;gap:6px;font-weight:600;font-size:var(--fs-m,14px);min-height:36px;margin-bottom:6px;list-style:none}.fhempyDiscovery details.fdMore summary::-webkit-details-marker{display:none}.fhempyDiscovery details.fdMore[open] summary svg.fdIc{transform:rotate(180deg)}" +
      ".fhempyDiscovery .fdChoice{display:flex;gap:10px;align-items:center;padding:10px 12px;border:1px solid var(--fd-line);border-radius:12px;margin:6px 0;cursor:pointer}" +
      ".fhempyDiscovery .fdChoice input{margin:0}" +
      ".fhempyDiscovery .fdStep{font-weight:600;font-size:var(--fs-m,15px);margin:4px 0 8px}" +
      ".fhempyDiscovery .fdTile.fdWide{grid-column:1/-1}" +
      ".fhempyDiscovery .fdTop{display:flex;align-items:baseline;gap:8px}" +
      ".fhempyDiscovery .fdTop .fdTitle{flex:1;min-width:0;white-space:nowrap}" +
      ".fhempyDiscovery .fdHealth{flex:none;font-size:var(--fs-s,12px);color:var(--fd-mu);display:inline-flex;gap:8px;white-space:nowrap}" +
      ".fhempyDiscovery .fdHealth svg.fdIc,.fhempyDiscovery .fdChip svg.fdIc,.fhempyDiscovery .fdDone svg.fdIc{width:16px;height:16px;vertical-align:-3px;margin-right:2px}" +
      ".fhempyDiscovery .fdChips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}" +
      ".fhempyDiscovery .fdChip{display:inline-flex;align-items:center;gap:2px;font-size:var(--fs-s,12px);min-height:24px;padding:0 8px 0 6px;border-radius:8px;background:var(--fd-soft);color:var(--fd-onsoft);white-space:nowrap}" +
      ".fhempyDiscovery .fdChip.fdMoreChip{background:none;color:var(--fd-mu);border:1px solid var(--fd-line);padding:0 8px}" +
      ".fhempyDiscovery .fdDet{margin-top:12px;border-top:1px solid var(--fd-line);padding-top:12px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:12px 18px}" +
      ".fhempyDiscovery .fdGrp h4{margin:0 0 5px;font-size:var(--fs-s,12px);font-weight:600;color:var(--fd-mu)}" +
      ".fhempyDiscovery .fdRow{display:flex;gap:7px;align-items:baseline;font-size:var(--fs-m,14px);padding:2px 0}" +
      ".fhempyDiscovery .fdRow svg.fdIc{color:var(--fd-ac);align-self:center}" +
      ".fhempyDiscovery .fdRow .fdK{flex:1;min-width:0}" +
      ".fhempyDiscovery .fdRow .fdV{font-weight:600;white-space:nowrap}" +
      ".fhempyDiscovery .fdRow .fdR{font-size:var(--fs-s,12px);color:var(--fd-mu);text-align:right}" +
      ".fhempyDiscovery .fdSmall{font-size:var(--fs-s,12px);color:var(--fd-mu)}" +
      ".fhempyDiscovery .fdFhem{grid-column:1/-1;background:var(--ok-soft,rgba(63,163,77,0.12));border-radius:10px;padding:8px 12px;font-size:var(--fs-s,12px)}" +
      "@keyframes fdSpin{to{transform:rotate(360deg)}}" +
      ".fhempyDiscovery .fdSpin{display:inline-block;flex:none;width:14px;height:14px;border-radius:50%;border:2px solid currentColor;border-top-color:transparent;animation:fdSpin 1s linear infinite;vertical-align:-2px;margin-right:6px}.fhempyDiscovery .fdBtn .fdSpin{margin:0 2px}" +
      "@media (max-width:600px){.fhempyDiscovery.fdPage .fdTools .fdBtn{flex:1 1 auto}}" +
      "</style>");
  }

  /* --- what a MQTT device can do (details) --- */

  /* Material Symbols by Google, Apache License 2.0 (the same as in Fresh UI) */
  var ICONS = {
    power: "M480-80q-82 0-155-31.5t-127.5-86Q143-252 111.5-325T80-480q0-75 26-142t72-120q9-11 21-10.5t20 8.5q8 8 10.5 20t-8.5 24q-38 45-59.5 101T140-480q0 141 99.5 240.5T480-140q142 0 241-99.5T820-480q0-63-21-119t-59-101q-11-12-9-24t10-20q8-8 20-8.5t21 10.5q46 53 72 120t26 142q0 82-31.5 155T763-197.5q-54 54.5-127 86T480-80Zm-21.5-368.5Q450-457 450-470v-380q0-13 8.5-21.5T480-880q13 0 21.5 8.5T510-850v380q0 13-8.5 21.5T480-440q-13 0-21.5-8.5Z",
    sun: "M579-380.76q41-40.77 41-99Q620-538 579.24-579q-40.77-41-99-41Q422-620 381-579.24q-41 40.77-41 99Q340-422 380.76-381q40.77 41 99 41Q538-340 579-380.76ZM338.5-338.5Q280-397 280-480t58.5-141.5Q397-680 480-680t141.5 58.5Q680-563 680-480t-58.5 141.5Q563-280 480-280t-141.5-58.5ZM70-450q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32Q57.25-510 70-510h100q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H70Zm720 0q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h100q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H790ZM458.5-768.63Q450-777.25 450-790v-100q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v100q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63Zm0 720Q450-57.25 450-70v-100q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v100q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63ZM240-678l-57-56q-9-9-8.63-21.6.37-12.61 8.53-21.5 8.89-8.9 21.5-8.9 12.6 0 21.6 9l56 57q8 9 8 21t-8 20.5q-8 8.5-20.5 8.5t-21.5-8Zm494 495-56-57q-8-9-8-21.38 0-12.37 8.5-20.62 8.5-9 20.5-9t21 9l57 56q9 9 8.63 21.6-.37 12.61-8.53 21.5-8.89 8.9-21.5 8.9-12.6 0-21.6-9Zm-56-495q-9-9-9-21t9-21l56-57q9-9 21.6-8.63 12.61.37 21.5 8.53 8.9 8.89 8.9 21.5 0 12.6-9 21.6l-57 56q-8 8-20.36 8-12.37 0-21.64-8ZM182.9-182.9q-8.9-8.89-8.9-21.5 0-12.6 9-21.6l57-56q8.8-9 20.9-9 12.1 0 20.71 9 9.39 9 9.39 21t-9 21l-56 57q-9 9-21.6 8.63-12.61-.37-21.5-8.53ZM480-480Z",
    ctemp: "M324-111.5Q251-143 197-197t-85.5-127Q80-397 80-480t31.5-156Q143-709 197-763t127-85.5Q397-880 480-880t156 31.5Q709-817 763-763t85.5 127Q880-563 880-480t-31.5 156Q817-251 763-197t-127 85.5Q563-80 480-80t-156-31.5ZM500-140q137-10 228.5-106T820-480q0-138-91.5-234T500-820v680Z",
    palette: "M480-80q-82 0-155-31.5t-127.5-86Q143-252 111.5-325T80-480q0-85 32-158t87.5-127q55.5-54 130-84.5T489-880q79 0 150 26.5T763.5-780q53.5 47 85 111.5T880-527q0 108-63 170.5T650-294h-75q-18 0-31 14t-13 31q0 27 14.5 46t14.5 44q0 38-21 58.5T480-80Zm0-400Zm-198 11q15-15 15-35t-15-35q-15-15-35-15t-35 15q-15 15-15 35t15 35q15 15 35 15t35-15Zm126-170q15-15 15-35t-15-35q-15-15-35-15t-35 15q-15 15-15 35t15 35q15 15 35 15t35-15Zm214 0q15-15 15-35t-15-35q-15-15-35-15t-35 15q-15 15-15 35t15 35q15 15 35 15t35-15Zm131 170q15-15 15-35t-15-35q-15-15-35-15t-35 15q-15 15-15 35t15 35q15 15 35 15t35-15ZM480-140q11 0 15.5-4.5T500-159q0-14-14.5-26T471-238q0-46 30-81t76-35h73q76 0 123-44.5T820-527q0-132-100-212.5T489-820q-146 0-247.5 98.5T140-480q0 141 99.5 240.5T480-140Z",
    spark: "m654-454-91 147q-8 13-22.5 10T522-314l-33-133-306 305q-9 9-21 9t-21-9q-9-9-9-21t9-21l305-305-133-33q-14-4-17-18.5t10-22.5l147-92-12-172q-1-15 12.5-22t24.5 3l132 111 160-64q14-5 24 5t5 24l-65 160 111 132q10 11 3.5 24.5T827-441l-173-13ZM131-721q-5-5-5-11t5-11l46-46q5-5 11-5t11 5l45 45q5 5 5 11t-5 11l-46 46q-5 5-11 5t-11-5l-45-45Zm428 307 63-102 120 9-78-92 45-111-111 45-92-78 9 120-102 64 117 29 29 116Zm163 283-46-46q-5-5-4.5-11t5.5-11l45-45q5-5 11-5t11 5l46 46q5 5 4.5 11t-5.5 11l-45 45q-5 5-11 5t-11-5ZM578-579Z",
    therm: "M338.5-138.5Q280-197 280-280q0-51 23-96t68-67v-328q0-45.42 32-77.21Q435-880 480-880t77 31.79q32 31.79 32 77.21v328q45 22 68 67t23 96q0 83-58.5 141.5T480-80q-83 0-141.5-58.5ZM431-515h98v-53h-49v-39h49v-87h-49v-38.5h49V-771q0-20.83-14.12-34.91-14.13-14.09-35-14.09Q459-820 445-805.91q-14 14.08-14 34.91v256Z",
    drop: "M251.5-174Q160-268 160-408q0-64 29-127t72.5-121q43.5-58 94-108.5T450-854q7-6 14.5-8.5T480-865q8 0 15.5 2.5T510-854q44 39 94.5 89.5t94 108.5Q742-598 771-535t29 127q0 140-91.5 234T480-80q-137 0-228.5-94ZM666-216.5Q740-293 740-408q0-79-66.5-179.5T480-800Q353-688 286.5-587.5T220-408q0 115 74 191.5T480-140q112 0 186-76.5ZM480-480Zm-1 272q16 0 24.5-5.5T512-230q0-11-8.5-17t-25.5-6q-42 0-85.5-26.5T337-373q-2-9-9-14.5t-15-5.5q-11 0-17 8.5t-4 17.5q15 84 71 121.5T479-208Z",
    gauge: "M473.5-303.5Q517-305 537-336l179-280q7-11-1.5-19.5T695-637L418-456q-30 20-32 64t21 67q23 23 66.5 21.5ZM478-799q45 0 94.5 12t97.5 39q11 7 15 19.31 4 12.31-4 23.5t-20.5 12.69Q648-691 636-697q-41-22-83.5-32T478-739q-140.48 0-239.24 100.22Q140-538.57 140-396.02 140-351 152.5-305q12.5 46 35.5 85h579q22-36 35-84t13-94q0-35-9-75.5T776-551q-7-11-5.5-24t12.5-20q10.64-8 23.32-4T825-583q23 45 35.5 89.5T875-404q2 60-12 113t-41 98q-12 23-25.5 28t-33.5 5H192q-17 0-33.5-8.5T134-193q-26-48-40-97.5T80-396q0-83 31.5-156.5t85.5-128Q251-735 323.68-767T478-799Zm-9 331Z",
    batt: "M310-80q-12.75 0-21.37-8.63Q280-97.25 280-110v-676q0-12.75 8.63-21.38Q297.25-816 310-816h90v-34q0-12.75 8.63-21.38Q417.25-880 430-880h100q12.75 0 21.38 8.62Q560-862.75 560-850v34h90q12.75 0 21.38 8.62Q680-798.75 680-786v676q0 12.75-8.62 21.37Q662.75-80 650-80H310Z",
    plug: "M442-180h76v-82l142-156v-191H300v191l142 155.7v82.3Zm-60 30v-88L256-377q-7.65-7.86-11.83-18.21Q240-405.57 240-417v-192q0-24.75 17.63-42.38Q275.25-669 300-669h72l-30 30v-171q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v141h156v-141q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v171l-30-30h72q24.75 0 42.38 17.62Q720-633.75 720-609v192q0 11.43-4.17 21.79Q711.65-384.86 704-377L578-238v88q0 12.75-8.62 21.37Q560.75-120 548-120H412q-12.75 0-21.37-8.63Q382-137.25 382-150Zm98-245Z",
    sig: "M214.5-174.58Q200-189.17 200-210v-140q0-20.83 14.62-35.42Q229.24-400 250.12-400q20.88 0 35.38 14.58Q300-370.83 300-350v140q0 20.83-14.62 35.42Q270.76-160 249.88-160q-20.88 0-35.38-14.58Zm250 0Q450-189.17 450-210v-340q0-20.83 14.62-35.42Q479.24-600 500.12-600q20.88 0 35.38 14.58Q550-570.83 550-550v340q0 20.83-14.62 35.42Q520.76-160 499.88-160q-20.88 0-35.38-14.58Zm250 0Q700-189.17 700-210v-540q0-20.83 14.62-35.42Q729.24-800 750.12-800q20.88 0 35.38 14.58Q800-770.83 800-750v540q0 20.83-14.62 35.42Q770.76-160 749.88-160q-20.88 0-35.38-14.58Z",
    bolt: "m393-165 279-335H492l36-286-253 366h154l-36 255Zm-33-195H217q-18 0-26.5-16t2.5-31l338-488q8-11 20-15t24 1q12 5 19 16t5 24l-39 309h176q19 0 27 17t-4 32L388-66q-8 10-20.5 13T344-55q-11-5-17.5-16T322-95l38-265Zm113-115Z",
    walk: "M535-70v-209l-108-99-36 159q-3 12-13 18.5t-22 4.5l-208-43q-11-2-18-12t-5-22q2-12 12.5-18t21.5-4l171 34 73-369-100 47v104q0 13-8.5 21.5T273-449q-13 0-21.5-8.5T243-479v-125q0-9 5-16.5t13-11.5l146-61q32-14 45.5-17.5T480-714q20 0 35.5 8.5T542-680l42 67q23 37 60 65.5t86 36.5q13 2 21.5 10.5T760-479q0 12-8.5 21t-20.5 7q-57-6-102.5-36.5T543-573l-39 158 81 75q5 5 7.5 10.5T595-318v248q0 13-8.5 21.5T565-40q-13 0-21.5-8.5T535-70Zm-46.5-705.5Q467-797 467-827t21.5-51.5Q510-900 540-900t51.5 21.5Q613-857 613-827t-21.5 51.5Q570-754 540-754t-51.5-21.5Z",
    door: "M150-120q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h50v-600q0-24 18-42t42-18h440q24 0 42 18t18 42v600h50q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H150Zm110-60h440v-600H260v600Zm307-269q14.45 0 24.22-9.77Q601-468.55 601-483q0-14.45-9.78-24.23Q581.45-517 567-517t-24.22 9.77Q533-497.45 533-483q0 14.45 9.78 24.23Q552.55-449 567-449ZM260-780v600-600Z",
    alarm: "M190-200q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h50v-304q0-84 49.5-150.5T420-798v-22q0-25 17.5-42.5T480-880q25 0 42.5 17.5T540-820v22q81 17 130.5 83.5T720-564v304h50q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H190Zm290-302Zm0 422q-33 0-56.5-23.5T400-160h160q0 33-23.5 56.5T480-80ZM300-260h360v-304q0-75-52.5-127.5T480-744q-75 0-127.5 52.5T300-564v304Z",
    air: "M461-160q-38 0-69-22t-41-59q-3-13 6.5-23t23.5-10q11 0 19 7.5t13 18.5q6 14 19.5 21t28.5 7q23 0 38.5-15.5T515-274q0-23-15.5-38.5T461-328H110q-13 0-21.5-8.5T80-358q0-13 8.5-21.5T110-388h351q48 0 81 33t33 81q0 48-33 81t-81 33ZM110-568q-13 0-21.5-8.5T80-598q0-13 8.5-21.5T110-628h513q32 0 54-22t22-54q0-32-22-54t-54-22q-23 0-42 12t-26 33q-4 11-12.5 19t-19.5 8q-14 0-22.5-9.5T495-740q11-45 46.5-72.5T623-840q57 0 96.5 39.5T759-704q0 57-39.5 96.5T623-568H110Zm670 321q-13 2-22.5-6.5T748-276q0-11 8-19.5t19-12.5q22-7 33.5-26t11.5-42q0-30-21-51t-51-21H110q-13 0-21.5-8.5T80-478q0-13 8.5-21.5T110-508h638q55 0 93.5 38.5T880-376q0 47-27.5 83T780-247Z",
    clock: "M513-492v-171q0-13-8.5-21.5T483-693q-13 0-21.5 8.5T453-663v183q0 6 2 11t6 10l144 149q9 10 22.5 9.5T650-310q9-9 9-22t-9-22L513-492ZM480-80q-82 0-155-31.5t-127.5-86Q143-252 111.5-325T80-480q0-82 31.5-155t86-127.5Q252-817 325-848.5T480-880q82 0 155 31.5t127.5 86Q817-708 848.5-635T880-480q0 82-31.5 155t-86 127.5Q708-143 635-111.5T480-80Zm0-400Zm0 340q140 0 240-100t100-240q0-140-100-240T480-820q-140 0-240 100T140-480q0 140 100 240t240 100Z",
    cover: "M160-180v-600q0-24.75 17.63-42.38Q195.25-840 220-840h520q24.75 0 42.38 17.62Q800-804.75 800-780v600h50q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H110q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32Q97.25-180 110-180h50Zm60-495h355v-105H220v105Zm0 165h355v-105H220v105Zm0 330h520v-270H635v88q14 8 22 21.5t8 30.5q0 24.86-17.6 42.43T604.9-250q-24.9 0-42.4-17.57T545-310q0-17 8-30.5t22-21.5v-88H220v270Zm415-495h105v-105H635v105Zm0 165h105v-105H635v105Z",
    fan: "M424-80q-51 0-77.5-30.5T320-180q0-26 11.5-50.5T367-271q22-14 36.5-37.5T425-373q-1 0-1-.5t-2-1.5l-116 41q-17 6-33 10t-33 4q-63 0-111.5-55T80-536q0-51 30.5-77.5T179-640q26 0 51 11.5t41 35.5q14 22 39.5 37.5T373-535q.67-1 1.33-2 .67-1 .67-2l-41-115q-6-17-10-33t-4-32q0-64 55-112.5T536-880q51 0 77.5 30.5T640-781q0 26-11.5 51T593-689q-26 17-40.5 45T536-586q1 1 1.5.5t1.5 1.5l115-43q17-6 32.5-9.5T719-640q81 0 121 67t40 149q0 51-32 77.5T777-320q-25 0-48.5-11.5T689-367q-14-22-37.5-36.5T587-426q-1 2-1.6 3.06-.6 1.06-1.4 1.94l42 115q6 16 10 30.5t4 30.5q1 65-54 115T424-80Zm56-340q25 0 42.5-17.5T540-480q0-25-17.5-42.5T480-540q-25 0-42.5 17.5T420-480q0 25 17.5 42.5T480-420Zm-58-165q12-5 26-9t28-6q8-45 29.5-81t54.5-58q10-7 15-17.5t5-24.5q0-16.42-10.5-27.71T536-820q-43 0-98.5 20.55-55.5 20.54-57.5 80.32 0 11.21 2.5 21.17T388-680l34 95ZM240-380q14 0 40-8l95-34q-8-14-11.5-28t-3.5-26q-45-8-81-29.5T221-560q-7-10-19-15t-23-5q-19 0-29 10.5T140-536q0 61.94 25.63 108.97Q191.25-380 240-380Zm184 240q53.13 0 104.57-23Q580-186 580-242q0-11-2-19t-6-19l-34-95q-13 6-26.5 10t-27.5 5q-8 45-29.5 81T400-221q-9 6-14.5 18.5T380-179q1 15 11 27t33 12Zm353-240q16.83 0 29.91-9.17Q820-398.33 820-424q0-44-20.5-99t-81.33-57q-11.17 0-20.67 2-9.5 2-17.5 5l-95 35q5 8 10 25.5t5 28.5q45 8 81 29.5t58 54.5q6 8 16.67 14 10.66 6 21.33 6ZM600-484ZM476-600ZM360-476Zm124 116Z",
    lock: "M220-80q-24.75 0-42.37-17.63Q160-115.25 160-140v-434q0-24.75 17.63-42.38Q195.25-634 220-634h70v-96q0-78.85 55.61-134.42Q401.21-920 480.11-920q78.89 0 134.39 55.58Q670-808.85 670-730v96h70q24.75 0 42.38 17.62Q800-598.75 800-574v434q0 24.75-17.62 42.37Q764.75-80 740-80H220Zm0-60h520v-434H220v434Zm314.5-162.03Q557-324.06 557-355q0-30-22.67-54.5t-54.5-24.5q-31.83 0-54.33 24.5t-22.5 55q0 30.5 22.67 52.5t54.5 22q31.83 0 54.33-22.03ZM350-634h260v-96q0-54.17-37.88-92.08-37.88-37.92-92-37.92T388-822.08q-38 37.91-38 92.08v96ZM220-140v-434 434Z",
    push: "M612-348q54-54 54-132t-54-132q-54-54-132-54t-132 54q-54 54-54 132t54 132q54 54 132 54t132-54ZM480-80q-82 0-155-31.5t-127.5-86Q143-252 111.5-325T80-480q0-83 31.5-156t86-127Q252-817 325-848.5T480-880q83 0 156 31.5T763-763q54 54 85.5 127T880-480q0 82-31.5 155T763-197.5q-54 54.5-127 86T480-80Zm0-60q142 0 241-99.5T820-480q0-142-99-241t-241-99q-141 0-240.5 99T140-480q0 141 99.5 240.5T480-140Z",
    list: "M320-620q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h490q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H320Zm0 170q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h490q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H320Zm0 170q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h490q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H320ZM150-620q-12 0-21-9t-9-21.5q0-12.5 9-21t21.5-8.5q12.5 0 21 8.62 8.5 8.63 8.5 21.38 0 12-8.62 21-8.63 9-21.38 9Zm0 170q-12 0-21-9t-9-21.5q0-12.5 9-21t21.5-8.5q12.5 0 21 8.62 8.5 8.63 8.5 21.38 0 12-8.62 21-8.63 9-21.38 9Zm0 170q-12 0-21-9t-9-21.5q0-12.5 9-21t21.5-8.5q12.5 0 21 8.62 8.5 8.63 8.5 21.38 0 12-8.62 21-8.63 9-21.38 9Z",
    slider: "M435.5-128.63Q427-137.25 427-150v-165q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v53h323q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H487v52q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63ZM150-202q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h187q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H150Zm165.5-174.63Q307-385.25 307-398v-52H150q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h157v-54q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v166q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63ZM457-450q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h353q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H457Zm144.5-173.63Q593-632.25 593-645v-165q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v52h157q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H653v53q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63ZM150-698q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h353q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H150Z",
    dot: "M140-480q0 63 21 117.5t58 99.5q8 10 8.5 22.5T219-219q-9 9-22.5 8.5T174-222q-45-52-69.5-117.5T80-480q0-75 24.5-140.5T174-738q9-11 22.5-11.5T219-741q9 9 8.5 21.5T219-697q-37 45-58 99.5T140-480Zm160 0q0 29 8.5 55.5T333-376q8 11 7.5 23.5T331-331q-9 9-21 8.5T290-333q-23-30-36.5-67.5T240-480q0-42 13.5-79.5T290-627q8-10 20.5-10.5T332-629q9 9 9.5 21.5T334-584q-16 22-25 48.5t-9 55.5Zm123.5 56.5Q400-447 400-480t23.5-56.5Q447-560 480-560t56.5 23.5Q560-513 560-480t-23.5 56.5Q513-400 480-400t-56.5-23.5ZM660-480q0-29-8.5-55.5T627-584q-8-11-7.5-23.5T629-629q9-9 21-8.5t20 10.5q23 30 36.5 67.5T720-480q0 42-13.5 78.5T670-334q-8 10-20.5 10.5T628-332q-9-9-9.5-21t7.5-23q16-22 25-48.5t9-55.5Zm160 0q0-63-21-117.5T741-697q-8-10-8.5-23t8.5-22q9-9 23-8t22 12q45 53 69.5 118.5T880-480q0 74-24.5 139.5T786-222q-8 11-22 11.5t-23-8.5q-9-9-8.5-21.5T741-263q37-45 58-99.5T820-480Z",
    search: "M378-329q-108.16 0-183.08-75Q120-479 120-585t75-181q75-75 181.5-75t181 75Q632-691 632-584.85 632-542 618-502q-14 40-42 75l242 240q9 8.56 9 21.78T818-143q-9 9-22.22 9-13.22 0-21.78-9L533-384q-30 26-69.96 40.5Q423.08-329 378-329Zm-1-60q81.25 0 138.13-57.5Q572-504 572-585t-56.87-138.5Q458.25-781 377-781q-82.08 0-139.54 57.5Q180-666 180-585t57.46 138.5Q294.92-389 377-389Z",
    scan: "M460-141 46-554q-9-9-13.5-21T29-599q1-12 6-23.5T50-642q91-76 201.5-117T480-800q120 0 231.5 42T914-639q9 8 13.5 18.5T933-599q1 11-3 22t-13 20q-91-81-200-132t-237-51q-115 0-215 42T88-594l413 413q8 8 8 20t-8 20q-8 8-20.5 8t-20.5-8Zm391-48-88-88q-18 13-39 20t-44 7q-62 0-106-44t-44-106q0-62 44-106t106-44q62 0 106 44t44 106q0 23-6.5 44T803-321l90 90q9 9 9 21t-9 21q-9 9-21 9t-21-9ZM743.5-336.5Q770-363 770-400t-26.5-63.5Q717-490 680-490t-63.5 26.5Q590-437 590-400t26.5 63.5Q643-310 680-310t63.5-26.5ZM480-161Z",
    resident: "M730-530H630q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h100v-100q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v100h100q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H790v100q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63-8.5-8.62-8.5-21.37v-100Zm-478 7q-42-42-42-108t42-108q42-42 108-42t108 42q42 42 42 108t-42 108q-42 42-108 42t-108-42ZM40-220v-34q0-35 17.5-63.5T108-360q75-33 133.34-46.5t118.5-13.5Q420-420 478-406.5T611-360q33 15 51 43t18 63v34q0 24.75-17.62 42.37Q644.75-160 620-160H100q-24.75 0-42.37-17.63Q40-195.25 40-220Zm60 0h520v-34q0-16-9-30.5T587-306q-71-33-120-43.5T360-360q-58 0-107.5 10.5T132-306q-15 7-23.5 21.5T100-254v34Zm324.5-346.5Q450-592 450-631t-25.5-64.5Q399-721 360-721t-64.5 25.5Q270-670 270-631t25.5 64.5Q321-541 360-541t64.5-25.5ZM360-631Zm0 411Z",
    tag: "M863-404 557-97q-9 8.5-20.25 12.75T514.25-80Q503-80 492-84.5T472-97L98-472q-8-8-13-18.96-5-10.95-5-23.04v-306q0-24.75 17.63-42.38Q115.25-880 140-880h307q12.07 0 23.39 4.87Q481.7-870.25 490-862l373 373q9.39 9 13.7 20.25 4.3 11.25 4.3 22.5t-4.5 22.75Q872-412 863-404ZM516-138l306-307-375-375H140v304l376 378ZM245-664q21 0 36.5-15.5T297-716q0-21-15.5-36.5T245-768q-21 0-36.5 15.5T193-716q0 21 15.5 36.5T245-664Zm236 185Z",
    add: "M450-450H230q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h220v-220q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v220h220q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H510v220q0 12.75-8.68 21.37-8.67 8.63-21.5 8.63-12.82 0-21.32-8.63-8.5-8.62-8.5-21.37v-220Z",
    addAll: "M561.5-386.63q8.5-8.62 8.5-21.37v-102h102q12.75 0 21.38-8.68 8.62-8.67 8.62-21.5 0-12.82-8.62-21.32-8.63-8.5-21.38-8.5H570v-102q0-12.75-8.68-21.38-8.67-8.62-21.5-8.62-12.82 0-21.32 8.62-8.5 8.63-8.5 21.38v102H408q-12.75 0-21.37 8.68-8.63 8.67-8.63 21.5 0 12.82 8.63 21.32 8.62 8.5 21.37 8.5h102v102q0 12.75 8.68 21.37 8.67 8.63 21.5 8.63 12.82 0 21.32-8.63ZM260-200q-24 0-42-18t-18-42v-560q0-24 18-42t42-18h560q24 0 42 18t18 42v560q0 24-18 42t-42 18H260Zm0-60h560v-560H260v560ZM140-80q-24 0-42-18t-18-42v-590q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v590h590q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32Q742.75-80 730-80H140Zm120-740v560-560Z",
    ignore: "M600-620q29 29 42.5 71.5T647-464q0 13-8.5 21.5T617-434q-13 0-21.5-8.5T587-464q11-34 2.5-64.5T559-580q-21-22-52-30t-64 3q-13 0-21.5-8.5T413-637q0-13 8.5-21.5T443-667q42-9 85 4.5t72 42.5ZM490-740q-32 0-64 3t-63 13q-12 4-24-1t-17-16q-5-11 0-22.5t16-15.5q35-11 72-16t75-5q137 0 249.5 75.5T907-526q3 6 5 12.5t2 13.5q0 7-1.5 13.5T908-474q-23 49-55 90.5T779-307q-9 8-20 5.5T741-313q-7-9-5.5-20t10.5-19q36-30 65-66.5t46-81.5q-49-109-148-174.5T490-740Zm-10 540q-136 0-247.5-76T55-472q-4-7-5.5-13.5T48-500q0-8 2-14.5t5-13.5q24-48 55.5-90.5T182-696L77-801q-9-9-8.5-21t8.5-21q9-9 21.5-9t21.5 9l716 716q8 8 8 19.5T836-87q-8 10-20.5 10T794-86L648-229q-41 15-83 22t-85 7ZM223-654q-41 29-72 68t-49 86q52 112 156.5 176T488-260q29 0 58-1.5t55-14.5l-64-64q-14 6-28.5 8t-28.5 2q-71 0-120.5-49.5T310-500q0-14 2.5-28.5T320-557l-97-97Zm305 142Zm-116 58Z",
    offer: "M600.5-379.62q49.5-49.62 49.5-120.5T600.38-620.5Q550.76-670 479.88-670T359.5-620.38Q310-570.76 310-499.88t49.62 120.38q49.62 49.5 120.5 49.5t120.38-49.62Zm-200-41.12q-32.5-32.73-32.5-79.5 0-46.76 32.74-79.26 32.73-32.5 79.5-32.5 46.76 0 79.26 32.74 32.5 32.73 32.5 79.5 0 46.76-32.74 79.26-32.73 32.5-79.5 32.5-46.76 0-79.26-32.74ZM234.5-276Q124-352 57-470q-4-7.13-6-14.65-2-7.52-2-15.43 0-7.92 2-15.38 2-7.47 6-14.54 67-118 177.5-194T480-800q135 0 245.5 76T903-530q4 7.12 6 14.65 2 7.52 2 15.43 0 7.92-2 15.38-2 7.47-6 14.54-67 118-177.5 194T480-200q-135 0-245.5-76ZM480-500Zm222.5 174.5Q804-391 857-500q-53-109-154.33-174.5Q601.34-740 480.17-740T257.5-674.5Q156-609 102-500q54 109 155.33 174.5Q358.66-260 479.83-260t222.67-65.5Z",
    done: "m421-389-98-98q-9-9-22-9t-23 10q-9 9-9 22t9 22l122 123q9 9 21 9t21-9l239-239q10-10 10-23t-10-23q-10-9-23.5-8.5T635-603L421-389Zm59 309q-82 0-155-31.5t-127.5-86Q143-252 111.5-325T80-480q0-83 31.5-156t86-127Q252-817 325-848.5T480-880q83 0 156 31.5T763-763q54 54 85.5 127T880-480q0 82-31.5 155T763-197.5q-54 54.5-127 86T480-80Zm0-60q142 0 241-99.5T820-480q0-142-99-241t-241-99q-141 0-240.5 99T140-480q0 141 99.5 240.5T480-140Zm0-340Z",
    error: "M503.5-289.48q9.5-9.48 9.5-23.5t-9.48-23.52q-9.48-9.5-23.5-9.5t-23.52 9.48q-9.5 9.48-9.5 23.5t9.48 23.52q9.48 9.5 23.5 9.5t23.52-9.48Zm1-152.15q8.5-8.62 8.5-21.37v-193q0-12.75-8.68-21.38-8.67-8.62-21.5-8.62-12.82 0-21.32 8.62-8.5 8.63-8.5 21.38v193q0 12.75 8.68 21.37 8.67 8.63 21.5 8.63 12.82 0 21.32-8.63ZM480.27-80q-82.74 0-155.5-31.5Q252-143 197.5-197.5t-86-127.34Q80-397.68 80-480.5t31.5-155.66Q143-709 197.5-763t127.34-85.5Q397.68-880 480.5-880t155.66 31.5Q709-817 763-763t85.5 127Q880-563 880-480.27q0 82.74-31.5 155.5Q817-252 763-197.68q-54 54.31-127 86Q563-80 480.27-80Zm.23-60Q622-140 721-239.5t99-241Q820-622 721.19-721T480-820q-141 0-240.5 98.81T140-480q0 141 99.5 240.5t241 99.5Zm-.5-340Z",
    warn: "M92-120q-9 0-15.5-4T66-135q-4-7-4.5-14.5T66-165l388-670q5-8 11.5-11.5T480-850q8 0 14.5 3.5T506-835l388 670q5 8 4.5 15.5T894-135q-4 7-10.5 11t-15.5 4H92Zm52-60h672L480-760 144-180Zm361.5-65.5Q514-254 514-267t-8.5-21.5Q497-297 484-297t-21.5 8.5Q454-280 454-267t8.5 21.5Q471-237 484-237t21.5-8.5Zm0-111Q514-365 514-378v-164q0-13-8.5-21.5T484-572q-13 0-21.5 8.5T454-542v164q0 13 8.5 21.5T484-348q13 0 21.5-8.5ZM480-470Z",
    down: "M469-358q-5-2-10-7L261-563q-9-9-8.5-21.5T262-606q9-9 21.5-9t21.5 9l175 176 176-176q9-9 21-8.5t21 9.5q9 9 9 21.5t-9 21.5L501-365q-5 5-10 7t-11 2q-6 0-11-2Z",
    up: "M480-554 304-378q-9 9-21 8.5t-21-9.5q-9-9-9-21.5t9-21.5l197-197q9-9 21-9t21 9l198 198q9 9 9 21t-9 21q-9 9-21.5 9t-21.5-9L480-554Z",
    open: "M686-450H190q-13 0-21.5-8.5T160-480q0-13 8.5-21.5T190-510h496L459-737q-9-9-9-21t9-21q9-9 21-9t21 9l278 278q5 5 7 10t2 11q0 6-2 11t-7 10L501-181q-9 9-21 9t-21-9q-9-9-9-21t9-21l227-227Z",
    again: "M339.5-108Q274-136 225-185t-77-114.5Q120-365 120-440q0-13 8.5-21.5T150-470q13 0 21.5 8.5T180-440q0 125 87.5 212.5T480-140q125 0 212.5-87.5T780-440q0-125-85-212.5T485-740h-22l52 52q9 9 9 21t-9 21q-9 9-21 9t-21-9L368-751q-9-9-9-21t9-21l106-106q8-8 20.5-8t20.5 8q8 8 8 20.5t-8 20.5l-58 58h23q75 0 140.5 28T735-695q49 49 77 114.5T840-440q0 75-28 140.5T735-185q-49 49-114.5 77T480-80q-75 0-140.5-28Z",
    stop: "M360-330h240q12.75 0 21.38-8.63Q630-347.25 630-360v-240q0-12.75-8.62-21.38Q612.75-630 600-630H360q-12.75 0-21.37 8.62Q330-612.75 330-600v240q0 12.75 8.63 21.37Q347.25-330 360-330ZM480.27-80q-82.74 0-155.5-31.5Q252-143 197.5-197.5t-86-127.34Q80-397.68 80-480.5t31.5-155.66Q143-709 197.5-763t127.34-85.5Q397.68-880 480.5-880t155.66 31.5Q709-817 763-763t85.5 127Q880-563 880-480.27q0 82.74-31.5 155.5Q817-252 763-197.68q-54 54.31-127 86Q563-80 480.27-80Zm.23-60Q622-140 721-239.5t99-241Q820-622 721.19-721T480-820q-141 0-240.5 98.81T140-480q0 141 99.5 240.5t241 99.5Zm-.5-340Z",
    hub: "M153-73q-33-33-33-81t33.25-81q33.25-33 80.75-33 14 0 24.5 2.5T280-258l85-106q-19-23-29-52.5t-5-61.5l-121-41q-15 25-39.5 39T114-466q-47.5 0-80.75-33.25T0-580q0-47.5 33.25-80.75T114-694q47.5 0 80.75 33.25T228-580v4l122 42q18-32 43.5-49t56.5-24v-129q-39-11-61.5-43T366-846q0-47.5 33-80.75T480-960q48 0 81 33.25T594-846q0 35-23 67t-61 43v129q31 7 57 24t44 49l121-42v-4q0-47.5 33.25-80.75T846-694q47.5 0 80.75 33T960-580q0 48-33.25 81T846-466q-32 0-57-14t-39-39l-121 41q5 32-4.5 61.5T595-364l85 106q11-5 21.5-7.5t24.06-2.5Q774-268 807-235t33 81q0 48-33 81t-81 33q-48 0-81-33.25T612-154q0-20 5.5-36t15.5-31l-85-106q-32.13 17-68.56 17Q443-310 411-327l-84 107q10 15 15.5 30.5T348-154q0 47.5-33 80.75T234-40q-48 0-81-33Zm-38.96-453q22.96 0 38.46-15.54 15.5-15.53 15.5-38.5 0-22.96-15.54-38.46-15.53-15.5-38.5-15.5Q91-634 75.5-618.46 60-602.93 60-579.96 60-557 75.54-541.5q15.53 15.5 38.5 15.5ZM272.5-115.54q15.5-15.53 15.5-38.5 0-22.96-15.54-38.46-15.53-15.5-38.5-15.5-22.96 0-38.46 15.54-15.5 15.53-15.5 38.5 0 22.96 15.54 38.46 15.53 15.5 38.5 15.5 22.96 0 38.46-15.54Zm246-692q15.5-15.53 15.5-38.5 0-22.96-15.54-38.46-15.53-15.5-38.5-15.5-22.96 0-38.46 15.54-15.5 15.53-15.5 38.5 0 22.96 15.54 38.46 15.53 15.5 38.5 15.5 22.96 0 38.46-15.54ZM480.5-370q37.5 0 63.5-26.5t26-64q0-37.5-26.1-63.5T480-550q-37 0-63.5 26.1T390-460q0 37 26.5 63.5t64 26.5Zm284 254.46q15.5-15.53 15.5-38.5 0-22.96-15.54-38.46-15.53-15.5-38.5-15.5-22.96 0-38.46 15.54-15.5 15.53-15.5 38.5 0 22.96 15.54 38.46 15.53 15.5 38.5 15.5 22.96 0 38.46-15.54Zm120-426q15.5-15.53 15.5-38.5 0-22.96-15.54-38.46-15.53-15.5-38.5-15.5-22.96 0-38.46 15.54-15.5 15.53-15.5 38.5 0 22.96 15.54 38.46 15.53 15.5 38.5 15.5 22.96 0 38.46-15.54ZM480-846ZM114-580Zm366 120Zm366-120ZM234-154Zm492 0Z",
    ha: "M180-180h560v-173q0-9 4.5-16t12.5-11l24-11q19-8 30.5-27t11.5-40q0-21.43-11.5-39.72Q800-516 781-525l-24-11q-8.13-3.75-12.57-10.88Q740-554 740-563v-177H564q-10.66 0-18.83-7-8.17-7-10.17-18.33L530-791q-5-27-24.67-45.5-19.68-18.5-45.91-18.5Q432-855 412-836.5T387-791l-5 25.67Q380-754 371.83-747q-8.17 7-18.83 7H181v110q55 20 89 66.78t34 105.5q0 59.72-34 107.22T180-287v107Zm11 60q-29 0-50-21t-21-51v-121q0-8 5-13t13-7q45-9 75.5-43.08T244-458q0-48.03-30-82.52Q184-575 139-583q-8-2-13-7t-5-13v-126q0-30 20.5-50.5T192-800h136q6.63-48.88 43.58-81.94Q408.53-915 458.74-915q49.26 0 86.45 33.06Q582.37-848.88 590-800h139q30 0 50.5 20.5T800-729v147q38 18 60.5 49.5T883-458q0 43-22.5 75T800-334v142q0 30-20.5 51T729-120H191Zm311-338Z",
    settings: "M421-80q-14 0-25-9t-13-23l-15-94q-19-7-40-19t-37-25l-86 40q-14 6-28 1.5T155-226L97-330q-8-13-4.5-27t15.5-23l80-59q-2-9-2.5-20.5T185-480q0-9 .5-20.5T188-521l-80-59q-12-9-15.5-23t4.5-27l58-104q8-13 22-17.5t28 1.5l86 40q16-13 37-25t40-18l15-95q2-14 13-23t25-9h118q14 0 25 9t13 23l15 94q19 7 40.5 18.5T669-710l86-40q14-6 27.5-1.5T804-734l59 104q8 13 4.5 27.5T852-580l-80 57q2 10 2.5 21.5t.5 21.5q0 10-.5 21t-2.5 21l80 58q12 8 15.5 22.5T863-330l-58 104q-8 13-22 17.5t-28-1.5l-86-40q-16 13-36.5 25.5T592-206l-15 94q-2 14-13 23t-25 9H421Zm15-60h88l14-112q33-8 62.5-25t53.5-41l106 46 40-72-94-69q4-17 6.5-33.5T715-480q0-17-2-33.5t-7-33.5l94-69-40-72-106 46q-23-26-52-43.5T538-708l-14-112h-88l-14 112q-34 7-63.5 24T306-642l-106-46-40 72 94 69q-4 17-6.5 33.5T245-480q0 17 2.5 33.5T254-413l-94 69 40 72 106-46q24 24 53.5 41t62.5 25l14 112Zm44-210q54 0 92-38t38-92q0-54-38-92t-92-38q-54 0-92 38t-38 92q0 54 38 92t92 38Zm0-130Z",
    swap: "m194-323 100 100q9 9 9 21t-9 21q-9 9-21 9t-21-9L101-332q-5-5-7-10t-2-11q0-6 2-11t7-10l151-151q9-9 21-9t21 9q9 9 9 21t-9 21L194-383h286q13 0 21.5 8.5T510-353q0 13-8.5 21.5T480-323H194Zm572-254H480q-13 0-21.5-8.5T450-607q0-13 8.5-21.5T480-637h286L666-737q-9-9-9-21t9-21q9-9 21-9t21 9l151 151q5 5 7 10t2 11q0 6-2 11t-7 10L708-435q-9 9-21 9t-21-9q-9-9-9-21t9-21l100-100Z",
    light: "M422.5-103.5Q399-127 399-161h162q0 34-23.5 57.5T480-80q-34 0-57.5-23.5ZM348-223q-13 0-21.5-8.5T318-253q0-13 8.5-21.5T348-283h264q13 0 21.5 8.5T642-253q0 13-8.5 21.5T612-223H348Zm-25-121q-66-43-104.5-107.5T180-597q0-122 89-211t211-89q122 0 211 89t89 211q0 81-38 145.5T637-344H323Zm22-60h271q48-32 76-83t28-110q0-99-70.5-169.5T480-837q-99 0-169.5 70.5T240-597q0 59 28 110t77 83Zm135 0Z",
    heart: "M480-735q42-54 89-79.5T670-840q89 0 149.5 60.5T880-629q0 8 .5 15t-.5 15q0 13-9.5 21.5T848-569q-13 0-22-9.5t-9-22.5q1-7 2-13.5t1-14.5q0-66-42-108.5T670-780q-48 0-88.5 27.5T513-677q-5 10-14.5 14.5T479-658q-10 0-19-5t-14-15q-27-48-68-75t-88-27q-66 0-108 42.5T140-629q0 8 1 14.5t2 13.5q0 13-9 22.5t-22 9.5q-13 0-22.5-8.5T80-599q-1-8-.5-15t.5-15q0-90 60.5-150.5T290-840q57 0 105.5 27t84.5 78Zm0 607q-11 0-21.5-3.5T440-143q-64-59-114.5-107.5T236-341q-10-11-8-22t10-19q8-8 19.5-9t20.5 9q38 40 87.5 88T480-186q65-60 114-108t87-88q9-10 20.5-8.5T721-381q8 8 10 19.5t-8 22.5q-38 42-89 89.5T520-143q-8 8-18.5 11.5T480-128Zm-38-202q9 0 16-5.5t10-14.5l61-181 46 68q5 6 11 9.5t14 3.5h280q13 0 21.5-8.5T910-480q0-13-8.5-21.5T880-510H617l-72-106q-5-7-12-10t-15-3q-9 0-16.5 5.5T491-609l-60 181-47-69q-5-6-10.5-9.5T360-510H80q-13 0-21.5 8.5T50-480q0 13 8.5 21.5T80-450h262l72 107q5 7 12.5 10t15.5 3Zm38-153Z",
    speaker: "M700-80H260q-24.75 0-42.37-17.63Q200-115.25 200-140v-680q0-24.75 17.63-42.38Q235.25-880 260-880h440q24.75 0 42.38 17.62Q760-844.75 760-820v680q0 24.75-17.62 42.37Q724.75-80 700-80Zm0-60v-680H260v680h440ZM535-626q22-22 22-54t-22-54q-22-22-54-22t-54 22q-22 22-22 54t22 54q22 22 54 22t54-22Zm61.5 382.5Q644-291 644-360t-47.5-116.5Q549-524 480-524t-116.5 47.5Q316-429 316-360t47.5 116.5Q411-196 480-196t116.5-47.5Zm-190-43.07q-30.5-30.57-30.5-73.5t30.57-73.43q30.57-30.5 73.5-30.5t73.43 30.57q30.5 30.57 30.5 73.5t-30.57 73.43q-30.57 30.5-73.5 30.5t-73.43-30.57ZM260-820v680-680Z",
    tooth: "M680-875q66 0 113 47t47 113q0 11-1.5 29.5T834-643l-55 403q-5 41-36 63.5T677-154q-21 0-41-9t-34-29L495-348q-2-3-6.5-5t-9.5-2q-2 0-16 9L359-195q-14 21-35 31t-43 10q-35 0-65.5-22.5T180-241l-54-402q-3-24-4.5-42.5T120-715q0-66 47-113t113-47q36 0 57.5 9.5T379-845q20 11 42.5 20.5T480-815q36 0 58.5-9.5T581-845q20-11 42-20.5t57-9.5Zm0 60q-23 0-40 7t-35 18q-32 18-59.5 26.5T480-755q-38 0-65-8.5T356-790q-18-11-35.5-18t-40.5-7q-42 0-71 29t-29 71q0 8 1 24t4 37l55 404q2 17 14.5 26t26.5 9q9 0 17-4.5t14-12.5l101-148q12-17 30-26t37-9q19 0 36.5 9t29.5 26l103 151q5 8 13 11.5t16 3.5q14 0 26.5-9.5T719-248l56-406q3-21 4-37t1-24q0-42-29-71t-71-29ZM480-515Z",
    router: "M180-120q-24 0-42-18t-18-42v-204q0-24 18-42t42-18h436v-146q0-12.75 8.68-21.38 8.67-8.62 21.5-8.62 12.82 0 21.32 8.62 8.5 8.63 8.5 21.38v146h104q24 0 42 18t18 42v204q0 24-18 42t-42 18H180Zm0-60h600v-204H180v204Zm132-72.11q12-12.1 12-30Q324-300 311.89-312q-12.1-12-30-12Q264-324 252-311.89q-12 12.1-12 30Q240-264 252.11-252q12.1 12 30 12Q300-240 312-252.11Zm148 0q12-12.1 12-30Q472-300 459.89-312q-12.1-12-30-12Q412-324 400-311.89q-12 12.1-12 30Q388-264 400.11-252q12.1 12 30 12Q448-240 460-252.11Zm148 0q12-12.1 12-30Q620-300 607.89-312q-12.1-12-30-12Q560-324 548-311.89q-12 12.1-12 30Q536-264 548.11-252q12.1 12 30 12Q596-240 608-252.11ZM646-700q-15 0-29.5 4T589-684q-11.43 6-23.21 5-11.79-1-19.79-9-9-9-9-20.5t10-18.5q21.3-15.89 46.15-24.44Q618-760 645.96-760q29.04 0 54.04 9t46 25q9 7 9 18.5t-8 19.5q-8 8-20.5 9t-23.5-5q-12.15-8-26.57-12-14.43-4-30.43-4Zm-80.5-107Q529-794 503-773q-10 8-22.5 8t-21.5-9q-9-9-8.5-22t10.5-21q34-26 81.5-44.5T646-880q56 0 103.5 18.5T831-817q10 8 10.5 21t-8.5 22q-9 9-21.5 8.5T788-774q-26-20-62-33t-80-13q-44 0-80.5 13ZM180-180v-204 204Z",
    found: "M211-220q47 0 78.5-31.5T321-330q0-26.06-12-51.03Q297-406 273-422l-32-21v-267q0-13.5-8.25-21.75T211-740q-13.5 0-21.75 8.25T181-710v267l-32 21q-24 16.53-36 40.76-12 24.24-12 51.64 0 46.03 31.9 77.82Q164.8-220 211-220Zm0 60q-72 0-121-49.04-49-49.03-49-120.7 0-45.26 22-82.5T121-473v-237q0-37.8 26.14-63.9t64-26.1Q249-800 275-773.9t26 63.9v237q36 23.52 58 60.76 22 37.24 22 82.5 0 70.73-49.58 120.23Q281.83-160 211-160Zm340-200q-45-32-78-83.5T440-560q0-99 70.5-169.5T680-800q101 0 170.5 70T920-560q0 65-33 116.5T809-360H551Zm21-60h216q30-23 51-62.5t21-77.5q0-75-52-127.5T680-740q-74.25 0-127.12 52.87Q500-634.25 500-560q0 38 21 77.5t51 62.5Zm108 260q-18 0-31.5-11.5T631-200h98q-4 17-17.5 28.5T680-160Zm-80-80q-12.75 0-21.37-8.68-8.63-8.67-8.63-21.5 0-12.82 8.63-21.32 8.62-8.5 21.37-8.5h160q12.75 0 21.38 8.68 8.62 8.67 8.62 21.5 0 12.82-8.62 21.32-8.63 8.5-21.38 8.5H600Zm-389-90Zm469-250Z"
  };

  function icon(name) {
    return '<svg class="fdIc" viewBox="0 -960 960 960" aria-hidden="true"><path d="' + (ICONS[name] || ICONS.dot) + '"/></svg>';
  }
  function button(cls, name, text, more) {
    return '<button type="button" class="fdBtn ' + cls + '"' + (more || "") + ">" + (name == "busy" ? '<span class="fdSpin"></span>' : icon(name)) + esc(text) + "</button>";
  }

  /* battery or mains and signal next to the title */
  function health(x) {
    if (!x) return "";
    var h = (x.battery ? "<span>" + icon("batt") + esc(x.battery) + "</span>" : "") +
      (x.power ? "<span>" + icon("plug") + esc(x.power) + "</span>" : "") +
      (x.signal ? '<span title="Signal">' + icon("sig") + esc(x.signal) + "</span>" : "");
    return h ? '<span class="fdHealth">' + h + "</span>" : "";
  }

  /* what it can do, and the button to all its values */
  function chips(x, open) {
    if (!x) return "";
    return '<div class="fdChips">' + (x.chips || []).map(function (c) {
      /* the value if known, otherwise what it can do */
      var text = !c.value ? esc(c.label) : (c.icon == "power" ? esc(c.value) : '<b style="font-weight:600">' + esc(c.value) + "</b>");
      return '<span class="fdChip" title="' + esc(c.label + (c.range ? " (" + c.range + ")" : "")) + '">' + icon(c.icon) + text + "</span>";
    }).join("") + (x.more ? '<span class="fdChip fdMoreChip">+' + x.more + "</span>" : "") +
      button("fdToggle", open ? "up" : "down", open ? tr("Less", "Weniger") : "Details", ' aria-expanded="' + !!open + '"') + "</div>";
  }

  var GROUPS = { "Can do": "Kann", Measures: "Misst", Status: "Status", Settings: "Einstellungen" };

  function ago(t) {
    var s = Math.max(0, Math.round(Date.now() / 1000 - t));
    if (s < 60) return tr("just now", "gerade eben");
    var text = s < 3600 ? Math.round(s / 60) + " min" : Math.round(s / 3600) + " h";
    return tr(text + " ago", "vor " + text);
  }

  function detailsHtml(x) {
    var html = (x.groups || []).map(function (g) {
      return '<div class="fdGrp"><h4>' + esc(german && GROUPS[g.title] || g.title) + "</h4>" + g.items.map(function (i) {
        return '<div class="fdRow">' + icon(i.icon) + '<span class="fdK">' + esc(i.label) + "</span>" +
          (i.range ? '<span class="fdR">' + esc(i.range) + "</span>" : "") +
          (i.value ? '<span class="fdV">' + esc(i.value) + "</span>" : "") + "</div>";
      }).join("") + (g.title == "Status" && x.last_message ?
        '<div class="fdRow">' + icon("clock") + '<span class="fdK">' + tr("Last message", "Letzte Nachricht") + '</span><span class="fdV">' + ago(x.last_message) + "</span></div>" : "") +
        "</div>";
    }).join("");
    var dv = x.device || {};
    /* the description is in the model line already */
    var lines = [[dv.manufacturer, dv.model].filter(Boolean).join(" · "),
      [dv.via ? "via " + dv.via : "", dv.firmware ? "Firmware " + dv.firmware : ""].filter(Boolean).join(" · ")].filter(Boolean);
    if (lines.length) html += '<div class="fdGrp"><h4>' + tr("Device", "Gerät") + '</h4><div class="fdSmall">' + lines.map(esc).join("<br>") + "</div></div>";
    var cmds = x.commands || [];
    html += '<div class="fdFhem"><b>In FHEM:</b> MQTT2_DEVICE ' + (cmds.length ? tr("with the commands ", "mit den Befehlen ") + esc(cmds.join(", ")) :
      tr("that only reports values, no commands", "das nur Werte meldet, ohne Befehle")) +
      tr(". Values appear as readings as soon as the device sends them.", ". Werte erscheinen als Readings, sobald das Gerät sie sendet.") + "</div>";
    return '<div class="fdDet">' + html + "</div>";
  }

  /* model line: manufacturer and description of Zigbee2MQTT if known */
  function infoLine(d) {
    var dv = (d.details || {}).device || {};
    if (dv.description) return [dv.manufacturer, dv.description].filter(Boolean).join(" ");
    var info = [d.kind, d.model, d.ip].filter(function (x) { return x && x != d.title; });
    return info.join(" · ");
  }

  /* symbols of modules without a logo */
  var MODULE_ICONS = { ble_fitness: "heart", bose_soundtouch: "speaker", oralb: "tooth", smlight_ble_proxy: "router" };
  /* MQTT devices: the symbol of what they are */
  var KIND_ICONS = [["ctemp", "light"], ["palette", "light"], ["cover", "cover"], ["lock", "lock"], ["fan", "fan"], ["alarm", "alarm"],
    ["door", "door"], ["walk", "walk"], ["power", "plug"], ["therm", "therm"], ["drop", "drop"], ["push", "push"]];
  function symbol(d) {
    if (d.ha) return "ha";
    if (MODULE_ICONS[d.module]) return MODULE_ICONS[d.module];
    var has = {};
    ((d.details || {}).groups || []).forEach(function (g) { g.items.forEach(function (i) { has[i.icon] = 1; }); });
    if (has.power && has.sun) return "light";
    var kind = KIND_ICONS.filter(function (k) { return has[k[0]]; })[0];
    return kind ? kind[1] : "found";
  }

  function logo(d) {
    /* Home Assistant's own collection, the symbol stays without internet */
    var src = d.ha ? "https://brands.home-assistant.io/" + encodeURIComponent(d.ha) + "/icon.png" : d.logo ? base + d.logo : "";
    if (!src) return '<span class="fdLogo">' + icon(symbol(d)) + "</span>";
    return '<span class="fdLogo"><img src="' + src + '" alt="" loading="lazy" referrerpolicy="no-referrer" ' +
      'onerror="this.nextSibling.removeAttribute(\'hidden\');this.remove()">' + icon(symbol(d)).replace("<svg", "<svg hidden") + "</span>";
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
      icon("hub") + '<div class="fdZbText"></div><div class="fdBtns">' +
      button("fdZbBtn", on ? "stop" : "add", on ? tr("Stop pairing", "Anlernen beenden") : tr("Start pairing", "Anlernen starten")) +
      '</div><div class="fdErr"></div>');
    var text = box.find(".fdZbText"), btn = box.find(".fdZbBtn");
    if (!on) {
      text.html("<b>Zigbee2MQTT</b> " + tr("is running. Add new Zigbee devices:", "läuft. Neue Zigbee-Geräte anlernen:"));
    } else {
      var tick = function () {
        var left = z.until ? Math.max(0, Math.round(z.until - Date.now() / 1000)) : null;
        var time = left === null ? "" : " (" + Math.floor(left / 60) + ":" + ("0" + left % 60).slice(-2) + ")";
        text.html("<b>" + tr("Pairing is on", "Anlernen läuft") + esc(time) + "</b><br>" +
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
      logo(d) + '<div class="fdBody"><div class="fdTop"><span class="fdTitle">' + esc(d.title) + "</span>" + health(x) + "</div>" +
      '<div class="fdInfo">' + esc(infoLine(d)) + "</div>" + chips(x, st.open) + (x && st.open ? detailsHtml(x) : "");
    if (!st.created && (d.status == "exists" || d.status == "created")) {
      /* in FHEM already: link to the device, MQTT devices can be set up again */
      html += '<div class="fdDone">' + icon("done") + (st.recreated ? tr("set up again", "neu eingerichtet") : tr("in FHEM", "in FHEM")) +
        (d.device ? ": " + deviceLink(d.device) : "") + "</div>";
      if (d.can_recreate && d.device) {
        html += '<div class="fdBtns">' + button("fdGrey fdRecreate", st.busy ? "busy" : "again", tr("Set up again", "Neu einrichten"), ' title="' +
          tr("Readings, commands, state, alias and icon like a new device. The name and the other attributes (room, group...) stay.",
            "Readings, Befehle, state, alias und icon wie bei einem neuen Gerät. Der Name und die anderen Attribute (Raum, Gruppe ...) bleiben.") + '"') + "</div>" +
          (st.error ? '<div class="fdErr">' + esc(st.error) + "</div>" : "");
      }
      return html + "</div></div>";
    }
    html += (d.deleted && !st.created ? '<div class="fdHint">' + tr("Deleted in FHEM, Create sets it up again.", "In FHEM gelöscht, Anlegen richtet es wieder ein.") + "</div>" : "") +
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
      return html + '<div class="fdDone">' + icon("done") + esc(done) + "</div>" + (st.device ? openButton(st.device) : "") + "</div></div>";
    }
    if (d.status == "ignored") {
      return html + '<div class="fdBtns">' + button("fdGrey fdUnignore", "offer", tr("Offer again", "Wieder anbieten")) + "</div></div></div>";
    }
    (d.params || []).forEach(function (p, j) {
      html += "<label>" + esc(p.label) + (p.optional ? ' <span style="font-weight:normal;opacity:0.6">(optional)</span>' : "") +
        '<input type="' + (p.secret ? "password" : "text") + '" class="fdParam" data-id="' + attr(d.id) + '" data-j="' + j + '" placeholder="' + esc(p.placeholder) + '"' +
        (p.help ? ' title="' + esc(p.help) + '"' : "") + "></label>";
    });
    var label = d.action == "installer" ? tr("Set up...", "Einrichten...") : d.replaces ? tr("Switch over", "Umsteigen") :
      d.ha ? tr("Add", "Hinzufügen") : tr("Create", "Anlegen");
    html += (st.error ? '<div class="fdErr">' + esc(st.error) + "</div>" : "") + '<div class="fdBtns">' +
      button("fdCreate", st.busy ? "busy" : d.action == "installer" ? "settings" : d.replaces ? "swap" : "add", label, st.busy ? " disabled" : "") +
      button("fdGrey fdIgnore", "ignore", tr("Ignore", "Ignorieren")) + "</div>";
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
    if (!search.length) {
      search = $('<div class="fdSearch">' + icon("search") + '<input type="text" placeholder="' + tr("Search (name, type, IP...)", "Suchen (Name, Art, IP...)") + '"></div>');
      search.find("input").val(filter);
      results = $('<div class="fdResults"></div>');
      container.empty().append(search, results);
      search.find("input").on("input", function () {
        filter = $(this).val().trim();
        render(container, empty);
      });
    }
    var open = {};
    results.find("details.fdMore").each(function () { open[$(this).data("s")] = this.open; });
    /* what is typed into a tile stays */
    var typed = {};
    results.find(".fdParam").each(function () { typed[$(this).data("id") + " " + $(this).data("j")] = this.value; });
    search.toggle(devices.length > 1);
    if (container.data("drawn")) container.data("drawn")();
    if (!devices.length) {
      results.html('<div class="fdEmpty">' + icon("scan") + (empty || tr("No new devices found yet.", "Noch keine neuen Geräte gefunden.")) + "</div>");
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
      return '<details class="fdMore" data-s="' + s + '"' + (isOpen ? " open" : "") + "><summary>" + icon("down") + title +
        " (" + count[s] + ")</summary>" + (s == "fhem" ? recreateAll() : "") + '<div class="fdList">' + groups[s] + "</div></details>";
    }
    function recreateAll() {
      var list = devices.filter(function (d) { return d.can_recreate && d.device && section(d) == "fhem" && matches(d); });
      if (list.length < 2) return "";
      return '<div class="fdBtns" style="margin:0 0 8px">' + button("fdGrey fdRecreateAll", "again", tr("Set up all " + list.length + " again", "Alle " + list.length + " neu einrichten"),
        ' title="' + tr("Sets up these MQTT devices again like new ones, the names stay.", "Richtet diese MQTT-Geräte wie neue ein, die Namen bleiben.") + '"') + "</div>";
    }
    var html = count["new"] ? '<div class="fdList">' + groups["new"] + "</div>" :
      '<div class="fdEmpty">' + (filter ? tr("No device matches the search.", "Kein Gerät passt zur Suche.") : (empty || tr("No new devices found yet.", "Noch keine neuen Geräte gefunden."))) + "</div>";
    if (devices.some(function (d) { return d.ha && section(d) == "new" && !isAlternative(d); })) {
      html += '<div class="fdHint" style="margin-top:8px">' +
        tr("Home Assistant: fhempy runs the original integration. The first one takes some minutes to install.",
          "Home Assistant: fhempy verwendet die Original-Integration. Die erste braucht einige Minuten zum Installieren.") + "</div>";
    }
    results.html(html + more("ha", tr("Also possible with Home Assistant", "Auch mit Home Assistant möglich")) + more("fhem", tr("Already in FHEM", "Schon in FHEM")) + more("ignored", tr("Ignored", "Ignoriert")));
    results.find(".fdParam").each(function () { this.value = typed[$(this).data("id") + " " + $(this).data("j")] || ""; });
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
      st.error = tr("Please fill in: ", "Bitte ausfüllen: ") + missing.join(", ");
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

  /* new devices which need no input */
  function simple() {
    return devices.filter(function (d) {
      return d.status == "new" && !(d.params || []).length && d.action == "define" && !d.replaces && !(state[d.id] || {}).created;
    });
  }
  function createAll(container) {
    simple().forEach(function (d) { create(container, d); });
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
          container.find(".fdSearch input").is(":focus");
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
    if (simple().length > 1) list.unshift({ text: tr("Create all", "Alle anlegen"), click: function () { createAll(container); } });
    buttons(d, list);
  }

  /* --- the detail page: found devices right there, no dialog needed --- */

  /* devices as fhempy knows them now; what was started here stays visible */
  function take(fresh) {
    var known = {};
    fresh.forEach(function (d) {
      known[d.id] = 1;
      /* created here and deleted in FHEM meanwhile */
      if (d.deleted && d.status == "new" && (state[d.id] || {}).created) delete state[d.id];
    });
    devices = fresh.concat(devices.filter(function (d) {
      var st = state[d.id] || {};
      return !known[d.id] && (st.busy || st.created);
    }));
  }

  function refreshPage(page) {
    if (!document.body.contains(page[0])) return;
    clearTimeout(page.data("timer"));
    function later() { page.data("timer", setTimeout(function () { refreshPage(page); }, page.data("loaded") ? 10000 : 3000)); }
    if (document.hidden) { later(); return; }
    cmd("get " + dev + " candidates", function (r) {
      var list = page.find(".fdFound"), fresh, before = JSON.stringify(devices);
      try { fresh = JSON.parse(r); } catch (e) { fresh = null; }
      later();
      if (!Array.isArray(fresh)) {
        /* fhempy is starting or gone, the devices stay */
        if (!page.data("loaded")) list.find(".fdEmpty").text(tr("fhempy doesn't answer yet, trying again...", "fhempy antwortet noch nicht, neuer Versuch ..."));
        return;
      }
      /* nothing moves while the user types */
      if (page.data("loaded") && list.find("input:focus").length) return;
      take(fresh);
      if (!page.data("loaded") || JSON.stringify(devices) != before) {
        page.data("loaded", true);
        render(list, page.data("empty"));
      }
      var zb = page.find(".fdZigbee");
      if (!zb.find(".fdBtn[disabled]").length) zigbee(zb);
    });
  }

  var api = {};

  api.page = function (name, selector, language) {
    var page = $(selector).last();
    if (!page.length || page.data("page")) return;
    page.data("page", true);
    dev = name;
    german = language == "DE";
    filter = "";
    devices = [];
    css();
    page.data("empty", esc(tr("No new devices found. New devices show up here as soon as they are switched on.",
      "Keine neuen Geräte gefunden. Neue Geräte erscheinen hier, sobald sie eingeschaltet sind.")));
    page.html('<div class="fdTools">' + button("fdTonal fdScan", "scan", tr("Search now", "Jetzt suchen")) +
      button("fdTonal fdResident", "resident", tr("Add resident", "Bewohner hinzufügen")) +
      button("fdTonal fdTag", "tag", tr("Add Bluetooth tag", "Bluetooth-Tag hinzufügen")) + "</div>" +
      '<div class="fdErr fdPageErr"></div><div class="fdZigbee" style="display:none"></div>' +
      '<div class="fdHead"><h2>' + tr("Found devices", "Gefundene Geräte") + '</h2><span class="fdCount" style="display:none"></span>' +
      button("fdGrey fdAll", "addAll", tr("Create all", "Alle anlegen"), ' style="display:none"') + "</div>" +
      '<div class="fdFound"><div class="fdResults"><div class="fdEmpty"><span class="fdSpin"></span>' +
      tr("Loading...", "Lädt ...") + "</div></div></div>");
    var list = page.find(".fdFound");
    list.data("drawn", function () {
      var count = devices.filter(function (d) { return d.status == "new" && !isAlternative(d) && !(state[d.id] || {}).created; }).length;
      page.find(".fdCount").text(count).toggle(count > 0);
      page.find(".fdAll").toggle(simple().length > 1);
    });
    page.find(".fdAll").click(function () { createAll(list); });
    page.find(".fdResident").click(function () { api.residents(name); });
    page.find(".fdTag").click(function () { api.tag(name); });
    page.find(".fdScan").click(function () {
      var btn = $(this), html = btn.html();
      btn.attr("disabled", true).html('<span class="fdSpin"></span>' + tr("Searching...", "Sucht ..."));
      function done() { btn.attr("disabled", false).html(html); refreshPage(page); }
      cmd("set " + name + " scan", function (r) {
        page.find(".fdPageErr").text(r);
        /* found devices show up meanwhile, the search itself takes up to 30 s */
        if (r) { done(); return; }
        setTimeout(function () { refreshPage(page); }, 4000);
        setTimeout(done, 15000);
      });
    });
    /* FHEMWEB knows its csrfToken when the page is ready */
    $(function () { refreshPage(page); });
  };

  /* Zigbee2MQTT pairing on the detail page */
  api.zigbee = function (name, selector) {
    dev = name;
    css();
    zigbee($(selector));
  };

  api.popup = function (name, found) {
    /* the page shows them already */
    var page = $(".fdPage");
    if (page.length) { refreshPage(page); return; }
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
    container.addClass("fhempyDiscovery fdInline");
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
        d.html('<div class="fdDone" style="font-size:var(--fs-l,16px);margin:10px 0">' + icon("done") + " " + esc(resident.person) + " was added</div>" +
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
            d.html('<div class="fdDone" style="font-size:var(--fs-m,15px)">' + icon("done") + " Found " + esc(tag.name || "a tag") + "</div>" +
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
                  d.html('<div class="fdDone" style="font-size:var(--fs-l,16px);margin:10px 0">' + icon("done") + " " + esc(title) + " was added</div>");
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
