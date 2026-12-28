/* Pictures of a device (ha_integration: cameras, maps; xiaomi_camera): the current one,
   renewed while it is visible, the live picture (WebRTC, straight from fhempy
   to the browser) and the ones stored at an event. */
/* global $, fhempyPageApi, FW_root, FW_cmd, RTCPeerConnection, MediaStream */
function fhempyHaPictures(device) {
  "use strict";
  // key: [German, English]
  var TEXTS = {
    loading: ["Bild wird geladen …", "Loading picture …"],
    current: ["Aktuelles Bild", "Current picture"],
    saved: ["Gespeicherte Bilder", "Stored pictures"],
    none: ["Noch keine gespeicherten Bilder.", "No stored pictures yet."],
    save: ["Bild speichern", "Store picture"],
    back: ["Zurück zum aktuellen Bild", "Back to the current picture"],
    saveOn: ["Automatisch speichern bei", "Store automatically at"],
    keep: ["Die letzten {n} Bilder bleiben gespeichert.", "The last {n} pictures are kept."],
    manual: ["Von Hand", "By hand"],
    live: ["Live", "Live"],
    connecting: ["Live-Bild wird verbunden …", "Connecting the live picture …"],
    stop: ["Live beenden", "Stop live"],
    soundOn: ["Ton an", "Sound on"],
    soundOff: ["Ton aus", "Sound off"],
    talk: ["Sprechen", "Talk"],
    talkEnd: ["Sprechen beenden", "Stop talking"],
    full: ["Vollbild", "Full screen"],
    needsHttps: ["Der Browser erlaubt das Mikrofon nur auf https-Seiten.", "The browser only allows the microphone on https pages."],
    noMic: ["Kein Zugriff auf das Mikrofon.", "No access to the microphone."],
    noLive: ["Kein Live-Bild", "No live picture"],
    noPath: ["Der Browser kann fhempy nicht erreichen (Port {port}).", "The browser can't reach fhempy (port {port})."]
  };
  var RETRY = 10000, WIDTH = 1280, CONNECT_TIME = 20000;
  // the running live picture: { conn, video, mic, talk, timer }
  var live = null;
  var root = $("#fhempyHaPictures"), api = fhempyPageApi(device), state = null, shown = null, stored = null, timer = 0;
  // the Fresh UI may build the page twice
  if (!root.length || root.data("started")) return;
  root.data("started", true);
  css();
  load();

  function t(key) { return TEXTS[key][api.lang === "DE" ? 0 : 1].replace("{port}", state && state.port); }
  function esc(v) { return $("<div>").text(String(v)).html().replace(/"/g, "&quot;"); }
  function alive() { return root[0].isConnected; }
  function visible() { return !document.hidden && root[0].offsetParent !== null; }

  function css() {
    if ($("#fhempyHaPicturesCss").length) return;
    $("head").append('<style id="fhempyHaPicturesCss">' +
      "#fhempyHaPictures{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--md-on-surface,#1C2128);max-width:960px;text-align:left;margin:10px 0 16px;font-size:15px}" +
      "#fhempyHaPictures *{box-sizing:border-box}" +
      ".hp-view{position:relative;background:#10151C;border-radius:16px;overflow:hidden;aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;color:#C9CED6}" +
      ".hp-view img{width:100%;height:100%;object-fit:contain;display:block}.hp-view video{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#10151C;visibility:hidden}.hp-view video.on{visibility:visible}.hp-view p{margin:0;padding:20px;text-align:center;overflow-wrap:anywhere}" +
      ".hp-tag{position:absolute;left:12px;bottom:12px;background:rgba(0,0,0,.72);color:#fff;border-radius:10px;padding:4px 10px;font-size:13px}" +
      ".hp-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}.hp-bar h3{color:inherit;font-size:16px;margin:0;flex:1;min-width:160px}" +
      "#fhempyHaPictures .hp-b{border:1px solid var(--md-outline,#C9CED6);background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128);border-radius:10px;min-height:38px;padding:6px 14px;margin:0;font:inherit;font-weight:600;cursor:pointer}" +
      "#fhempyHaPictures .hp-b.on{background:var(--md-primary,#2F6DB0);border-color:var(--md-primary,#2F6DB0);color:var(--md-on-primary,#fff)}" +
      ".hp-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px}" +
      "#fhempyHaPictures .hp-list button{border:0;padding:0;margin:0;background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}" +
      ".hp-list span{display:block;aspect-ratio:16/9;border-radius:10px;overflow:hidden;background:var(--md-high,#E8EBEF)}.hp-list button.on span{outline:3px solid var(--md-primary,#2F6DB0)}.hp-list img{width:100%;height:100%;object-fit:cover;display:block}" +
      ".hp-list small{display:block;margin:4px 2px 0;line-height:1.35}.hp-note{color:var(--md-on-surface-variant,#4A525E);margin:0 0 12px;font-size:14px}" +
      "</style>");
  }
  function load() {
    api.call("get " + device + " status", function (data) {
      if (!alive()) return;
      if (data.error) { root.html('<p class="hp-note">' + esc(data.error) + "</p>"); return; }
      state = data;
      api.lang = data.lang || api.lang;
      if (!shown) shown = Object.keys(data.pictures)[0];
      draw();
      renew();
    });
  }
  function draw() {
    var names = Object.keys(state.pictures), triggers = Object.keys(state.triggers);
    root.html('<div class="hp-view"><p>' + esc(t("loading")) + "</p></div>" +
      '<div class="hp-bar">' + (names.length > 1 ? names.map(function (name) {
        return '<button type="button" class="hp-b' + (name === shown ? " on" : "") + '" data-name="' + esc(name) + '">' + esc(state.pictures[name].label || name) + "</button>";
      }).join("") : "") + '<span class="hp-live"></span><button type="button" class="hp-b" data-save="1">' + esc(t("save")) + '</button></div><p class="hp-note hp-error" role="status" hidden></p>' +
      (triggers.length ? '<div class="hp-bar"><h3>' + esc(t("saveOn")) + "</h3>" + triggers.map(function (name) {
        var on = state.save_on.indexOf(name) >= 0;
        return '<button type="button" class="hp-b' + (on ? " on" : "") + '" aria-pressed="' + on + '" data-trigger="' + esc(name) + '">' + esc(state.triggers[name]) + "</button>";
      }).join("") + "</div>" : "") +
      '<div class="hp-bar"><h3>' + esc(t("saved")) + '</h3></div><p class="hp-note">' + esc(state.saved.length ? t("keep").replace("{n}", state.keep) : t("none")) + '</p><div class="hp-list"></div>');
    drawSaved();
    drawLive();
    root.off("click").on("click", "button", click);
  }
  // 20261228-193000_motion.jpg
  function when(id) {
    var m = /^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)_(.+?)(\.\d)?\.\w+$/.exec(id);
    if (!m) return { time: id, cause: "" };
    var date = new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]), locale = api.lang === "DE" ? "de" : "en";
    return {
      time: date.toLocaleString(locale, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      cause: m[7] === "manual" ? t("manual") : state.triggers[m[7]] || m[7]
    };
  }
  function drawSaved() {
    var list = root.find(".hp-list").empty(), ids = state.saved.slice();
    ids.forEach(function (id) {
      var info = when(id);
      list.append('<button type="button" data-id="' + esc(id) + '"><span></span><small>' + esc(info.time) + "<br>" + esc(info.cause) + "</small></button>");
    });
    // one after the other, FHEM has other things to do
    (function next() {
      var id = ids.shift();
      if (!id || !alive()) return;
      api.call("get " + device + " saved " + id + " small", function (data) {
        if (data.image) list.find("button").filter(function () { return this.getAttribute("data-id") === id; }).find("span").html('<img alt="" src="' + data.image + '">');
        next();
      });
    })();
  }
  function show(image, tag) {
    var view = root.find(".hp-view"), img = view.find("img");
    if (!img.length) {
      view.find("p").remove();
      img = $('<img alt="">').prependTo(view);
      view.append('<div class="hp-tag"></div>');
    }
    img.attr("src", image);
    view.find(".hp-tag").text(tag);
  }
  function problem(text) {
    // a picture of a moment ago is better than none
    if (!root.find(".hp-view img").length) root.find(".hp-view").html($("<p>").text(text));
  }
  function renew() {
    clearTimeout(timer);
    if (!alive() || stored || live && live.video.className) return;
    if (!visible()) { timer = setTimeout(renew, 1000); return; }
    var name = shown;
    api.call("get " + device + " picture " + name + " " + WIDTH, function (data) {
      if (!alive() || stored || name !== shown) return;
      if (live && live.video.className) return;
      if (data.image) show(data.image, new Date().toLocaleTimeString(api.lang === "DE" ? "de" : "en"));
      else problem(data.error || "");
      timer = setTimeout(renew, data.image ? state.renew : RETRY);
    });
  }
  function command(cmd, done) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", done);
  }
  function click(event) {
    var button = $(this), id = button.attr("data-id"), name = button.attr("data-name"), trigger = button.attr("data-trigger");
    event.preventDefault();
    if (id) showStored(button, id);
    else if (name || button.attr("data-back")) showCurrent(name || shown);
    else if (trigger) toggle(trigger);
    else if (button.attr("data-save")) save(button);
    else if (button.attr("data-live")) liveClick(button.attr("data-live"));
  }

  /* ---------- live picture ---------- */
  function liveButton(action, on) {
    return '<button type="button" class="hp-b' + (on ? " on" : "") + '" data-live="' + action + '">' + esc(t(action)) + "</button> ";
  }
  function drawLive() {
    var html = "";
    if (live) {
      html = liveButton("stop", true);
      if (live.video.className) html += liveButton(live.video.muted ? "soundOn" : "soundOff") + (live.talk ? liveButton(live.mic ? "talkEnd" : "talk", !!live.mic) : "") + liveButton("full");
    } else if (window.RTCPeerConnection && state.pictures[shown] && state.pictures[shown].live) html = liveButton("live");
    root.find(".hp-live").html(html);
  }
  function liveError(text) { root.find(".hp-error").text(text || "").prop("hidden", !text); }
  function liveClick(action) {
    liveError("");
    if (action === "live") {
      if (stored) showCurrent(shown);
      liveStart(null);
    } else if (action === "stop") liveStop();
    else if (action === "full") (live.video.requestFullscreen || live.video.webkitEnterFullscreen || $.noop).call(live.video);
    else if (action === "talk") talk();
    else if (action === "talkEnd") liveStart(null, false);
    else { live.video.muted = action === "soundOff"; drawLive(); }
  }
  // the browser asks for the microphone, then a new connection with it
  function talk() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { liveError(t("needsHttps")); return; }
    navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }).then(function (mic) {
      if (live) liveStart(mic, false); else stopTracks(mic);
    }, function () { liveError(t("noMic")); });
  }
  function stopTracks(stream) { if (stream) stream.getTracks().forEach(function (track) { track.stop(); }); }
  function liveClose() {
    if (!live) return;
    clearTimeout(live.timer);
    live.conn.close();
    stopTracks(live.mic);
    live.video.remove();
    live = null;
  }
  function liveStop(error) {
    liveClose();
    root.find(".hp-tag").show();
    drawLive();
    liveError(error);
    renew();
  }
  function liveStart(mic, muted) {
    liveClose();
    var conn = new RTCPeerConnection({ iceServers: [] }), video = document.createElement("video"), mine;
    video.autoplay = video.playsInline = true;
    video.muted = muted !== false;
    mine = live = { conn: conn, video: video, mic: mic, talk: false };
    root.find(".hp-view").append(video);
    root.find(".hp-tag").show().text(t("connecting"));
    conn.addTransceiver("video", { direction: "recvonly" });
    conn.addTransceiver(mic ? mic.getAudioTracks()[0] : "audio", { direction: mic ? "sendrecv" : "recvonly" });
    conn.ontrack = function (event) {
      if (!video.srcObject) video.srcObject = new MediaStream();
      video.srcObject.addTrack(event.track);
    };
    function failed(error) { if (live === mine) liveStop(t("noLive") + ": " + error); }
    conn.onconnectionstatechange = function () { if (conn.connectionState === "failed") failed(t("noPath")); };
    video.addEventListener("playing", function () {
      if (live !== mine) return;
      clearTimeout(mine.timer);
      video.className = "on";
      root.find(".hp-tag").hide();
      drawLive();
    });
    mine.timer = setTimeout(function () { failed(t("noPath")); }, CONNECT_TIME * 2);
    drawLive();
    conn.createOffer().then(function (offer) { return conn.setLocalDescription(offer); }).then(function () { return gathered(conn); }).then(function () {
      var offer = btoa(conn.localDescription.sdp).replace(/\+/g, "-").replace(/\//g, "_").replaceAll("=", "");
      api.call("get " + device + " live " + shown + " " + offer, function (data) {
        if (live !== mine) return;
        if (!data.answer) { failed(data.error || ""); return; }
        mine.talk = data.talk;
        clearTimeout(mine.timer);
        mine.timer = setTimeout(function () { failed(t("noPath")); }, CONNECT_TIME);
        conn.setRemoteDescription({ type: "answer", sdp: data.answer }).catch(function (error) { failed(error.message); });
      });
    }).catch(function (error) { failed(error.message); });
  }
  // all addresses of this browser are sent at once
  function gathered(conn) {
    return new Promise(function (done) {
      if (conn.iceGatheringState === "complete") { done(); return; }
      conn.addEventListener("icegatheringstatechange", function () { if (conn.iceGatheringState === "complete") done(); });
      setTimeout(done, 1500);
    });
  }
  // nobody looks at it: the camera may sleep again
  document.addEventListener("visibilitychange", function () { if (document.hidden && live) liveStop(); });
  setInterval(function () { if (live && !alive()) liveClose(); }, 2000);
  function showStored(button, id) {
    if (live) liveStop();
    stored = id;
    root.find(".hp-list .on").removeClass("on");
    button.addClass("on");
    if (!root.find("[data-back]").length) root.find("[data-save]").after('<button type="button" class="hp-b on" data-back="1">' + esc(t("back")) + "</button>");
    api.call("get " + device + " saved " + id, function (data) {
      if (stored !== id || !data.image) return;
      var info = when(id);
      show(data.image, info.time + " · " + info.cause);
      root.find(".hp-view")[0].scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
  }
  function showCurrent(name) {
    if (live) liveStop();
    stored = null;
    shown = name;
    drawLive();
    root.find("[data-back]").remove();
    root.find(".hp-list .on").removeClass("on");
    root.find("[data-name]").each(function () { $(this).toggleClass("on", $(this).attr("data-name") === name); });
    root.find(".hp-view").html($("<p>").text(t("loading")));
    renew();
  }
  function toggle(trigger) {
    var at = state.save_on.indexOf(trigger);
    if (at < 0) state.save_on.push(trigger); else state.save_on.splice(at, 1);
    root.find("[data-trigger]").each(function () {
      var on = state.save_on.indexOf($(this).attr("data-trigger")) >= 0;
      $(this).toggleClass("on", on).attr("aria-pressed", on);
    });
    command(state.save_on.length ? "attr " + device + " save_pictures_on " + state.save_on.join(",") : "deleteattr " + device + " save_pictures_on");
  }
  function save(button) {
    var last = state.saved[0], tries = 0;
    button.prop("disabled", true);
    command("set " + device + " save_picture", function check() {
      setTimeout(function () {
        api.call("get " + device + " status", function (data) {
          if (!alive()) return;
          if (!data.error && data.saved[0] !== last) {
            state.saved = data.saved;
            root.find(".hp-note").text(t("keep").replace("{n}", state.keep));
            drawSaved();
          } else if (++tries < 8) { check(); return; }
          button.prop("disabled", false);
        });
      }, 700);
    });
  }
}
