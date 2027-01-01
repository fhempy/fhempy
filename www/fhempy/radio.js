/* Page of the internet radio (fhempy radio): what plays and where, favorites,
   search. Speakers are played by fhempy, "this device" by the browser itself. */
/* global fhempyPageApi, $, FW_root, FW_widgets, MediaMetadata */
var fhempyRadioText = {
  fill: function (text, x) { return text.replace("{x}", function () { return x; }); },
  initials: function (name) {
    var words = name.replace(/[^\p{L}\p{N} ]+/gu, " ").trim().split(/\s+/);
    return (words.length > 1 ? words[0].charAt(0) + words[1].charAt(0) : name.slice(0, 2)).toUpperCase();
  },
  // every station has its own color, also without a logo
  hue: function (name) {
    return Array.from(name).reduce(function (sum, c) { return (sum * 31 + c.codePointAt(0)) % 360; }, 0);
  },
  // base64url of UTF-8
  encode: function (obj) {
    var bytes = Array.from(new TextEncoder().encode(JSON.stringify(obj)), function (b) { return String.fromCodePoint(b); });
    return btoa(bytes.join("")).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
  },
  bars: '<span class="ra-bars" aria-hidden="true"><i></i><i></i><i></i></span>'
};
function fhempyRadio(device) {
  "use strict";
  // every text as [German, English]
  var TEXTS = {
    loading: ["Lädt …", "Loading …"], nothing: ["Such dir einen Sender aus", "Choose a station"],
    nothingHelp: ["Ein Tipp auf einen Sender spielt ihn ab, das Herz merkt ihn.", "Tap a station to play it, the heart keeps it."],
    connecting: ["Verbindet …", "Connecting …"], stopped: ["Aus", "Off"], live: ["Live", "Live"],
    play: ["Abspielen", "Play"], stop: ["Stopp", "Stop"], next: ["Nächster Favorit", "Next favorite"], prev: ["Voriger Favorit", "Previous favorite"],
    like: ["Zu den Favoriten", "Add to favorites"], unlike: ["Aus den Favoriten entfernen", "Remove from favorites"],
    volume: ["Lautstärke", "Volume"], where: ["Spielt auf", "Plays on"], here: ["Dieses Gerät", "This device"], several: ["Mehrere", "Several"],
    offline: ["nicht erreichbar", "not reachable"], setup: ["noch nicht eingerichtet", "not set up yet"],
    noSpeakers: ["Keine Lautsprecher in FHEM gefunden. Das Radio spielt auf diesem Gerät.", "No speakers found in FHEM. The radio plays on this device."],
    sleep: ["Sleeptimer", "Sleep timer"], sleepOff: ["Kein Sleeptimer", "No sleep timer"], sleepIn: ["Aus in {x} Min.", "Off in {x} min"], sleepAt: ["Aus um {x}", "Off at {x}"],
    favorites: ["Favoriten", "Favorites"], noFavorites: ["Noch keine Favoriten. Tippe bei einem Sender auf das Herz.", "No favorites yet. Tap the heart of a station."],
    sort: ["Ordnen", "Arrange"], done: ["Fertig", "Done"], left: ["Nach vorne", "Move forward"], right: ["Nach hinten", "Move back"],
    recent: ["Zuletzt gehört", "Recently played"], find: ["Sender finden", "Find stations"], search: ["Name des Senders …", "Name of the station …"],
    clear: ["Suche löschen", "Clear search"], country: ["Land", "Country"], world: ["Alle Länder", "All countries"], all: ["Beliebt", "Popular"],
    more: ["Mehr Sender", "More stations"], abroad: ["In diesem Land nicht gefunden, aber anderswo:", "Not found in this country, but elsewhere:"], none: ["Keinen Sender gefunden.", "No station found."], retry: ["Nochmal versuchen", "Try again"],
    own: ["Eigene Adresse hinzufügen", "Add your own address"], ownHelp: ["Für Sender, die nicht im Verzeichnis stehen: Adresse des Streams, auch .m3u oder .pls.", "For stations which aren't in the directory: address of the stream, also .m3u or .pls."],
    ownName: ["Name", "Name"], add: ["Hinzufügen", "Add"], source: ["Senderverzeichnis", "Directory"], open: ["Radio öffnen", "Open radio"],
    genres: { news: ["Nachrichten", "News"], pop: ["Pop", "Pop"], rock: ["Rock", "Rock"], "80s": ["80er", "80s"], "90s": ["90er", "90s"], oldies: ["Oldies", "Oldies"], schlager: ["Schlager", "Schlager"], dance: ["Dance", "Dance"], electronic: ["Elektro", "Electronic"], chillout: ["Chillout", "Chillout"], jazz: ["Jazz", "Jazz"], classical: ["Klassik", "Classical"], "hip-hop": ["Hip-Hop", "Hip-hop"], metal: ["Metal", "Metal"], country: ["Country", "Country"], children: ["Kinder", "Children"], christmas: ["Weihnachten", "Christmas"] },
    errors: {
      no_speaker: ["Kein Lautsprecher ausgewählt.", "No speaker chosen."], unknown_speaker: ["Diesen Lautsprecher gibt es nicht mehr.", "This speaker doesn't exist anymore."],
      silent: ["{x} spielt den Sender nicht. Vielleicht ist der Sender gerade nicht erreichbar oder der Lautsprecher kann sein Format nicht.", "{x} doesn't play the station. Maybe the station can't be reached or the speaker doesn't know its format."],
      directory: ["Das Senderverzeichnis antwortet gerade nicht. Favoriten lassen sich trotzdem abspielen.", "The directory of stations doesn't answer. Favorites can still be played."],
      bad_url: ["Bitte einen Namen und eine Adresse mit http:// oder https:// eingeben.", "Please enter a name and an address with http:// or https://."],
      no_volume: ["Die Lautstärke dieses Lautsprechers lässt sich nicht einstellen.", "The volume of this speaker can't be changed."],
      not_playing: ["Der Sleeptimer geht nur, wenn das Radio spielt.", "The sleep timer needs a playing radio."], no_favorites: ["Noch keine Favoriten.", "No favorites yet."], full: ["Die Favoritenliste ist voll.", "The list of favorites is full."],
      no_station: ["Noch kein Sender gewählt.", "No station chosen yet."],
      here: ["Dieser Sender lässt sich hier nicht abspielen. Auf einem Lautsprecher klappt es vielleicht.", "This station can't be played here. It may work on a speaker."],
      insecure: ["Dieser Sender sendet nur unverschlüsselt, der Browser sperrt ihn auf einer https-Seite. Auf einem Lautsprecher klappt es.", "This station is only sent unencrypted, the browser blocks it on an https page. It works on a speaker."]
    }
  };
  var PATHS = {
    play: "M8 5v14l11-7z", stop: "M6 6h12v12H6z", next: "M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z", prev: "M6 6h2v12H6zm3.5 6l8.5 6V6z",
    heart: "M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z",
    heartline: "M16.5 3c-1.74 0-3.41.81-4.5 2.09C10.91 3.81 9.24 3 7.5 3 4.42 3 2 5.42 2 8.5c0 3.78 3.4 6.86 8.55 11.54L12 21.35l1.45-1.32C18.6 15.36 22 12.28 22 8.5 22 5.42 19.58 3 16.5 3zm-4.4 15.55l-.1.1-.1-.1C7.14 14.24 4 11.39 4 8.5 4 6.5 5.5 5 7.5 5c1.54 0 3.04.99 3.57 2.36h1.87C13.46 5.99 14.96 5 16.5 5c2 0 3.5 1.5 3.5 3.5 0 2.89-3.14 5.74-7.9 10.05z",
    volume: "M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0 0 14 7.97v8.05A4.5 4.5 0 0 0 16.5 12zM14 3.23v2.06a7 7 0 0 1 0 13.42v2.06a9 9 0 0 0 0-17.54z",
    sleep: "M12 3a9 9 0 1 0 9 9c0-.46-.04-.92-.1-1.36a5.39 5.39 0 0 1-9.54-3.14c0-1.81.89-3.42 2.26-4.4A9.1 9.1 0 0 0 12 3z",
    speaker: "M17 2H7a2 2 0 0 0-2 2v16c0 1.1.9 2 2 2h10a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2zm-5 2a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm0 16a5 5 0 1 1 0-10 5 5 0 0 1 0 10zm0-8a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    here: "M17 1H7a2 2 0 0 0-2 2v18c0 1.1.9 2 2 2h10a2 2 0 0 0 2-2V3a2 2 0 0 0-2-2zm0 18H7V5h10v14z",
    search: "M15.5 14h-.79l-.28-.27a6.5 6.5 0 1 0-.7.7l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9z",
    close: "M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
    left: "M15.41 7.41L14 6l-6 6 6 6 1.41-1.41L10.83 12z", right: "M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"
  };
  var COUNTRIES = ["AT", "DE", "CH", "IT", "FR", "NL", "BE", "LU", "LI", "GB", "IE", "US", "CA", "AU", "NZ", "ES", "PT", "DK", "SE", "NO", "FI", "IS", "PL", "CZ", "SK", "HU", "SI", "HR", "BA", "RS", "RO", "BG", "GR", "TR", "UA", "EE", "LV", "LT", "BR", "MX", "AR", "JP", "IN", "ZA"];
  var ZONES = { Vienna: "AT", Berlin: "DE", Busingen: "DE", Zurich: "CH", Rome: "IT", Paris: "FR", Amsterdam: "NL", Brussels: "BE", Luxembourg: "LU", Vaduz: "LI", London: "GB", Dublin: "IE", Madrid: "ES", Lisbon: "PT", Copenhagen: "DK", Stockholm: "SE", Oslo: "NO", Helsinki: "FI", Warsaw: "PL", Prague: "CZ", Bratislava: "SK", Budapest: "HU", Ljubljana: "SI", Zagreb: "HR" };
  var TITLE_EVERY = 30000, REFRESH_EVERY = 20000, HERE_KEY = "fhempyRadioHere:" + device;
  var api = fhempyPageApi(device), root = $("#fhempyRadio");
  // found: {query, list, more, size, offset, error, busy}
  var S = null, busy = "", message = "", sorting = false, multi = false, ownOpen = false;
  var found = null, query = { name: "", tag: "", country: null }, timer = null, soon = null, typing = null, parts = {};

  /* The player of the browser lives as long as the page of FHEMWEB: in the
     Fresh UI the music goes on while other devices are looked at. */
  var P = window.fhempyRadioPlayer;
  if (!P || P.device !== device) {
    if (P) P.stop();
    P = window.fhempyRadioPlayer = makePlayer();
  }
  P.changed = function () { if (S) { drawPlayer(); drawLists(); } };
  P.step = step;

  // --- small helpers ---
  var fill = fhempyRadioText.fill, initials = fhempyRadioText.initials, hue = fhempyRadioText.hue, encode = fhempyRadioText.encode, BARS = fhempyRadioText.bars;
  function pick(entry) { return api.lang === "DE" ? entry[0] : entry[1]; }
  function t(key, sub) { var e = TEXTS[key]; return pick(sub === undefined ? e : e[sub]); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replaceAll('"', "&quot;"); }
  function icon(name) { return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + PATHS[name] + '"/></svg>'; }
  // private browsing may forbid localStorage
  function stored(key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } }
  function store(key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* not kept */ } }
  function here() { return stored(HERE_KEY) === "1" || !S.speakers.length; }
  function errorText(problem) {
    if (!problem) return "";
    return TEXTS.errors[problem.code] ? fill(t("errors", problem.code), problem.name || "") : problem.text;
  }
  function current() { return here() ? P.station || S.station : S.station; }
  function stateNow() { if (here()) return P.state;
    return busy && busy !== "stop" ? "connecting" : S.state;
  }
  function isFavorite(id) { return S.favorites.some(function (s) { return s.id === id; }); }
  function byId(id) {
    return S.favorites.concat(S.recent, found ? found.list : [], S.station ? [S.station] : [], P.station ? [P.station] : []).find(function (s) { return s.id === id; });
  }
  function logo(s) {
    return '<span class="ra-logo" style="--h:' + hue(s.name) + '"><b>' + esc(initials(s.name)) + "</b>" + (s.logo ? '<img src="' + esc(s.logo) + '" alt="" loading="lazy" referrerpolicy="no-referrer">' : "") + "</span>";
  }
  function button(act, id, sign, label, cls) { return '<button type="button" class="ra-ib ' + (cls || "") + '" data-ra="' + act + '" data-id="' + esc(id) + '" title="' + esc(label) + '" aria-label="' + esc(label) + '">' + icon(sign) + "</button>"; }
  function heart(s) { var on = isFavorite(s.id); return button(on ? "unlike" : "like", s.id, on ? "heart" : "heartline", t(on ? "unlike" : "like"), "ra-heart" + (on ? " on" : "")); }
  function put(name, html) { if (parts[name] !== html) { parts[name] = html; root.find(".ra-" + name).html(html); } }

  // --- the player of the browser ---
  function makePlayer() {
    var audio = new Audio(), sleeper = null, titles = null, watch = null, p;
    audio.preload = "none";
    function set(state) { p.state = state; session(); p.changed(); }
    function session() {
      if (!("mediaSession" in navigator)) return;
      navigator.mediaSession.playbackState = p.state === "playing" ? "playing" : "none";
      if (!p.station || p.state === "off" || !window.MediaMetadata) return;
      navigator.mediaSession.metadata = new MediaMetadata({ title: p.title || p.station.name, artist: p.artist || p.station.name, artwork: p.station.logo ? [{ src: p.station.logo }] : [] });
      [["play", function () { p.play(p.station); }], ["pause", p.stop], ["stop", p.stop], ["nexttrack", function () { p.step(1); }], ["previoustrack", function () { p.step(-1); }]].forEach(function (h) {
        try { navigator.mediaSession.setActionHandler(h[0], h[1]); } catch (e) { /* not known */ }
      });
    }
    function readTitle() {
      clearTimeout(titles);
      var station = p.station;
      api.call("get " + device + " title " + station.id, function (res) {
        if (p.station !== station || p.state === "off") return;
        if (!res.error && (res.title !== p.title || res.artist !== p.artist)) { p.title = res.title; p.artist = res.artist; session(); p.changed(); }
        if (!res.never) titles = setTimeout(readTitle, TITLE_EVERY);
      });
    }
    audio.addEventListener("playing", function () { if (p.state !== "off") { set("playing"); readTitle(); } });
    audio.addEventListener("waiting", function () { if (p.state === "playing") set("connecting"); });
    audio.addEventListener("error", function () { if (p.state !== "off") failed(); });
    audio.addEventListener("ended", function () { if (p.state !== "off") p.stop(); });
    // a stream goes on: after a pause of the system it starts again live
    audio.addEventListener("pause", function () { if (p.state === "playing" && !audio.ended) p.stop(); });
    function failed() {
      var insecure = window.location.protocol === "https:" && p.station.url.startsWith("http:");
      p.stop(); p.problem = { code: insecure ? "insecure" : "here" }; p.changed();
    }
    p = {
      device: device, state: "off", station: null, title: "", artist: "", problem: null, sleepUntil: 0, changed: function () { /* set by the page */ }, step: function () { /* set by the page */ },
      play: function (station) {
        clearTimeout(titles);
        p.station = station; p.title = p.artist = ""; p.problem = null;
        // browsers block http on an https page, many stations send both
        audio.src = window.location.protocol === "https:" ? station.url.replace(/^http:/, "https:") : station.url;
        set("connecting");
        var started = audio.play();
        if (started !== undefined) started.catch(function (e) { if (p.station === station && p.state !== "off" && e.name !== "AbortError") failed(); });
        if (!watch) watch = setInterval(mini, 700);
      },
      stop: function () {
        clearTimeout(titles); p.sleep(0);
        p.title = p.artist = "";
        set("off");
        audio.pause(); audio.removeAttribute("src"); audio.load();
        clearInterval(watch); watch = null; mini();
      },
      volume: function (v) {
        if (v !== undefined) audio.volume = v / 100;
        return Math.round(audio.volume * 100);
      },
      sleep: function (minutes) {
        clearTimeout(sleeper);
        p.sleepUntil = minutes ? Date.now() / 1000 + minutes * 60 : 0;
        if (minutes) sleeper = setTimeout(p.stop, minutes * 60000);
      }
    };
    // another page is shown and the music goes on: a small player floats there
    function mini() {
      var away = p.state !== "off" && !document.getElementById("fhempyRadio"), box = $("#fhempyRadioMini");
      if (!away) { box.remove(); return; }
      var html = logo(p.station) + '<a href="' + esc(FW_root + "?detail=" + encodeURIComponent(device)) + '" title="' + esc(t("open")) + '"><b>' + esc(p.station.name) + "</b><small>" + esc(p.title || t("live")) + "</small></a>" +
        '<button type="button" class="ra-ib" aria-label="' + esc(t("stop")) + '">' + icon("stop") + "</button>";
      if (!box.length) box = $('<div id="fhempyRadioMini" class="fhempyRadioLook"></div>').appendTo(document.body).on("click", "button", function () { p.stop(); });
      if (box.data("html") !== html) box.data("html", html).html(html).find("img").on("error", function () { $(this).remove(); });
    }
    return p;
  }

  function css() {
    if ($("#fhempyRadioCss").length) return;
    var line = "var(--md-outline-variant,#E1E5EA)", card = "var(--md-lowest,#fff)", muted = "var(--md-on-surface-variant,#5B6470)", text = "var(--md-on-surface,#1C2128)", main = "var(--md-primary,#2F6DB0)", soft = "var(--md-high,#E9EDF2)";
    $("head").append('<style id="fhempyRadioCss">' +
      ".fhempyRadioLook{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:" + text + ";text-align:left;font-size:15px;line-height:1.4}.fhempyRadioLook *{box-sizing:border-box}" +
      "#fhempyRadio{background:var(--md-low,#F4F5F7);border-radius:16px;padding:16px;margin:0 0 16px;max-width:980px}html.fhth #fhempyRadio{background:none;padding:0;margin:0;max-width:none}" +
      ".fhempyRadioLook button{font:inherit;cursor:pointer;margin:0;color:inherit}.fhempyRadioLook svg{display:block;width:24px;height:24px;fill:currentColor!important;margin:0}.fhempyRadioLook :focus-visible{outline:2px solid " + main + ";outline-offset:2px}" +
      "#fhempyRadio h3{font-size:18px;font-weight:600;color:inherit;margin:0;padding:0;flex:1}.ra-h{display:flex;align-items:center;gap:8px;margin:22px 0 10px;min-height:40px}" +
      ".fhempyRadioLook .ra-ib{width:44px;height:44px;border:0;border-radius:22px;background:transparent;color:" + muted + ";display:grid;place-items:center;padding:0;flex:none}.fhempyRadioLook .ra-ib:hover{background:" + soft + "}.fhempyRadioLook .ra-ib[disabled]{opacity:.35}.fhempyRadioLook .ra-heart.on{color:var(--md-error,#c9344a)}" +
      "#fhempyRadio .ra-b{border:1px solid var(--md-outline,#C9CED6);background:transparent;color:" + main + ";border-radius:20px;min-height:40px;padding:6px 16px;font-weight:600;font-size:14px}#fhempyRadio .ra-b.p{background:" + main + ";border-color:" + main + ";color:var(--md-on-primary,#fff)}#fhempyRadio .ra-b.t{border-color:transparent}" +
      ".ra-logo{position:relative;display:grid;place-items:center;width:48px;height:48px;border-radius:12px;overflow:hidden;flex:none;background:linear-gradient(135deg,hsl(var(--h) 55% 46%),hsl(calc(var(--h) + 40) 55% 32%));color:#fff}.ra-logo b{font-weight:700;font-size:16px;letter-spacing:.5px}.ra-logo img{position:absolute;inset:0;width:100%;height:100%;max-width:none;object-fit:contain;background:#fff;margin:0}" +
      // now playing
      ".ra-now{display:grid;grid-template-columns:200px minmax(0,1fr);gap:8px 28px;background:" + card + ";border:1px solid " + line + ";border-radius:24px;padding:22px;position:relative;overflow:hidden;align-items:center}.ra-now>*{position:relative}.ra-now:before{content:'';position:absolute;inset:0;background:radial-gradient(120% 140% at 0 0,hsl(var(--h) 70% 55% / .26),transparent 62%);pointer-events:none}" +
      ".ra-now>.ra-logo{width:200px;height:200px;border-radius:22px;box-shadow:0 8px 24px rgb(0 0 0 / .18)}.ra-now>.ra-logo b{font-size:56px}" +
      ".ra-info{min-width:0}.ra-name{font-size:26px;font-weight:700;line-height:1.2;overflow-wrap:anywhere}.ra-song{font-size:16px;color:" + muted + ";min-height:45px;margin:6px 0 0;overflow-wrap:anywhere}.ra-song b{color:" + text + ";font-weight:600;display:block}" +
      ".ra-live{display:inline-flex;align-items:center;gap:8px;font-size:13px;font-weight:600;color:" + muted + ";margin:0 0 6px;min-height:20px}.ra-live.on{color:var(--ok-text,#15713d)}" +
      ".ra-keys{display:flex;align-items:center;gap:8px;margin:10px 0 6px}.fhempyRadioLook .ra-big{width:68px;height:68px;border-radius:34px;background:" + main + ";color:var(--md-on-primary,#fff)}.fhempyRadioLook .ra-big:hover{background:" + main + ";filter:brightness(1.08)}.ra-big svg{width:36px;height:36px}.ra-big.wait svg{opacity:.35}.ra-big.wait:after{content:'';position:absolute;width:52px;height:52px;border-radius:50%;border:3px solid currentColor;border-right-color:transparent;animation:raTurn 1s linear infinite}@keyframes raTurn{to{transform:rotate(360deg)}}" +
      ".ra-line{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.ra-vol{display:flex;align-items:center;gap:10px;flex:1 1 220px;color:" + muted + "}#fhempyRadio .ra-vol input{flex:1;min-width:0;width:auto;height:44px;margin:0;padding:0;accent-color:" + main + "}.ra-vol output{width:34px;text-align:right;font-variant-numeric:tabular-nums}" +
      ".ra-sleep{display:inline-flex;align-items:center;gap:6px;color:" + muted + "}.ra-sleep.on{color:" + main + "}.ra-sleep svg{width:20px!important;height:20px!important}#fhempyRadio select,#fhempyRadio input[type=text]{height:44px;margin:0;border-radius:12px;border:1px solid " + line + ";background:" + card + ";color:" + text + ";padding:0 12px;font:inherit;max-width:100%;min-width:0}#fhempyRadio .ra-sleep select{border-color:transparent;background:transparent;color:inherit;padding:0 4px;height:40px}" +
      ".ra-where{grid-column:1/-1;border-top:1px solid " + line + ";padding-top:14px;margin-top:10px}.ra-where small{color:" + muted + ";display:block;margin:0 0 8px}.ra-chips{display:flex;gap:8px;flex-wrap:wrap}#fhempyRadio .ra-chip{display:inline-flex;align-items:center;gap:8px;border:1px solid " + line + ";background:" + card + ";border-radius:22px;min-height:44px;padding:4px 16px;font-size:14px;font-weight:500}#fhempyRadio .ra-chip svg{width:20px;height:20px}#fhempyRadio .ra-chip.on{background:" + main + ";border-color:" + main + ";color:var(--md-on-primary,#fff)}#fhempyRadio .ra-chip[disabled]{opacity:.5;cursor:default}#fhempyRadio .ra-chip.m{border-style:dashed}" +
      ".ra-msg{background:var(--md-error-container,#ffdad6);color:var(--md-on-error-container,#93000a);border-radius:14px;padding:12px 16px;margin:12px 0 0;overflow-wrap:anywhere}.ra-m{color:" + muted + ";margin:0 0 10px}" +
      // favorites
      ".ra-grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(128px,1fr))}.ra-tile{position:relative;min-width:0}#fhempyRadio .ra-tile>button.ra-open{display:block;width:100%;border:0;background:none;padding:0;text-align:left}.ra-tile .ra-logo{width:100%;height:auto;aspect-ratio:1;border-radius:18px;border:1px solid " + line + "}.ra-tile .ra-logo b{font-size:34px}.ra-tile.on .ra-logo{outline:3px solid " + main + ";outline-offset:2px}.ra-tile .ra-label{display:block;margin:8px 2px 0;font-size:14px;font-weight:600;line-height:1.3;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow-wrap:anywhere}.ra-tile .ra-bars{position:absolute;right:8px;top:8px;background:" + main + ";color:var(--md-on-primary,#fff);border-radius:14px;padding:6px 8px;height:28px}" +
      ".ra-move{display:flex;justify-content:space-between;margin-top:4px}" +
      ".ra-row{display:flex;gap:12px;overflow-x:auto;padding:3px 3px 8px;margin:0 -3px;scrollbar-width:thin}.ra-row .ra-tile{flex:0 0 92px}.ra-row .ra-tile .ra-label{font-size:13px;font-weight:500}.ra-row .ra-logo b{font-size:24px}" +
      // search
      ".ra-bar{display:flex;gap:10px;flex-wrap:wrap}.ra-field{position:relative;flex:1 1 240px}.ra-field>svg{position:absolute;left:12px;top:10px;color:" + muted + "}#fhempyRadio .ra-field input{width:100%;padding:0 46px 0 44px}.ra-field .ra-ib{position:absolute;right:0;top:0}.ra-genres{display:flex;gap:8px;overflow-x:auto;padding:12px 3px;margin:0 -3px;scrollbar-width:none}#fhempyRadio .ra-genres .ra-chip{flex:none;min-height:38px;padding:2px 14px}" +
      ".ra-list{display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(290px,1fr))}.ra-st{display:flex;align-items:center;background:" + card + ";border:1px solid " + line + ";border-radius:16px;padding-right:4px;min-width:0}.ra-st.on{border-color:" + main + "}#fhempyRadio .ra-st .ra-open{display:flex;align-items:center;gap:12px;flex:1;min-width:0;border:0;background:none;padding:8px 4px 8px 8px;text-align:left}.ra-st .ra-open>span:nth-child(2){flex:1;min-width:0}.ra-st b{font-weight:600}.ra-st .ra-t{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ra-st small.ra-t{color:" + muted + ";font-size:13px}.ra-st .ra-bars{color:" + main + "}" +
      ".ra-bars{display:inline-flex;align-items:flex-end;gap:3px;height:16px}.ra-bars i{width:4px;height:100%;background:currentColor;border-radius:2px;transform-origin:bottom;animation:raBeat .9s ease-in-out infinite alternate}.ra-bars i:nth-child(2){animation-delay:-.5s}.ra-bars i:nth-child(3){animation-delay:-.25s}@keyframes raBeat{from{transform:scaleY(.25)}to{transform:scaleY(1)}}" +
      ".ra-foot{margin:14px 0 0;display:flex;gap:10px;flex-wrap:wrap;align-items:center}.ra-own{margin-top:18px}.ra-own summary{cursor:pointer;color:" + main + ";font-weight:600;padding:10px 0}.ra-own .ra-bar input{flex:1 1 200px}.ra-src{color:" + muted + ";font-size:13px;margin:16px 0 0}#fhempyRadio .ra-src a{color:inherit;text-decoration:underline}" +
      "#fhempyRadioMini{position:fixed;right:16px;bottom:calc(20px + env(safe-area-inset-bottom));z-index:60;display:flex;align-items:center;gap:10px;background:" + card + ";border:1px solid " + line + ";border-radius:18px;padding:8px;box-shadow:0 6px 24px rgb(0 0 0 / .25);max-width:min(340px,calc(100vw - 32px))}#fhempyRadioMini a{flex:1;min-width:0;color:inherit;text-decoration:none}#fhempyRadioMini a *{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#fhempyRadioMini small{color:" + muted + "}" +
      "@media (max-width:600px){#fhempyRadio{padding:10px;border-radius:0}.ra-now{grid-template-columns:96px minmax(0,1fr);gap:4px 16px;padding:16px;border-radius:20px}.ra-now>.ra-logo{width:96px;height:96px;border-radius:16px}.ra-now>.ra-logo b{font-size:32px}.ra-ctl{grid-column:1/-1}.ra-name{font-size:20px}.ra-song{font-size:15px;min-height:42px;margin-top:2px}.ra-keys{justify-content:center;gap:14px;margin:12px 0 4px}.ra-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.ra-tile .ra-label{font-size:13px}.ra-list{grid-template-columns:minmax(0,1fr)}#fhempyRadioMini{bottom:calc(88px + env(safe-area-inset-bottom))}}" +
      "@media (prefers-reduced-motion:reduce){.ra-bars i{animation:none}}" +
      "</style>");
  }

  // --- drawing ---
  function emptyCard() {
    return '<div class="ra-now" style="--h:210"><span class="ra-logo" style="--h:210"><b style="font-size:0">' + icon("speaker") + '</b></span><div class="ra-info"><div class="ra-name">' + esc(t("nothing")) + '</div><div class="ra-song">' + esc(t("nothingHelp")) + "</div></div>" + where() + "</div>";
  }
  var STATE_TEXTS = { playing: "live", connecting: "connecting", off: "stopped" };
  function infoHtml(s, state) {
    var song = here() ? P : S, title = "", artist = "", live = state === "playing";
    if (state !== "off") { title = song.title; artist = song.artist; }
    var below = artist || (title ? "" : s.tags.join(" · "));
    return '<div class="ra-live' + (live ? " on" : "") + '">' + (live ? BARS : "") + esc(t(STATE_TEXTS[state])) + '</div><div class="ra-name">' + esc(s.name) + '</div><div class="ra-song">' + (title ? "<b>" + esc(title) + "</b>" : "") + esc(below) + "</div>";
  }
  function keysHtml(s, state) {
    var on = state !== "off", main = on ? "stop" : "play", step = S.favorites.length > 1 || (S.favorites.length && !isFavorite(s.id)) ? "" : "none";
    return '<div class="ra-keys">' + button("prev", "", "prev", t("prev"), step) + button(main, s.id, main, t(main), "ra-big" + (state === "connecting" ? " wait" : "")) + button("next", "", "next", t("next"), step) + heart(s) + "</div>";
  }
  function volumeHtml() {
    var volume = here() ? P.volume() : S.volume;
    if (!here() && !S.speakers.some(function (p) { return p.on && p.volume; })) return "";
    return '<label class="ra-vol" title="' + esc(t("volume")) + '">' + icon("volume") + '<input type="range" min="0" max="100" value="' + (volume || 0) + '" aria-label="' + esc(t("volume")) + '"><output>' + (volume === null ? "–" : volume) + "</output></label>";
  }
  function stationCard(s, state) {
    return '<div class="ra-now" style="--h:' + hue(s.name) + '">' + logo(s) + '<div class="ra-info">' + infoHtml(s, state) + (phone() ? '</div><div class="ra-ctl">' : "") + keysHtml(s, state) + '<div class="ra-line">' + volumeHtml() + (state === "off" ? "" : sleepSelect()) + "</div></div>" + where() + "</div>";
  }
  function drawPlayer() {
    // not under the finger
    if (root[0].querySelector(".ra-vol input:active")) return;
    var s = current(), text = message || errorText(here() ? P.problem : S.problem);
    put("player", (s ? stationCard(s, stateNow()) : emptyCard()) + (text ? '<div class="ra-msg" role="alert">' + esc(text) + "</div>" : ""));
    root.find(".ra-keys .none").prop("disabled", true);
  }
  function phone() { return window.matchMedia("(max-width:600px)").matches; }
  function sleepSelect() {
    var until = here() ? P.sleepUntil : S.sleep_until, at = until ? new Date(until * 1000) : null;
    var clock = at ? ("0" + at.getHours()).slice(-2) + ":" + ("0" + at.getMinutes()).slice(-2) : "";
    return '<label class="ra-sleep' + (until ? " on" : "") + '" title="' + esc(t("sleep")) + '">' + icon("sleep") + '<select aria-label="' + esc(t("sleep")) + '">' + (until ? '<option value="" selected>' + esc(fill(t("sleepAt"), clock)) + "</option>" : "") + '<option value="0"' + (until ? "" : " selected") + ">" + esc(t("sleepOff")) + "</option>" +
      [15, 30, 45, 60, 90, 120].map(function (m) { return '<option value="' + m + '">' + esc(fill(t("sleepIn"), m)) + "</option>"; }).join("") + "</select></label>";
  }
  function where() {
    if (!S.speakers.length) return '<div class="ra-where"><small style="margin:0">' + esc(t("noSpeakers")) + "</small></div>";
    var usable = S.speakers.filter(function (p) { return !p.problem; }).length;
    return '<div class="ra-where"><small>' + esc(t("where")) + '</small><div class="ra-chips">' + S.speakers.map(function (p) {
      var on = p.on && !here(), blocked = p.problem && !on;
      return '<button type="button" class="ra-chip' + (on ? " on" : "") + '" data-ra="speaker" data-id="' + esc(p.name) + '" aria-pressed="' + on + '"' + (blocked ? " disabled" : "") + (p.room ? ' title="' + esc(p.room) + '"' : "") + ">" + icon("speaker") + "<span>" + esc(p.label + (p.problem ? " (" + t(p.problem) + ")" : "")) + "</span></button>";
    }).join("") + '<button type="button" class="ra-chip' + (here() ? " on" : "") + '" data-ra="here" aria-pressed="' + here() + '">' + icon("here") + "<span>" + esc(t("here")) + "</span></button>" +
      (usable > 1 && !here() ? '<button type="button" class="ra-chip m' + (multiple() ? " on" : "") + '" data-ra="multi" aria-pressed="' + multiple() + '">' + esc(t("several")) + "</button>" : "") + "</div></div>";
  }
  function chosen() { return S.speakers.filter(function (p) { return p.on; }).map(function (p) { return p.name; }); }
  function multiple() { return multi || chosen().length > 1; }
  function playsNow(s) { var c = current(); return Boolean(c) && c.id === s.id && stateNow() !== "off"; }
  function tile(s, index, arrange) {
    var on = playsNow(s);
    return '<div class="ra-tile' + (on ? " on" : "") + '"><button type="button" class="ra-open" data-ra="tap" data-id="' + esc(s.id) + '" aria-label="' + esc(s.name) + '">' + logo(s) + '<span class="ra-label">' + esc(s.name) + "</span>" + (on ? BARS : "") + "</button>" +
      (arrange ? '<div class="ra-move">' + button("left", s.id, "left", t("left"), index ? "" : "none") + button("unlike", s.id, "close", t("unlike")) + button("right", s.id, "right", t("right"), index < S.favorites.length - 1 ? "" : "none") + "</div>" : "") + "</div>";
  }
  function row(s) {
    var on = playsNow(s), facts = [s.country && query.country !== s.country ? countryName(s.country) : "", s.tags.join(", "), s.bitrate ? s.bitrate + " kbit/s" : ""].filter(Boolean).join(" · ");
    return '<div class="ra-st' + (on ? " on" : "") + '"><button type="button" class="ra-open" data-ra="tap" data-id="' + esc(s.id) + '">' + logo(s) + '<span><b class="ra-t">' + esc(s.name) + '</b><small class="ra-t">' + esc(facts || " ") + "</small></span>" + (on ? BARS : "") + "</button>" + heart(s) + "</div>";
  }
  function drawLists() {
    var favorites = S.favorites;
    put("favorites", '<div class="ra-h"><h3>' + esc(t("favorites")) + "</h3>" + (favorites.length > 1 ? '<button type="button" class="ra-b t" data-ra="sort">' + esc(t(sorting ? "done" : "sort")) + "</button>" : "") + "</div>" +
      (favorites.length ? '<div class="ra-grid">' + favorites.map(function (s, i) { return tile(s, i, sorting); }).join("") + "</div>" : '<p class="ra-m">' + esc(t("noFavorites")) + "</p>"));
    var others = S.recent.filter(function (s) { return !isFavorite(s.id); });
    put("recent", others.length ? '<div class="ra-h"><h3>' + esc(t("recent")) + '</h3></div><div class="ra-row">' + others.map(function (s) { return tile(s); }).join("") + "</div>" : "");
    put("result", resultHtml());
    root.find(".ra-move .none").prop("disabled", true);
  }
  function resultHtml() {
    if (!found || (found.busy && !found.list.length)) return '<p class="ra-m">' + esc(t("loading")) + "</p>";
    if (found.error) return '<p class="ra-m">' + esc(found.error) + '</p><button type="button" class="ra-b" data-ra="again">' + esc(t("retry")) + "</button>";
    if (!found.list.length) return '<p class="ra-m">' + esc(t("none")) + "</p>";
    var more = '<div class="ra-foot"><button type="button" class="ra-b" data-ra="more">' + esc(t(found.busy ? "loading" : "more")) + "</button></div>";
    return (found.abroad ? '<p class="ra-m">' + esc(t("abroad")) + "</p>" : "") + '<div class="ra-list">' + found.list.map(row).join("") + "</div>" + (found.more ? more : "");
  }
  function countryName(code) {
    try { return new Intl.DisplayNames([api.lang === "DE" ? "de" : "en"], { type: "region" }).of(code); } catch (e) { return code; }
  }
  function guessCountry() {
    var zone = "", region = /-([A-Z]{2})\b/.exec(navigator.language || "");
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone.split("/").pop(); } catch (e) { /* unknown */ }
    return ZONES[zone] || (region ? region[1] : "");
  }
  function frame() {
    var codes = COUNTRIES.slice();
    if (query.country && !codes.includes(query.country)) codes.push(query.country);
    codes = codes.map(function (c) { return [c, countryName(c)]; }).sort(function (a, b) { return a[1].localeCompare(b[1]); });
    parts = {};
    root.html('<div class="ra-player"></div><div class="ra-favorites"></div><div class="ra-recent"></div><div class="ra-h"><h3>' + esc(t("find")) + '</h3></div><div class="ra-bar"><div class="ra-field">' + icon("search") + '<input type="text" id="raSearch" autocomplete="off" enterkeyhint="search" placeholder="' + esc(t("search")) + '" aria-label="' + esc(t("search")) + '">' + button("clear", "", "close", t("clear")) + "</div>" +
      '<select id="raCountry" aria-label="' + esc(t("country")) + '"><option value="">' + esc(t("world")) + "</option>" + codes.map(function (c) { return '<option value="' + c[0] + '"' + (c[0] === query.country ? " selected" : "") + ">" + esc(c[1]) + "</option>"; }).join("") + '</select></div><div class="ra-genres"></div><div class="ra-result"></div>' +
      '<details class="ra-own"><summary>' + esc(t("own")) + '</summary><p class="ra-m">' + esc(t("ownHelp")) + '</p><div class="ra-bar"><input type="text" id="raOwnName" maxlength="80" placeholder="' + esc(t("ownName")) + '" aria-label="' + esc(t("ownName")) + '"><input type="text" id="raOwnUrl" inputmode="url" autocapitalize="none" placeholder="https://" aria-label="URL"><button type="button" class="ra-b p" data-ra="own">' + esc(t("add")) + "</button></div></details>" +
      '<p class="ra-src">' + esc(t("source")) + ': <a href="https://www.radio-browser.info" target="_blank" rel="noopener noreferrer">radio-browser.info</a></p>');
    root.find(".ra-own").prop("open", ownOpen);
    root.find("[data-ra=clear]").hide();
    genres();
  }
  function genres() {
    put("genres", [""].concat(Object.keys(TEXTS.genres)).map(function (g) {
      return '<button type="button" class="ra-chip' + (g === query.tag ? " on" : "") + '" data-ra="genre" data-id="' + esc(g) + '" aria-pressed="' + (g === query.tag) + '">' + esc(g ? t("genres", g) : t("all")) + "</button>";
    }).join(""));
  }

  // --- talking to fhempy ---
  function search(more, abroad) {
    abroad = abroad || (more && found.abroad);
    var list = more ? found.list : [], offset = more ? found.offset + found.size : 0;
    var mine = found = { list: list, offset: offset, busy: true, more: more, abroad: abroad };
    drawLists();
    api.call("get " + device + " stations " + encode({ name: query.name, tag: query.tag, country: abroad ? "" : query.country, offset: offset }), function (res) {
      if (found !== mine) return;
      // somebody who types a name wants this station, wherever it is from
      if (!res.error && !res.stations.length && query.name && query.country && !abroad && !more) { search(false, true); return; }
      var known = {};
      list.forEach(function (s) { known[s.id] = true; });
      found = { list: list.concat((res.stations || []).filter(function (s) { return !known[s.id]; })), offset: offset, size: res.size, more: res.more, abroad: abroad, error: "" };
      if (res.error && !list.length) found.error = errorText({ code: res.code, text: res.error });
      drawLists();
    });
  }
  function use(res) {
    S = res; api.lang = res.lang;
    if (!P.station) P.station = null;
  }
  function refresh() {
    clearTimeout(timer);
    // the page was left
    if (!document.body.contains(root[0])) { if (window.FW_widgets) delete window.FW_widgets.fhempyRadio; return; }
    timer = setTimeout(refresh, REFRESH_EVERY);
    if (document.hidden || busy) return;
    api.call("get " + device + " status", function (res) {
      if (busy) return;
      if (res.error) {
        if (!S) root.text(res.error);
        return;
      }
      var first = !S;
      use(res);
      if (first) start();
      drawPlayer();
      drawLists();
    });
  }
  function start() {
    query.country = S.country;
    if (!S.country && (query.country = guessCountry())) api.apply({ action: "country", country: query.country }, function () { /* kept for set play */ });
    frame();
    search();
  }
  function send(data) {
    busy = data.action; message = "";
    drawPlayer();
    api.apply(data, function (res) {
      busy = "";
      if (res.error) message = res.error; else use(res);
      drawPlayer(); drawLists();
    });
  }
  function play(id) {
    var station = byId(id);
    if (!station) return;
    message = "";
    if (here()) { P.play(station); drawLists(); api.apply({ action: "heard", id: id }, function (res) { if (!res.error) { use(res); drawLists(); } }); return; }
    S.station = station; S.title = S.artist = ""; S.problem = null;
    send({ action: "play", id: id });
    drawLists();
  }
  function step(by) {
    if (!here()) { send({ action: "step", step: by }); return; }
    var ids = S.favorites.map(function (s) { return s.id; }), c = current(), i = c ? ids.indexOf(c.id) : -1;
    if (!ids.length) return;
    // another station plays: from the first or the last favorite
    if (i < 0 && by < 0) i = 0;
    play(ids[(i + by + ids.length) % ids.length]);
  }
  function stop() { if (here()) { P.stop(); drawLists(); } else send({ action: "stop" }); }
  function move(id, by) {
    var ids = S.favorites.map(function (s) { return s.id; }), i = ids.indexOf(id);
    S.favorites.splice(i + by, 0, S.favorites.splice(i, 1)[0]);
    ids.splice(i + by, 0, ids.splice(i, 1)[0]);
    drawLists();
    send({ action: "order", ids: ids });
  }
  var ACTS = {
    play: play, stop: stop, next: function () { step(1); }, prev: function () { step(-1); },
    tap: function (id) { var s = byId(id); if (s && playsNow(s)) stop(); else play(id); },
    like: function (id) { var s = byId(id); if (s) { S.favorites.push(s); drawLists(); send({ action: "add", id: id }); } },
    unlike: function (id) { S.favorites = S.favorites.filter(function (s) { return s.id !== id; }); sorting = sorting && S.favorites.length > 1; drawLists(); send({ action: "remove", id: id }); },
    sort: function () { sorting = !sorting; drawLists(); }, left: function (id) { move(id, -1); }, right: function (id) { move(id, 1); },
    here: function () {
      if (here()) return;
      var s = S.station, on = S.state !== "off";
      store(HERE_KEY, "1");
      // the music moves along; play has to begin within the tap
      if (on && s) P.play(s);
      if (on) send({ action: "stop" }); else { drawPlayer(); drawLists(); }
    },
    speaker: function (id) {
      var was = here(), moving = was && P.state !== "off" ? P.station : null, names = chosen();
      store(HERE_KEY, "0");
      if (was || !multiple()) names = [id];
      else if (!names.includes(id)) names.push(id);
      else if (names.length > 1) names.splice(names.indexOf(id), 1);
      if (moving) P.stop();
      S.speakers.forEach(function (p) { p.on = names.includes(p.name); });
      busy = "speakers"; message = ""; drawPlayer();
      api.apply({ action: "speakers", names: names }, function (res) {
        busy = "";
        if (res.error) message = res.error; else use(res);
        if (moving && !res.error && !res.problem) play(moving.id);
        drawPlayer(); drawLists();
      });
    },
    multi: function () {
      if (!multiple()) { multi = true; drawPlayer(); return; }
      multi = false;
      if (chosen().length > 1) { var first = chosen()[0]; S.speakers.forEach(function (p) { p.on = p.name === first; }); send({ action: "speakers", names: [first] }); } else drawPlayer();
    },
    genre: function (id) { query.tag = id; genres(); search(); },
    clear: function () { query.name = ""; $("#raSearch").val("").trigger("focus"); root.find("[data-ra=clear]").hide(); search(); },
    more: function () { if (!found.busy) search(true); }, again: function () { search(); },
    own: function () {
      var name = $("#raOwnName").val().trim(), url = $("#raOwnUrl").val().trim();
      send({ action: "own", name: name, url: url });
      if (name && /^https?:\/\/\S+$/i.test(url)) $("#raOwnName,#raOwnUrl").val("");
    }
  };
  root.addClass("fhempyRadioLook").off(".ra").on("click.ra", "[data-ra]", function () { ACTS[$(this).attr("data-ra")]($(this).attr("data-id")); });
  root.on("input.ra", ".ra-vol input", function () { $(this).next("output").text($(this).val()); if (here()) P.volume(Number($(this).val())); });
  root.on("change.ra", ".ra-vol input", function () { var v = Number($(this).val()); $(this).trigger("blur");
    if (here()) return;
    S.volume = v;
    send({ action: "loudness", volume: v }); });
  root.on("change.ra", ".ra-sleep select", function () {
    var v = Number($(this).val());
    if (here()) { P.sleep(v); drawPlayer(); } else send({ action: "sleep", minutes: v });
  });
  root.on("change.ra", "#raCountry", function () { query.country = $(this).val(); search(); });
  root.on("input.ra", "#raSearch", function () {
    query.name = $(this).val().trim();
    root.find("[data-ra=clear]").toggle(Boolean(query.name));
    clearTimeout(typing);
    typing = setTimeout(function () { search(); }, 450);
  });
  // the page can be inside the form of a FHEMWEB room, Enter would submit it
  root.on("keydown.ra", "input[type=text]", function (e) {
    if (e.key !== "Enter") return;
    e.preventDefault(); clearTimeout(typing);
    if (this.id === "raSearch") search(); else ACTS.own();
  });
  // a logo which can't be loaded: the initials stay
  root[0].addEventListener("error", function (e) { if (e.target.tagName === "IMG") e.target.remove(); }, true);
  // FHEMWEB tells each changed reading
  if (window.FW_widgets) {
    FW_widgets.fhempyRadio = {
      updateLine: function (d) {
        if (!d || !String(d[0]).startsWith(device + "-") || String(d[0]).endsWith("-ts")) return;
        clearTimeout(soon); soon = setTimeout(refresh, 250);
      }
    };
  }
  $(document).off("visibilitychange.ra").on("visibilitychange.ra", function () { if (!document.hidden) refresh(); });
  $(window).off("resize.ra").on("resize.ra", function () { if (S) drawPlayer(); });
  css();
  root.text(t("loading"));
  refresh();
}
