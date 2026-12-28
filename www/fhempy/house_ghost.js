/* House Ghost (fhempy house_ghost): the game page for the phone. Start a
   round, see the hints, the task and the time, tap the room you are in when
   it has no motion sensor. Before the game: which rooms, lamps and speaker
   the ghost may use. Without speaker the phone reads the hints aloud. */
/* global FW_cmd, FW_root, $ */
function fhempyHouseGhost(device) {
  "use strict";
  var T = {
    DE: {
      title: "Hausgeist", intro: "Ein Geist versteckt sich in einem Raum. Die Lampen dort flackern und der Geist gibt Hinweise. Lauft hin: ein Bewegungsmelder oder ein Tipp auf den Raum findet ihn. Dann löst ihr seine Licht-Aufgabe und er ist gefangen. Nach dem Spiel ist jede Lampe wieder wie vorher.",
      player: "Spieler oder Team", start: "Spiel starten", stop: "Beenden", again: "Nochmal spielen",
      rooms: "Räume für den Geist", roomsHelp: "Antippen schaltet einen Raum ein oder aus. Lampen antippen, die der Geist nie schalten soll.",
      noRooms: "Keine Räume mit Lampen gefunden. Der Geist braucht mindestens {n} Räume mit einer Lampe (Attribut room der Lampen).",
      tooFew: "Mindestens {n} Räume einschalten.", tryIt: "Flackern testen",
      motion: "Bewegungsmelder", contact: "Tür/Fenster", music: "Musik",
      speaker: "Lautsprecher", speakerNone: "keiner, Hinweise nur hier", speakerAuto: "automatisch",
      phoneVoice: "Hinweise am Handy vorlesen", minutes: "Minuten pro Runde",
      scores: "Bestenliste", noScores: "Noch keine Runde gespielt.", ghosts: "Geister", points: "Punkte", left: "übrig",
      hints: "Hinweise", here: "Wo bist du? Raum antippen, wenn er keinen Bewegungsmelder hat:", wrongCost: "Falscher Raum kostet Punkte.",
      found: "Gefunden in {r}!", task: { trap: "Alle Lampen im Raum einschalten", count: "Genau {n} Lampen einschalten", count1: "Genau eine Lampe einschalten", blink: "Lampe {d} von {n} mal eingeschaltet" },
      seconds: "{n} s", over: "Runde vorbei", result: "{g} Geister, {p} Punkte", record: "Neuer Rekord!", wasIn: "Der letzte Geist war in: {r}",
      hunting: "Der Geist hat sich versteckt …", loading: "Lädt …"
    },
    EN: {
      title: "House Ghost", intro: "A ghost hides in one room. The lamps there flicker and the ghost gives hints. Go there: a motion sensor or a tap on the room finds it. Then solve its light task and it is caught. After the game every lamp is back as before.",
      player: "Player or team", start: "Start game", stop: "Stop", again: "Play again",
      rooms: "Rooms for the ghost", roomsHelp: "Tap to switch a room on or off. Tap lamps the ghost must never switch.",
      noRooms: "No rooms with lamps found. The ghost needs at least {n} rooms with a lamp (attribute room of the lamps).",
      tooFew: "Switch on at least {n} rooms.", tryIt: "Try flicker",
      motion: "motion sensor", contact: "door/window", music: "music",
      speaker: "Speaker", speakerNone: "none, hints only here", speakerAuto: "automatic",
      phoneVoice: "Read hints aloud on the phone", minutes: "Minutes per round",
      scores: "High scores", noScores: "No round played yet.", ghosts: "Ghosts", points: "Points", left: "left",
      hints: "Hints", here: "Where are you? Tap the room if it has no motion sensor:", wrongCost: "A wrong room costs points.",
      found: "Found in {r}!", task: { trap: "Turn on all lamps in the room", count: "Turn on exactly {n} lamps", count1: "Turn on exactly one lamp", blink: "Lamp turned on {d} of {n} times" },
      seconds: "{n} s", over: "Round over", result: "{g} ghosts, {p} points", record: "New record!", wasIn: "The last ghost was in: {r}",
      hunting: "The ghost is hiding …", loading: "Loading …"
    }
  };
  var root = $("#fhempyHouseGhost");
  var lang = "EN", setup = null, status = null, timer = null, voice = null;
  // private browsing may forbid localStorage
  function stored(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } }
  function store(key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* not kept */ } }
  var player = stored("fhempyHouseGhostPlayer") || "";

  function tr() { return T[lang] || T.EN; }
  function fmt(text, values) { return text.replace(/\{(\w)\}/g, function (m, k) { return values[k] !== undefined ? values[k] : m; }); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function call(cmd, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function (answer) {
      var parsed = null;
      try { parsed = JSON.parse(answer); } catch (e) { parsed = null; }
      if (cb) { cb(parsed, answer); }
    });
  }
  function running() { return status && (status.state === "hunting" || status.state === "challenge"); }
  function clock(s) { s = Math.max(0, Math.trunc(s) || 0); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); }

  function css() {
    if ($("#fhempyHouseGhostCss").length) { return; }
    $("head").append('<style id="fhempyHouseGhostCss">' +
      "#fhempyHouseGhost{max-width:720px;margin:8px 0 16px;font-size:15px;line-height:1.45}" +
      "#fhempyHouseGhost .hg-card{background:rgba(127,127,127,.08);border-radius:14px;padding:14px 16px;margin:0 0 12px}" +
      "#fhempyHouseGhost h2{margin:0 0 6px;font-size:22px}#fhempyHouseGhost h3{margin:0 0 8px;font-size:16px}" +
      "#fhempyHouseGhost .hg-muted{opacity:.75;font-size:13px}" +
      "#fhempyHouseGhost button.hg-btn{border:0;border-radius:10px;padding:10px 16px;font-size:15px;cursor:pointer;background:#6B4FBB;color:#fff;margin:4px 6px 4px 0}" +
      "#fhempyHouseGhost button.hg-btn[disabled]{opacity:.45;cursor:default}" +
      "#fhempyHouseGhost button.hg-sec{background:rgba(127,127,127,.22);color:inherit}" +
      "#fhempyHouseGhost input.hg-in,#fhempyHouseGhost select.hg-in{font-size:15px;padding:8px 10px;border-radius:8px;border:1px solid rgba(127,127,127,.5);margin:4px 6px 4px 0;max-width:100%}" +
      "#fhempyHouseGhost .hg-room{border:1px solid rgba(127,127,127,.35);border-radius:12px;padding:10px 12px;margin:8px 0}" +
      "#fhempyHouseGhost .hg-room.off{opacity:.5}" +
      "#fhempyHouseGhost .hg-room-head{display:flex;align-items:center;gap:8px;cursor:pointer;flex-wrap:wrap}" +
      "#fhempyHouseGhost .hg-room-head b{flex:1;font-size:16px}" +
      "#fhempyHouseGhost .hg-chip{display:inline-block;border-radius:999px;padding:3px 10px;margin:6px 6px 0 0;font-size:13px;background:rgba(255,196,0,.22);cursor:pointer}" +
      "#fhempyHouseGhost .hg-chip.off{background:rgba(127,127,127,.18);text-decoration:line-through}" +
      "#fhempyHouseGhost .hg-ghost{font-size:64px;text-align:center;animation:hgfloat 2.4s ease-in-out infinite}" +
      "@keyframes hgfloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}" +
      "#fhempyHouseGhost .hg-stats{display:flex;justify-content:space-around;text-align:center;gap:8px}" +
      "#fhempyHouseGhost .hg-stats b{display:block;font-size:28px}" +
      "#fhempyHouseGhost .hg-task{background:#6B4FBB;color:#fff;border-radius:14px;padding:14px 16px;margin:0 0 12px;font-size:17px}" +
      "#fhempyHouseGhost .hg-task b{font-size:22px;display:block}" +
      "#fhempyHouseGhost .hg-hints li{margin:4px 0}" +
      "#fhempyHouseGhost .hg-rooms button{min-width:44%;}" +
      "#fhempyHouseGhost table{border-collapse:collapse;width:100%}#fhempyHouseGhost td{padding:4px 6px;border-bottom:1px solid rgba(127,127,127,.2)}" +
      "#fhempyHouseGhost .hg-err{color:#C62828;margin:6px 0}" +
      "</style>");
  }

  function scoresHtml(scores) {
    var t = tr();
    if (!scores || !scores.length) { return '<p class="hg-muted">' + esc(t.noScores) + "</p>"; }
    return "<table>" + scores.map(function (s, i) {
      return "<tr><td>" + (i + 1) + ".</td><td>" + esc(s.player || "–") + "</td><td>" + esc(s.ghosts) + " 👻</td><td><b>" + esc(s.points) + "</b></td><td class='hg-muted'>" + esc(s.date || "") + "</td></tr>";
    }).join("") + "</table>";
  }

  function idleHtml() {
    var t = tr(), html = "";
    var enabled = setup ? setup.rooms.filter(function (r) { return r.on; }).length : 0;
    html += '<div class="hg-card"><h2>👻 ' + esc(t.title) + "</h2><p>" + esc(t.intro) + "</p>";
    if (status && status.state === "over") {
      html += "<h3>" + esc(t.over) + ": " + esc(fmt(t.result, { g: status.ghosts, p: status.points })) + "</h3>";
      if (status.room) { html += '<p class="hg-muted">' + esc(fmt(t.wasIn, { r: status.room })) + "</p>"; }
    }
    html += '<input class="hg-in hg-player" placeholder="' + esc(t.player) + '" value="' + esc(player) + '">';
    html += '<button class="hg-btn hg-start"' + (setup && enabled >= setup.min_rooms ? "" : " disabled") + ">" +
      esc(status && status.state === "over" ? t.again : t.start) + "</button>";
    if (status && status.error) { html += '<div class="hg-err">' + esc(status.error) + "</div>"; }
    if (setup && setup.rooms.length && enabled < setup.min_rooms) { html += '<div class="hg-err">' + esc(fmt(t.tooFew, { n: setup.min_rooms })) + "</div>"; }
    html += "</div>";
    if (!setup) { return html + '<div class="hg-card">' + esc(t.loading) + "</div>"; }
    html += '<div class="hg-card"><h3>' + esc(t.rooms) + '</h3><p class="hg-muted">' + esc(t.roomsHelp) + "</p>";
    if (!setup.rooms.length) { html += '<div class="hg-err">' + esc(fmt(t.noRooms, { n: setup.min_rooms })) + "</div>"; }
    setup.rooms.forEach(function (r, i) {
      var extras = [];
      if (r.motion) { extras.push("🏃 " + t.motion); }
      if (r.contacts) { extras.push("🚪 " + t.contact); }
      if (r.media) { extras.push("🎵 " + t.music); }
      html += '<div class="hg-room' + (r.on ? "" : " off") + '" data-i="' + i + '"><div class="hg-room-head"><span>' + (r.on ? "✅" : "⬜") + "</span><b>" + esc(r.name) + "</b>" +
        '<button class="hg-btn hg-sec hg-try">' + esc(t.tryIt) + "</button></div>";
      html += '<div class="hg-muted">' + esc(extras.join(" · ")) + "</div><div>";
      r.lights.forEach(function (l) {
        var off = setup.exclude.indexOf(l.name) >= 0;
        html += '<span class="hg-chip' + (off ? " off" : "") + '" data-lamp="' + esc(l.name) + '">💡 ' + esc(l.label) + "</span>";
      });
      html += "</div></div>";
    });
    html += "</div>";
    html += '<div class="hg-card"><label>' + esc(t.speaker) + '<br><select class="hg-in hg-speaker"><option value="">' + esc(t.speakerAuto) +
      (setup.speakers.length ? " (" + esc(setup.speakers[0]) + ")" : "") + '</option><option value="none"' + (setup.speaker_attr === "none" ? " selected" : "") + ">" + esc(t.speakerNone) + "</option>";
    setup.speakers.forEach(function (s) { html += '<option value="' + esc(s) + '"' + (setup.speaker_attr === s ? " selected" : "") + ">" + esc(s) + "</option>"; });
    html += "</select></label><br><label>" + esc(t.minutes) + ' <select class="hg-in hg-minutes">';
    [5, 10, 15, 20, 30].forEach(function (m) { html += "<option" + (String(m) === String(setup.minutes) ? " selected" : "") + ">" + m + "</option>"; });
    html += "</select></label><br><label><input type=checkbox class=hg-voice" + (voiceOn() ? " checked" : "") + "> " + esc(t.phoneVoice) + "</label></div>";
    html += '<div class="hg-card"><h3>🏆 ' + esc(t.scores) + "</h3>" + scoresHtml(status && status.scores) + "</div>";
    return html;
  }

  function gameHtml() {
    var t = tr(), s = status, html = "";
    html += '<div class="hg-card"><div class="hg-ghost">👻</div><div class="hg-stats">' +
      "<div><b>" + clock(s.remaining) + "</b>" + esc(t.left) + "</div><div><b>" + esc(s.ghosts) + "</b>" + esc(t.ghosts) + "</div><div><b>" + esc(s.points) + "</b>" + esc(t.points) + "</div></div></div>";
    if (s.challenge) {
      var c = s.challenge, task = c.kind === "blink" ? fmt(t.task.blink, { d: c.done, n: c.times }) : fmt(t.task[c.kind === "count" && c.target === 1 ? "count1" : c.kind], { n: c.target });
      html += '<div class="hg-task"><b>' + esc(fmt(t.found, { r: c.room })) + "</b>" + esc(task) + " · " + esc(fmt(t.seconds, { n: c.left })) + "</div>";
    } else {
      html += '<div class="hg-card"><h3>' + esc(t.hunting) + "</h3>";
      if (s.hints.length) {
        html += '<ul class="hg-hints">' + s.hints.slice().reverse().map(function (h) { return "<li>" + esc(h) + "</li>"; }).join("") + "</ul>";
      }
      html += '</div><div class="hg-card hg-rooms"><p>' + esc(t.here) + '</p><div>';
      s.rooms.forEach(function (r) { html += '<button class="hg-btn hg-sec hg-here" data-room="' + esc(r) + '">' + esc(r) + "</button>"; });
      html += '</div><p class="hg-muted">' + esc(t.wrongCost) + "</p></div>";
    }
    html += '<button class="hg-btn hg-sec hg-stop">' + esc(t.stop) + "</button>";
    return html;
  }

  function voiceOn() {
    if (voice !== null) { return voice; }
    var saved = stored("fhempyHouseGhostVoice");
    if (saved !== null) { return saved === "1"; }
    return !!(setup && setup.speaker && !setup.speaker.length);
  }
  var shown = "";
  function render() {
    lang = (status && status.lang) || (setup && setup.lang) || lang;
    var html = running() ? gameHtml() : idleHtml();
    // keep the page (and the focus of the name field) when nothing changed
    if (html === shown) { return; }
    if (!running() && document.activeElement && $(document.activeElement).hasClass("hg-player")) { return; }
    shown = html;
    root.html(html);
  }

  function poll() {
    clearTimeout(timer);
    call("get " + device + " status", function (data) {
      if (data) {
        var before = status && status.log ? status.log.join("\n") : null;
        var wasRunning = running();
        status = data;
        if (before !== null && data.log) {
          // the log keeps the last 20 lines: count what is new
          var old = before.split("\n"), keep = 0;
          for (var k = Math.min(old.length, data.log.length); k > 0; k--) {
            if (old.slice(old.length - k).join("\n") === data.log.slice(0, k).join("\n")) { keep = k; break; }
          }
          var fresh = data.log.slice(keep);
          if (voiceOn() && window.speechSynthesis && (running() || wasRunning)) {
            fresh.forEach(function (text) {
              var u = new window.SpeechSynthesisUtterance(text);
              u.lang = lang === "DE" ? "de-DE" : "en-US";
              window.speechSynthesis.speak(u);
            });
          }
        }
        if (wasRunning && !running()) { loadSetup(); }
        render();
      }
      timer = setTimeout(poll, running() ? 1000 : 10000);
    });
  }
  function loadSetup() { call("get " + device + " setup", function (data) { if (data) { setup = data; render(); } }); }

  function setRooms() {
    var on = setup.rooms.filter(function (r) { return r.on; }).map(function (r) { return r.name; });
    var cmd = on.length === setup.rooms.length ? "deleteattr " + device + " rooms" : "attr " + device + " rooms " + on.join(",");
    call(cmd);
  }

  root.on("click", ".hg-start", function () {
    player = (root.find(".hg-player").val() || "").replace(/;/g, "").trim();
    store("fhempyHouseGhostPlayer", player);
    if (voiceOn() && window.speechSynthesis) {
      // phones only speak after a tap: unlock speech now
      window.speechSynthesis.speak(new window.SpeechSynthesisUtterance(""));
    }
    status = $.extend({}, status, { log: [] });
    call("set " + device + " start " + player, function () { setTimeout(poll, 400); });
  });
  root.on("click", ".hg-stop", function () { call("set " + device + " stop", function () { setTimeout(poll, 400); }); });
  root.on("click", ".hg-here", function () { call("set " + device + " here " + $(this).data("room"), function () { setTimeout(poll, 300); }); });
  root.on("click", ".hg-room-head", function (e) {
    if ($(e.target).hasClass("hg-try")) { return; }
    var r = setup.rooms[$(this).closest(".hg-room").data("i")];
    r.on = !r.on;
    setRooms();
    render();
  });
  root.on("click", ".hg-try", function () {
    var r = setup.rooms[$(this).closest(".hg-room").data("i")];
    call("set " + device + " flicker " + r.name);
  });
  root.on("click", ".hg-chip", function () {
    var name = String($(this).data("lamp")), i = setup.exclude.indexOf(name);
    if (i >= 0) { setup.exclude.splice(i, 1); } else { setup.exclude.push(name); }
    call(setup.exclude.length ? "attr " + device + " exclude " + setup.exclude.join(",") : "deleteattr " + device + " exclude");
    render();
  });
  root.on("change", ".hg-speaker", function () {
    var v = $(this).val();
    call(v ? "attr " + device + " speaker " + v : "deleteattr " + device + " speaker", loadSetup);
  });
  root.on("change", ".hg-minutes", function () { call("attr " + device + " round_minutes " + $(this).val()); setup.minutes = $(this).val(); });
  root.on("change", ".hg-voice", function () {
    voice = $(this).is(":checked");
    store("fhempyHouseGhostVoice", voice ? "1" : "0");
  });
  root.on("input", ".hg-player", function () { player = $(this).val(); });

  css();
  render();
  loadSetup();
  poll();
}
