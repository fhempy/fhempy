/* Device pages (fhempy device_pages): a tile for every web page of the home,
   a tap opens it inside FHEM. The page runs isolated in a frame, FHEMWEB passes
   it on, so it works away from home too. */
/* global fhempyPageApi, FW_cmd, FW_root, $ */
/* One page in its frame inside of host, used by the list and by Fresh UI.
   on.info(page): name and address, on.path: start there instead of its start
   page, on.path is kept up to date. */
function fhempyDevicePage(device, id, host, on) {
  "use strict";
  // ping of an open page (ms), its session ends after 30 minutes without one
  var PING = 5 * 60000, SLOW = 20000;
  var TEXTS = {
    loading: ["Lädt …", "Loading …"],
    slow: ["Das dauert ungewöhnlich lange. Manche Seiten laufen nicht in FHEM, zu Hause kannst du sie direkt öffnen.",
      "This takes unusually long. Some pages don't work inside FHEM, at home you can open them directly."]
  };
  var api = fhempyPageApi(device), html = document.documentElement;
  var prefix = "", ended = false, slow = 0, sent = "", told = false, port = null;
  var wait = document.createElement("div"), frame = document.createElement("iframe");

  function t(key) { return TEXTS[key][api.lang === "DE" ? 0 : 1]; }
  // the colours of Fresh UI, null in the classic look
  function look() {
    if (!html.classList.contains("fhth")) return null;
    var css = getComputedStyle(html), colors = {}, names = { ground: "--bg", surface: "--surface", raised: "--surface-3", text: "--text", muted: "--muted", line: "--border",
      accent: "--accent", onaccent: "--on-accent", error: "--md-error", onerror: "--md-on-error", ok: "--ok" };
    Object.keys(names).forEach(function (key) { colors[key] = css.getPropertyValue(names[key]).trim(); });
    return { dark: html.classList.contains("fhth-dark"), colors: colors };
  }
  function relook() {
    var now = look(), text = JSON.stringify(now);
    if (!now || text === sent) return;
    sent = text;
    paint(now);
    if (!prefix) return;
    fetch(prefix + "/__fhempy/look", { method: "POST", body: text }).catch(function () { /* offline */ });
    if (port) port.postMessage(now);
  }
  function paint(now) {
    if (now) frame.style.colorScheme = now.dark ? "dark" : "light";
    else frame.style.colorScheme = "";
  }
  // names and colours of CSS are ASCII, btoa fails with anything else
  function b64(text) { return btoa(text.replace(/[^\x20-\x7e]/g, "")).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", ""); }
  function start() {
    var now = look();
    sent = JSON.stringify(now);
    paint(now);
    clearTimeout(slow);
    slow = setTimeout(function () { wait.textContent = t("slow"); }, SLOW);
    api.call("get " + device + " open " + id + (now ? " " + b64(sent) : ""), function (res) {
      if (ended) return;
      if (res.lang) api.lang = res.lang;
      if (res.error) { clearTimeout(slow); wait.textContent = res.error; host.appendChild(wait); return; }
      if (!told && on.info) on.info(res);
      told = true;
      prefix = res.prefix;
      frame.src = prefix + (on.path || res.path);
    });
  }
  function loaded() {
    clearTimeout(slow);
    wait.remove();
  }
  // fhempy was restarted or the computer slept: the session is gone
  function ping() {
    if (!prefix) return;
    fetch(prefix + "/__fhempy/ping").then(function (answer) { if (answer.status === 404 && !ended) start(); }, function () { /* offline */ });
  }
  function onMessage(event) {
    // the sandbox gives the page the origin "null"
    if (event.origin !== "null" || event.source !== frame.contentWindow || !event.data) return;
    var path = String(event.data.path || "");
    if (!path.startsWith("/")) return;
    if (event.data.fhempyPage === "loaded") {
      on.path = path;
      // only this page gets the look, not one the frame shows later
      port = event.ports[0];
      if (port && sent !== "null") port.postMessage(JSON.parse(sent));
      loaded();
    } else if (event.data.fhempyPage === "lost" && prefix) {
      // the page left its address, see tunnel.py
      frame.src = prefix + path;
    }
  }
  function end() {
    ended = true;
    clearTimeout(slow);
    clearInterval(timer);
    watch.disconnect();
    window.removeEventListener("message", onMessage);
    window.removeEventListener("focus", ping);
    frame.remove();
    wait.remove();
  }

  wait.className = "dp-wait";
  wait.setAttribute("role", "status");
  wait.textContent = t("loading");
  frame.className = "dp-frame";
  // without allow-same-origin: the page can't reach FHEM
  frame.setAttribute("sandbox", "allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads");
  frame.setAttribute("allow", "fullscreen; clipboard-write");
  frame.addEventListener("load", function () { if (prefix) loaded(); });
  host.append(frame, wait);
  window.addEventListener("message", onMessage);
  window.addEventListener("focus", ping);
  // Fresh UI shows another page: this one ends. It also tells a new look.
  var watch = new MutationObserver(function () { if (host.isConnected) relook(); else end(); });
  watch.observe(html, { attributes: true, attributeFilter: ["class", "style"] });
  if (document.getElementById("fhth")) watch.observe(document.getElementById("fhth"), { childList: true, subtree: true });
  var timer = setInterval(ping, PING);
  start();
  return { reload: start, end: end };
}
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
    menuOn: ["Im Menü zeigen", "Show in the menu"],
    menuOff: ["Aus dem Menü nehmen", "Remove from the menu"],
    problem: ["Die letzte Suche ist fehlgeschlagen:", "The last search failed:"]
  };
  var POLL = 3000, fresh = document.documentElement.classList.contains("fhth");
  var api = fhempyPageApi(device), root = $("#fhempyDevicePages");
  var pages = [], filter = "", searching = false, problem = "", view = null, showHidden = false;

  function t(key) { return TEXTS[key][api.lang === "DE" ? 0 : 1]; }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replaceAll('"', "&quot;"); }
  function find(id) { return pages.find(function (p) { return p.id === id; }); }
  function color(text) {
    var hue = 0;
    for (var i = 0; i < text.length; i++) hue = (hue * 31 + text.codePointAt(i)) % 360;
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
  function byName(a, b) { return (Number(b.online) - Number(a.online)) || a.name.localeCompare(b.name); }
  function drawList() {
    var words = filter.toLowerCase();
    var list = pages.filter(function (p) {
      return !words || (p.name + " " + p.about + " " + p.url + " " + p.device).toLowerCase().includes(words);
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
    root.toggleClass("dp-fresh", fresh);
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
      (fresh && !p.hidden ? '<button type="button" class="dp-b" data-do="menu">' + esc(t(p.menu ? "menuOff" : "menuOn")) + "</button>" : "") +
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
      else if (what === "menu") change({ action: "menu", id: p.id, menu: !p.menu }, close);
      else if (what === "remove") change({ action: "remove", id: p.id }, close);
      else change({ action: "forget", id: p.id }, function () { box.find("[data-do=forget]").text(t("forgotten")).prop("disabled", true); box.find("[data-do=close]").trigger("focus"); });
    });
  }

  // --- opened page ----------------------------------------------------------
  function icon(path) { return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + path + '"/></svg>'; }
  function open(p) {
    close();
    var box = $('<div class="dp-view" role="dialog" aria-modal="true" aria-label="' + esc(p.name) + '"><div class="dp-head">' +
      '<button type="button" data-do="back" aria-label="' + esc(t("back")) + '">' + icon("M15 5l-7 7 7 7") + "</button><b>" + esc(p.name) + "</b>" +
      '<button type="button" data-do="reload" title="' + esc(t("reload")) + '" aria-label="' + esc(t("reload")) + '">' + icon("M20 11a8 8 0 1 0-2 6M20 5v6h-6") + "</button>" +
      '<a href="' + esc(p.url) + '" target="_blank" rel="noopener noreferrer" title="' + esc(t("direct")) + '" aria-label="' + esc(t("direct")) + '">' + icon("M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5") + "</a>" +
      "</div></div>").appendTo("body");
    var page = fhempyDevicePage(device, p.id, box[0], {});
    view = { id: p.id, box: box, page: page };
    box.find("[data-do=back]").on("click", leave).trigger("focus");
    box.find("[data-do=reload]").on("click", page.reload);
  }
  function close() {
    if (!view) return;
    view.page.end();
    view.box.remove();
    view = null;
  }
  // not history.back(): that goes back inside of the page first
  function leave() {
    history.replaceState(null, "", location.pathname + location.search);
    close();
  }
  // #page=<id> in the address: back closes the page, reload opens it again
  function wanted() { return (/[#&]page=([0-9a-f]+)/.exec(location.hash) || [])[1]; }
  function follow() {
    var id = wanted(), p = id && find(id);
    if (!document.contains(root[0])) { close(); return; }
    if (!p) close();
    else if (view?.id !== id) open(p);
  }

  css();
  root.html('<p class="dp-note">' + esc(t("loading")) + "</p>");
  root.on("click", "[data-open]", function () {
    var id = $(this).data("open");
    if (fresh) {
      // the menu stays, Fresh UI follows its own links without a new page
      $("<a>").attr("href", FW_root + "#fresh-web/" + device + "/" + id).appendTo(root)[0].click();
      return;
    }
    history.pushState(null, "", "#page=" + id);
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
  $(window).off(".fhempyDevicePages").on("popstate.fhempyDevicePages", follow);
  load(function () { if (wanted()) follow(); });
}
