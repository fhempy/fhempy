/* Device pages (fhempy device_pages): a tile for every web page of the home,
   a tap opens it inside FHEM. The page runs isolated in a frame, FHEMWEB passes
   it on, so it works away from home too. */
/* global fhempyPageApi, FW_cmd, FW_root, $ */
function fhempyDevicePages(device) {
  "use strict";
  // every text as [German, English]
  var TEXTS = {
    title: ["Geräteseiten", "Device pages"],
    intro: ["Die Weboberflächen deiner Geräte, direkt in FHEM. Das klappt zu Hause und unterwegs, ohne eigene Freigabe pro Seite.",
      "The web pages of your devices, right inside FHEM. This works at home and away, without a share for each page."],
    searching: ["Suche läuft, neue Seiten erscheinen von selbst …", "Searching, new pages show up by themselves …"],
    search: ["Neu suchen", "Search again"],
    filter: ["Seite suchen …", "Find a page …"],
    none: ["Noch keine Seite gefunden. Du kannst unten eine Adresse eintragen.", "No page found yet. You can enter an address below."],
    noMatch: ["Keine Seite passt dazu.", "No page matches."],
    mine: ["Deine FHEM-Geräte", "Your FHEM devices"],
    others: ["Weitere im Heimnetz", "More in your home network"],
    hidden: ["Ausgeblendet", "Hidden"],
    offline: ["bei der letzten Suche nicht erreichbar", "not reachable in the last search"],
    add: ["Eigene Adresse", "Own address"],
    addHint: ["z. B. 192.168.1.20 oder https://nas:5001", "e.g. 192.168.1.20 or https://nas:5001"],
    addGo: ["Hinzufügen", "Add"],
    more: ["Einstellungen von {n}", "Settings of {n}"],
    back: ["Zurück", "Back"],
    reload: ["Neu laden", "Reload"],
    direct: ["Direkt öffnen (nur zu Hause)", "Open directly (only at home)"],
    name: ["Name", "Name"],
    save: ["Speichern", "Save"],
    hide: ["Ausblenden", "Hide"],
    show: ["Wieder anzeigen", "Show again"],
    remove: ["Entfernen", "Remove"],
    forget: ["Anmeldung und Daten vergessen", "Forget login and data"],
    forgotten: ["Vergessen. Die Seite startet beim nächsten Öffnen frisch.", "Forgotten. The page starts fresh the next time."],
    close: ["Schließen", "Close"],
    loading: ["Lädt …", "Loading …"],
    slow: ["Das dauert ungewöhnlich lange. Manche Seiten laufen nicht in FHEM, zu Hause kannst du sie direkt öffnen.",
      "This takes unusually long. Some pages don't work inside FHEM, at home you can open them directly."],
    problem: ["Die letzte Suche ist fehlgeschlagen:", "The last search failed:"]
  };
  // ping of an open page (ms), its session ends after 30 minutes without one
  var PING = 5 * 60000, SLOW = 20000, POLL = 3000;
  var api = fhempyPageApi(device), root = $("#fhempyDevicePages");
  var pages = [], filter = "", searching = false, problem = "", view = null, showHidden = false;

  function t(key) { return TEXTS[key][api.lang === "DE" ? 0 : 1]; }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replace(/"/g, "&quot;"); }
  function find(id) { return pages.filter(function (p) { return p.id === id; })[0]; }
  function color(text) {
    var hue = 0;
    for (var i = 0; i < text.length; i++) hue = (hue * 31 + text.charCodeAt(i)) % 360;
    return "hsl(" + hue + ",45%,38%)";
  }

  function css() {
    if ($("#fhempyDevicePagesCss").length) return;
    var p = "#fhempyDevicePages";
    $("head").append('<style id="fhempyDevicePagesCss">' +
      p + "{--dp-bg:var(--surface,#fff);--dp-text:var(--text,#1c2128);--dp-muted:var(--muted,#5d6673);--dp-line:var(--border,#dfe3e8);--dp-acc:var(--accent,#2f6fb3);" +
      "font-family:var(--font,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif);font-size:15px;line-height:1.45;color:var(--dp-text);text-align:left;max-width:1100px;margin:0 0 16px}" +
      p + ":not(.dp-fresh){background:#f4f5f7;border-radius:16px;padding:18px}" +
      p + " *,.dp-view *,.dp-sheet *{box-sizing:border-box}" +
      p + " h2{margin:0 0 4px;font-size:22px}" + p + " h3{margin:20px 0 8px;font-size:14px;font-weight:600;color:var(--dp-muted)}" +
      p + " p{margin:0 0 14px;color:var(--dp-muted)}" +
      ".dp-bar{display:flex;gap:8px;flex-wrap:wrap}.dp-bar input{flex:1;min-width:180px}" +
      ".dp-in{height:44px;border:1px solid var(--dp-line);border-radius:12px;padding:0 14px;font:inherit;background:var(--dp-bg);color:var(--dp-text)}" +
      ".dp-b{height:44px;border:1px solid var(--dp-line);border-radius:12px;padding:0 16px;font:inherit;font-weight:600;background:var(--dp-bg);color:var(--dp-text);cursor:pointer}" +
      ".dp-b.p{background:var(--dp-acc);border-color:var(--dp-acc);color:var(--on-accent,#fff)}" +
      ".dp-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}" +
      ".dp-tile{display:flex;align-items:center;background:var(--dp-bg);border:1px solid var(--dp-line);border-radius:14px;min-width:0}" +
      ".dp-tile.off{opacity:.65}.dp-open{flex:1;min-width:0;display:flex;align-items:center;gap:12px;padding:12px 0 12px 12px;border:0;background:none;font:inherit;color:inherit;text-align:left;cursor:pointer}" +
      ".dp-tile:hover{border-color:var(--dp-acc)}.dp-i{flex:none;width:40px;height:40px;border-radius:11px;display:grid;place-items:center;color:#fff;font-weight:700;font-size:18px}" +
      ".dp-n{min-width:0}.dp-n b,.dp-n small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dp-n b{font-weight:600}.dp-n small{color:var(--dp-muted);font-size:13px}" +
      ".dp-m{flex:none;width:44px;height:64px;border:0;background:none;color:var(--dp-muted);font-size:20px;cursor:pointer}" +
      ".dp-l{border:0;background:none;color:var(--accent-text,var(--dp-acc));font:inherit;padding:8px 0;cursor:pointer}" +
      ".dp-note{margin:12px 0 0;color:var(--dp-muted)}.dp-err{margin:12px 0 0;color:var(--md-error,#b3261e)}" +
      p + " :focus-visible,.dp-view :focus-visible,.dp-sheet :focus-visible{outline:2px solid var(--accent,#2f6fb3);outline-offset:2px}" +
      // the opened page
      ".dp-view{position:fixed;inset:0;z-index:99990;display:flex;flex-direction:column;background:#fff;font:15px/1.4 var(--font,system-ui,sans-serif);text-align:left}" +
      ".dp-head{flex:none;display:flex;align-items:center;gap:2px;height:calc(48px + env(safe-area-inset-top));padding:env(safe-area-inset-top) 6px 0;background:#20262e;color:#fff}" +
      ".dp-head b{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600;padding:0 6px}" +
      ".dp-head button,.dp-head a{flex:none;min-width:44px;height:44px;display:grid;place-items:center;border:0;background:none;color:#fff!important;cursor:pointer;border-radius:10px}" +
      ".dp-head svg path{fill:none;stroke:#fff}.dp-head button:hover,.dp-head a:hover{background:#ffffff22}.dp-head svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}" +
      ".dp-frame{flex:1;width:100%;border:0;background:#fff}" +
      ".dp-wait{position:absolute;top:calc(48px + env(safe-area-inset-top));left:0;right:0;padding:14px 16px;text-align:center;color:#5d6673;pointer-events:none}" +
      // settings of a page
      ".dp-sheet{position:fixed;inset:0;z-index:99991;background:#0008;display:grid;place-items:center;font:15px/1.45 var(--font,system-ui,sans-serif)}" +
      ".dp-sheet form{background:var(--surface,#fff);color:var(--text,#1c2128);border-radius:16px;padding:20px;width:min(380px,92vw);display:grid;gap:10px;text-align:left;--dp-bg:var(--surface,#fff);--dp-text:var(--text,#1c2128);--dp-muted:var(--muted,#5d6673);--dp-line:var(--border,#dfe3e8);--dp-acc:var(--accent,#2f6fb3)}" +
      ".dp-sheet label{display:grid;gap:4px;font-weight:600}.dp-sheet small{color:var(--dp-muted);overflow-wrap:anywhere}" +
      "@media (max-width:600px){" + p + ":not(.dp-fresh){border-radius:0;padding:12px}.dp-grid{grid-template-columns:1fr}}" +
      "</style>");
  }

  // --- list ---------------------------------------------------------------
  function tile(p) {
    var about = p.url.replace(/^https?:\/\//, "").replace(/\/$/, "");
    if (p.about && p.about !== p.name) about = p.about + " · " + about;
    return '<div class="dp-tile' + (p.online ? "" : " off") + '"><button type="button" class="dp-open" data-open="' + esc(p.id) + '">' +
      '<span class="dp-i" style="background:' + color(p.name) + '" aria-hidden="true">' + esc((p.name.match(/[\p{L}\p{N}]/u) || ["?"])[0].toUpperCase()) + "</span>" +
      '<span class="dp-n"><b>' + esc(p.name) + "</b><small>" + esc(p.online ? about : t("offline")) + "</small></span></button>" +
      '<button type="button" class="dp-m" data-more="' + esc(p.id) + '" aria-label="' + esc(t("more").replace("{n}", p.name)) + '">⋮</button></div>';
  }
  function group(title, list) {
    if (!list.length) return "";
    return "<h3>" + esc(title) + '</h3><div class="dp-grid">' + list.map(tile).join("") + "</div>";
  }
  function byName(a, b) { return (b.online - a.online) || a.name.localeCompare(b.name); }
  function drawList() {
    var words = filter.toLowerCase();
    var list = pages.filter(function (p) {
      return !words || (p.name + " " + p.about + " " + p.url + " " + p.device).toLowerCase().indexOf(words) >= 0;
    }).sort(byName);
    var shown = list.filter(function (p) { return !p.hidden; });
    var hidden = list.filter(function (p) { return p.hidden; });
    var html = group(t("mine"), shown.filter(function (p) { return p.device; })) +
      group(t("others"), shown.filter(function (p) { return !p.device; }));
    if (!shown.length && !searching) html = '<p class="dp-note">' + esc(t(words ? "noMatch" : "none")) + "</p>";
    if (hidden.length) {
      html += showHidden ? group(t("hidden"), hidden)
        : '<button type="button" class="dp-l" data-hidden="1">' + esc(t("hidden")) + " (" + hidden.length + ")</button>";
    }
    root.find(".dp-list").html(html);
    root.find(".dp-state").text(searching ? t("searching") : "").toggle(searching);
    root.find(".dp-err").text(problem ? t("problem") + " " + problem : "").toggle(!!problem);
    root.find("[data-search]").prop("disabled", searching);
  }
  function draw() {
    root.toggleClass("dp-fresh", !!document.querySelector(".fhth-modpage"));
    root.html("<h2>" + esc(t("title")) + "</h2><p>" + esc(t("intro")) + "</p>" +
      '<div class="dp-bar"><input class="dp-in" type="search" data-filter="1" placeholder="' + esc(t("filter")) + '" aria-label="' + esc(t("filter")) + '">' +
      '<button type="button" class="dp-b" data-search="1">' + esc(t("search")) + "</button></div>" +
      '<div class="dp-state dp-note" role="status"></div><div class="dp-err" role="alert"></div><div class="dp-list"></div>' +
      "<h3>" + esc(t("add")) + '</h3><form class="dp-bar dp-add"><input class="dp-in" name="url" autocapitalize="none" autocomplete="off" placeholder="' + esc(t("addHint")) +
      '" aria-label="' + esc(t("add")) + '"><button class="dp-b">' + esc(t("addGo")) + "</button></form>");
    drawList();
  }
  function load(then) {
    api.call("get " + device + " pages", function (res) {
      if (res.error) {
        root.html('<p class="dp-err">' + esc(res.error) + "</p>");
        return;
      }
      var first = !root.children(".dp-list").length || api.lang !== res.lang;
      api.lang = res.lang;
      pages = res.pages;
      searching = res.searching;
      problem = res.problem;
      if (first) draw(); else drawList();
      if (searching) setTimeout(function () { if (document.contains(root[0])) load(); }, POLL);
      if (then) then();
    });
  }
  function change(data, then) {
    api.apply(data, function (res) {
      if (res.pages) pages = res.pages;
      problem = "";
      drawList();
      if (res.error) root.find(".dp-err").text(res.error).show();
      else if (then) then(res);
    });
  }

  // --- settings of a page ---------------------------------------------------
  function settings(p) {
    var button = document.activeElement;
    var box = $('<div class="dp-sheet" role="dialog" aria-modal="true"><form><b style="font-size:18px">' + esc(p.name) + "</b><small>" + esc(p.url) +
      '</small><label>' + esc(t("name")) + '<input class="dp-in" name="name" value="' + esc(p.name) + '"></label>' +
      '<button class="dp-b p">' + esc(t("save")) + "</button>" +
      '<button type="button" class="dp-b" data-do="hide">' + esc(t(p.hidden ? "show" : "hide")) + "</button>" +
      '<button type="button" class="dp-b" data-do="forget">' + esc(t("forget")) + "</button>" +
      (p.own ? '<button type="button" class="dp-b" data-do="remove">' + esc(t("remove")) + "</button>" : "") +
      '<button type="button" class="dp-l" data-do="close">' + esc(t("close")) + "</button></form></div>").appendTo("body");
    function close() { box.remove(); if (button) button.focus(); }
    box.find("input").trigger("focus");
    box.on("keydown", function (e) { if (e.key === "Escape") { e.stopPropagation(); close(); } });
    box.on("click", function (e) { if (e.target === box[0]) close(); });
    box.find("form").on("submit", function (e) {
      e.preventDefault();
      change({ action: "rename", id: p.id, name: box.find("input").val() }, close);
    });
    box.find("[data-do]").on("click", function () {
      var what = $(this).data("do");
      if (what === "close") close();
      else if (what === "hide") change({ action: "hide", id: p.id, hidden: !p.hidden }, close);
      else if (what === "remove") change({ action: "remove", id: p.id }, close);
      else change({ action: "forget", id: p.id }, function () { box.find("[data-do=forget]").text(t("forgotten")).prop("disabled", true); box.find("[data-do=close]").trigger("focus"); });
    });
  }

  // --- opened page ----------------------------------------------------------
  function icon(path) { return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + path + '"/></svg>'; }
  function open(p, path) {
    close();
    var box = $('<div class="dp-view" role="dialog" aria-modal="true" aria-label="' + esc(p.name) + '"><div class="dp-head">' +
      '<button type="button" data-do="back" aria-label="' + esc(t("back")) + '">' + icon("M15 5l-7 7 7 7") + "</button><b>" + esc(p.name) + "</b>" +
      '<button type="button" data-do="reload" title="' + esc(t("reload")) + '" aria-label="' + esc(t("reload")) + '">' + icon("M20 11a8 8 0 1 0-2 6M20 5v6h-6") + "</button>" +
      '<a href="' + esc(p.url) + '" target="_blank" rel="noopener noreferrer" title="' + esc(t("direct")) + '" aria-label="' + esc(t("direct")) + '">' + icon("M14 4h6v6M20 4l-9 9M18 14v6H4V6h6") + "</a>" +
      '</div><div class="dp-wait" role="status">' + esc(t("loading")) + "</div></div>").appendTo("body");
    var frame = document.createElement("iframe");
    frame.className = "dp-frame";
    frame.title = p.name;
    // without allow-same-origin: the page can't reach FHEM
    frame.setAttribute("sandbox", "allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads");
    frame.setAttribute("allow", "fullscreen; clipboard-write");
    view = { id: p.id, box: box, frame: frame, prefix: "", path: path || "" };
    view.slow = setTimeout(function () { box.find(".dp-wait").text(t("slow")); }, SLOW);
    frame.addEventListener("load", function () { if (view && view.frame === frame && view.prefix) loaded(); });
    box[0].appendChild(frame);
    box.find("[data-do=back]").on("click", leave).trigger("focus");
    box.find("[data-do=reload]").on("click", start);
    view.ping = setInterval(ping, PING);
    start();
  }
  function loaded() {
    clearTimeout(view.slow);
    view.box.find(".dp-wait").remove();
  }
  function start() {
    var mine = view;
    api.call("get " + device + " open " + mine.id, function (res) {
      if (view !== mine) return;
      if (res.error) { view.box.find(".dp-wait").text(res.error); return; }
      view.prefix = res.prefix;
      view.frame.src = res.prefix + (view.path || res.path);
    });
  }
  // fhempy was restarted or the computer slept: the session is gone
  function ping() {
    if (!view || !view.prefix) return;
    fetch(view.prefix + "/__fhempy/ping").then(function (answer) { if (answer.status === 404 && view) start(); }, function () { /* offline */ });
  }
  function close() {
    if (!view) return;
    clearTimeout(view.slow);
    clearInterval(view.ping);
    view.box.remove();
    view = null;
  }
  // not history.back(): that goes back inside of the page first
  function leave() {
    history.replaceState(null, "", location.pathname + location.search);
    close();
  }
  function onMessage(event) {
    if (!view || event.source !== view.frame.contentWindow || !event.data) return;
    var path = String(event.data.path || "");
    if (path.charAt(0) !== "/") return;
    if (event.data.fhempyPage === "loaded") {
      view.path = path;
      loaded();
    } else if (event.data.fhempyPage === "lost" && view.prefix) {
      // the page left its address, see tunnel.py
      view.frame.src = view.prefix + path;
    }
  }
  // #page=<id> in the address: back closes the page, reload opens it again
  function wanted() { return (/[#&]page=([0-9a-f]+)/.exec(location.hash) || [])[1]; }
  function follow() {
    var id = wanted(), p = id && find(id);
    if (!document.contains(root[0])) { close(); return; }
    if (!p) close();
    else if (!view || view.id !== id) open(p);
  }

  css();
  root.html('<p class="dp-note">' + esc(t("loading")) + "</p>");
  root.on("click", "[data-open]", function () {
    history.pushState(null, "", "#page=" + $(this).data("open"));
    follow();
  });
  root.on("click", "[data-more]", function () { settings(find(String($(this).data("more")))); });
  root.on("click", "[data-hidden]", function () { showHidden = true; drawList(); });
  root.on("click", "[data-search]", function () {
    searching = true;
    drawList();
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("set " + device + " search") + "&XHR=1", function () { load(); });
  });
  root.on("input", "[data-filter]", function () { filter = $(this).val(); drawList(); });
  root.on("submit", ".dp-add", function (e) {
    e.preventDefault();
    var input = $(this).find("input"), url = input.val().trim();
    if (!url) return;
    change({ action: "add", url: url }, function () { input.val(""); });
  });
  // the page of the classic look is drawn once, Fresh UI draws it again
  $(window).off(".fhempyDevicePages").on("popstate.fhempyDevicePages", follow)
    .on("focus.fhempyDevicePages", ping)
    .on("message.fhempyDevicePages", function (e) { onMessage(e.originalEvent); });
  load(function () { if (wanted()) follow(); });
}
