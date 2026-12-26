/* Search (fhempy search): one search box for everything in FHEM.
   FHEMWEB loads this script on every page as extension, the search device is
   given in the script url. Ctrl+K (Cmd+K) or / opens the box, the results
   come from "get <device> query <data>". */
/* global FW_cmd, FW_root, $ */
(function () {
  "use strict";
  var script = document.currentScript ? document.currentScript.src : "";
  var match = script.match(/[?&]search=([^&]+)/);
  if (!match || window.fhempySearchLoaded) return;
  window.fhempySearchLoaded = true;
  var device = decodeURIComponent(match[1]);
  var langMatch = script.match(/[?&]lang=([A-Z]+)/);
  var RECENT_KEY = "fhempySearchRecent";
  var MAX_RECENT = 8;

  var T = {
    DE: {
      placeholder: "Suchen oder Befehl eingeben …", button: "Suchen", none: "Nichts gefunden.",
      recent: "Zuletzt", tips: "Tipps", run: "Ausführen", done: "Erledigt", busy: "Lädt …",
      kinds: { action: "Schalten", device: "Geräte", room: "Räume", page: "Seiten", reading: "Readings",
        command: "Befehl", complete: "Vorschläge", help: "Hilfe", attr: "Attribute" },
      hints: [["Küche Licht an", "schaltet direkt"], ["Rollo Bad 50%", "Prozent setzen"],
        ["set ", "Befehle mit Vorschlägen (Tab)"], ["gerät:reading", "Readings finden"],
        ["Wohnzimmer", "Räume und Geräte"]],
      keys: "↑↓ wählen · Enter öffnen · Tab ergänzen · Esc schließen"
    },
    EN: {
      placeholder: "Search or type a command …", button: "Search", none: "Nothing found.",
      recent: "Recent", tips: "Tips", run: "Run", done: "Done", busy: "Loading …",
      kinds: { action: "Switch", device: "Devices", room: "Rooms", page: "Pages", reading: "Readings",
        command: "Command", complete: "Suggestions", help: "Help", attr: "Attributes" },
      hints: [["kitchen light on", "switches right away"], ["blind bath 50%", "set a percentage"],
        ["set ", "commands with suggestions (Tab)"], ["device:reading", "find readings"],
        ["living room", "rooms and devices"]],
      keys: "↑↓ select · Enter open · Tab complete · Esc close"
    }
  };
  var lang = langMatch && langMatch[1] === "DE" ? "DE" : "EN";
  var KIND_ICONS = { light: "💡", dimmer: "💡", blind: "🪟", thermostat: "🌡️", temperature: "🌡️", humidity: "💧",
    outlet: "🔌", "switch": "🔌", contact: "🚪", window: "🪟", motion: "🏃", lock: "🔒", speaker: "🎵", media: "🎵",
    fan: "🌀", smoke: "🔥", water: "💧", presence: "👤", vacuum: "🧹", button: "🔘", sensor: "📟" };
  var ICONS = { action: "⚡", device: "▣", room: "⌂", page: "☰", reading: "≈", command: "›_", complete: "↳", help: "?" };

  var state = { open: false, items: [], sel: 0, seq: 0, timer: null, lastQuery: null, answers: {}, asking: 0, wait: null, again: false, fresh: false };

  function tr() { return T[lang] || T.EN; }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function b64(obj) {
    var bytes = unescape(encodeURIComponent(JSON.stringify(obj)));
    return btoa(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function recent() {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]"); } catch (e) { return []; }
  }
  function remember(item) {
    if (item.kind === "complete") return;
    var list = recent().filter(function (r) { return !(r.title === item.title && r.kind === item.kind); });
    list.unshift({ kind: item.kind, title: item.title, sub: item.sub, go: item.go, device: item.device });
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, MAX_RECENT))); } catch (e) { /* full */ }
  }

  function css() {
    if ($("#fhempySearchCss").length) return;
    $("head").append('<style id="fhempySearchCss">' +
      "#fhempySearchBtn{order:1;padding:0 6px 0 11px}#fhempySearchBtn .fsq-bl{padding-right:5px}" +
      "#fhempySearchBtn kbd{font-weight:500;font-size:var(--fs-s,11px);line-height:1;font-family:inherit;color:inherit;background:rgba(127,127,127,.16);border-radius:999px;padding:5px 7px}" +
      "@media (max-width:720px){#fhempySearchBtn{padding:0;width:34px}#fhempySearchBtn .fsq-bl,#fhempySearchBtn kbd{display:none}}" +
      ".fsq-bg{position:fixed;inset:0;background:rgba(15,20,30,.42);z-index:100000;display:flex;align-items:flex-start;justify-content:center;padding-top:10vh}" +
      ".fsq{width:min(680px,94vw);max-height:76vh;display:flex;flex-direction:column;background:#fff;color:#1C2128;border-radius:16px;box-shadow:0 24px 64px rgba(0,0,0,.28);overflow:hidden;font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);font-size:var(--fs-m,14px);text-align:left}" +
      ".fsq-in{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid #E3E6EB}" +
      ".fsq-in span{font-size:var(--fs-l,18px);color:#69717D}.fsq-in input{flex:1;border:0;outline:0;font-size:var(--fs-l,17px);background:transparent;color:#1C2128;padding:4px 0}" +
      ".fsq-list{overflow:auto;padding:6px 0}.fsq-h{font-size:var(--fs-s,11px);color:#69717D;text-transform:uppercase;letter-spacing:.07em;font-weight:var(--fw-b,700);padding:10px 16px 4px}" +
      ".fsq-r{display:flex;align-items:center;gap:12px;padding:8px 16px;cursor:pointer;min-height:36px}.fsq-r.sel{background:#EEF3FB}" +
      ".fsq-ic{width:28px;height:28px;border-radius:8px;background:#EEF0F3;display:flex;align-items:center;justify-content:center;font-size:var(--fs-m,13px);color:#3D4450;flex:none}" +
      ".fsq-r.action .fsq-ic{background:#FFF1D6;color:#8A5A00}.fsq-r.command .fsq-ic,.fsq-r.complete .fsq-ic{background:#EEEBFD;color:#4C3FB0;font-family:var(--mono,monospace)}" +
      ".fsq-t{flex:1;min-width:0}.fsq-t b{display:block;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fsq-t i{display:block;font-style:normal;color:#69717D;font-size:var(--fs-s,12px);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".fsq-s{color:#3D4450;font-size:var(--fs-s,12px);background:#EEF0F3;border-radius:10px;padding:2px 8px;max-width:30%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".fsq-out{margin:0;padding:10px 16px;border-top:1px solid #E3E6EB;background:#F6F7F9;font:var(--fs-s,12px)/1.45 var(--mono,ui-monospace,Menlo,Consolas,monospace);white-space:pre-wrap;max-height:30vh;overflow:auto;display:none}" +
      ".fsq-out.ok{color:#1E6B34}.fsq-f{padding:8px 16px;border-top:1px solid #E3E6EB;color:#69717D;font-size:var(--fs-s,12px)}.fsq-e{padding:18px 16px;color:#69717D}@media (pointer:coarse){.fsq-f{display:none}}" +
      "@media (prefers-color-scheme:dark){.fsq{background:#1F2329;color:#E6E8EB}.fsq-in input{color:#E6E8EB}.fsq-in,.fsq-out,.fsq-f{border-color:#343A42}.fsq-r.sel{background:#2A3340}" +
      ".fsq-ic,.fsq-s{background:#2C3138;color:#C9CED6}.fsq-out{background:#181B20}.fsq-out.ok{color:#7FD39A}}" +
      "@media (max-width:600px){.fsq-bg{padding-top:0;align-items:stretch}.fsq{width:100vw;max-height:100vh;border-radius:0}}" +
      "</style>");
  }

  // Shared by search.js and notifications.js (same code in both, whichever
  // loads first builds it): a small toolbar at the top right of FHEMWEB.
  // The command field ends left of it, so no button sits inside the field.
  function toolbar() {
    var input = $("#hdr input.maininput");
    if (!input.length) return null;
    var bar = $("#fhempyTools");
    if (bar.length) return bar;
    if (!$("#fhempyToolsCss").length) $("head").append('<style id="fhempyToolsCss">' +
      "#fhempyTools{position:absolute;right:12px;top:10px;z-index:10;display:flex;align-items:center;gap:8px}" +
      "#fhempyTools>button{position:relative;display:inline-flex;align-items:center;justify-content:center;gap:8px;box-sizing:border-box;height:34px;min-width:34px;margin:0;padding:0;" +
      "border:1px solid rgba(127,127,127,.35);border-radius:999px;background:transparent;color:inherit;cursor:pointer;white-space:nowrap;" +
      "font:600 var(--fs-m,13px)/1 var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif)}" +
      "#fhempyTools>button:hover{background:rgba(127,127,127,.15)}#fhempyTools>button:focus-visible{outline:2px solid currentColor;outline-offset:2px}" +
      "#fhempyTools svg{width:18px;height:18px;flex:none;display:block}" +
      "</style>");
    bar = $('<div id="fhempyTools"></div>');
    $("body").append(bar);
    input.css("box-sizing", "border-box");
    var mine = null;
    function layout() {
      var r = input[0].getBoundingClientRect();
      bar.toggle(r.height > 0);
      if (!r.height) return;
      var fixed = $("#hdr").css("position") === "fixed";
      bar.css({ position: fixed ? "fixed" : "absolute",
        top: r.top + (fixed ? 0 : window.scrollY) + (r.height - bar.outerHeight()) / 2 + "px" });
      var room = Math.floor(bar[0].getBoundingClientRect().left - 12 - r.left);
      if (r.width > room + 1 && room > 60) {
        mine = room + "px";
        input.css("width", mine);
      }
    }
    // FHEMWEB styles (f18) set the width of the field on resize: shrink it again
    new MutationObserver(layout).observe(input[0], { attributes: true, attributeFilter: ["style"] });
    new MutationObserver(layout).observe(bar[0], { childList: true, subtree: true });
    $(window).on("resize", function () {
      // a wider window may give the field its own width back
      if (mine && input[0].style.width === mine) { input[0].style.width = ""; mine = null; }
      layout();
    });
    setTimeout(layout, 0);
    return bar;
  }

  // the colour of the menu links of the current FHEMWEB style
  function linkColour() {
    var c = $("#menu a").first().css("color") || "";
    return /rgba?\(\s*(?:0\s*,\s*){3}0\s*\)|transparent/.test(c) ? "" : c;
  }

  var SEARCH_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">' +
    '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 20 20"/></svg>';

  // the button sits in the toolbar at the top right of FHEMWEB, in every
  // style and on phones, and takes the colour of the menu links
  function button() {
    if ($("#fhempySearchBtn").length) return;
    var bar = toolbar();
    if (!bar) return;
    css();
    var input = $("#hdr input.maininput");
    var mac = /Mac|iPhone|iPad/.test(navigator.platform || "");
    // phones and tablets have no keyboard shortcut
    var touch = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
    var btn = $('<button type="button" id="fhempySearchBtn" title="' + esc(tr().button) + '" aria-label="' + esc(tr().button) + '">' +
      SEARCH_SVG + '<span class="fsq-bl">' + esc(tr().button) + "</span>" + (touch ? "" : "<kbd>" + (mac ? "⌘K" : "Ctrl K") + "</kbd>") + "</button>");
    btn.on("click", function (e) { e.preventDefault(); show(input.val() || ""); });
    if (linkColour()) btn.css("color", linkColour());
    bar.append(btn);
  }

  function show(text) {
    css();
    if (state.open) { $(".fsq-in input").focus().select(); return; }
    state.open = true;
    var bg = $('<div class="fsq-bg" role="dialog" aria-modal="true"><div class="fsq">' +
      '<div class="fsq-in"><span>🔍</span><input type="text" autocomplete="off" spellcheck="false" aria-label="' +
      esc(tr().button) + '" placeholder="' + esc(tr().placeholder) + '"></div>' +
      '<div class="fsq-list" role="listbox"></div><pre class="fsq-out"></pre><div class="fsq-f">' + esc(tr().keys) + "</div></div></div>");
    $("body").append(bg);
    bg.on("mousedown", function (e) { if (e.target === bg[0]) hide(); });
    var input = bg.find("input");
    input.on("input", function () { schedule(); });
    input.on("keydown", keys);
    input.val(text || "").focus();
    if (text) schedule(); else empty();
  }

  function hide() {
    state.open = false;
    state.lastQuery = null;
    state.answers = {};
    $(".fsq-bg").remove();
  }

  function empty() {
    var h = "";
    var list = recent();
    state.items = list;
    state.sel = 0;
    if (list.length) {
      h += '<div class="fsq-h">' + esc(tr().recent) + "</div>" + list.map(row).join("");
    }
    h += '<div class="fsq-h">' + esc(tr().tips) + "</div>";
    tr().hints.forEach(function (hint) {
      h += '<div class="fsq-r tip" data-fill="' + esc(hint[0]) + '"><div class="fsq-ic">?</div><div class="fsq-t"><b>' +
        esc(hint[0]) + "</b><i>" + esc(hint[1]) + "</i></div></div>";
    });
    $(".fsq-list").html(h);
    bindRows();
    mark();
  }

  /* no waiting for the next key: the question goes out at once, one at a
     time (the newest text when the answer is there), and answers for the
     same text are kept while the box is open. FW_cmd tells nothing about an
     error: without an answer the next question goes out after ASK_WAIT */
  var ASK_WAIT = 1000;
  function answered(seq) {
    if (state.asking !== seq) return;
    clearTimeout(state.wait);
    state.asking = 0;
  }
  function schedule() {
    clearTimeout(state.timer);
    if (state.asking) { state.again = true; return; }
    query();
  }

  function query() {
    var text = $(".fsq-in input").val() || "";
    if (!text.trim()) { state.lastQuery = null; empty(); return; }
    if (text === state.lastQuery) return;
    state.lastQuery = text;
    var seq = ++state.seq;
    if (state.answers[text]) { render(state.answers[text]); return; }
    var ask = { q: text };
    if (state.fresh) { ask.fresh = 1; state.fresh = false; }
    state.asking = seq;
    clearTimeout(state.wait);
    state.wait = setTimeout(function () {
      answered(seq);
      if (state.again && state.open) { state.again = false; query(); }
    }, ASK_WAIT);
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("get " + device + " query " + b64(ask)) + "&XHR=1", function (answer) {
      answered(seq);
      var data;
      try { data = JSON.parse(answer); } catch (e) {
        // empty: FHEM stopped waiting for fhempy, that isn't "nothing found"
        data = String(answer || "").trim() ? { results: [], error: answer } : { pending: true, wait: 1000 };
      }
      if (data.lang && T[data.lang]) lang = data.lang;
      if (!data.pending && !data.error) state.answers[text] = data.results || [];
      if (state.again && !state.asking) {
        state.again = false;
        if (($(".fsq-in input").val() || "") !== text) { query(); return; }
      }
      if (seq !== state.seq || !state.open) return;
      if (data.pending) { $(".fsq-list").html('<div class="fsq-e">' + esc(tr().busy) + "</div>"); state.lastQuery = null; state.timer = setTimeout(query, data.wait || 300); return; }
      render(data.results || []);
    });
  }

  function row(item, i) {
    return '<div class="fsq-r ' + esc(item.kind) + '" role="option" data-i="' + i + '"><div class="fsq-ic">' +
      esc((item.kind === "device" && KIND_ICONS[item.icon]) || ICONS[item.kind] || "•") + '</div><div class="fsq-t"><b>' + esc(item.title) + "</b>" +
      (item.sub ? "<i>" + esc(item.sub) + "</i>" : "") + "</div>" +
      (item.state ? '<span class="fsq-s">' + esc(item.state) + "</span>" : "") + "</div>";
  }

  function render(items) {
    state.items = items;
    state.sel = 0;
    if (!items.length) { $(".fsq-list").html('<div class="fsq-e">' + esc(tr().none) + "</div>"); return; }
    var h = "";
    var last = null;
    items.forEach(function (item, i) {
      if (item.kind !== last) {
        h += '<div class="fsq-h">' + esc(tr().kinds[item.kind] || item.kind) + "</div>";
        last = item.kind;
      }
      h += row(item, i);
    });
    $(".fsq-list").html(h);
    bindRows();
    mark();
  }

  function bindRows() {
    $(".fsq-r").on("mousemove", function () {
      var i = $(this).data("i");
      if (i !== undefined && i !== state.sel) { state.sel = i; mark(); }
    }).on("click", function () {
      var fill = $(this).data("fill");
      if (fill !== undefined) { $(".fsq-in input").val(fill).focus(); schedule(); return; }
      state.sel = $(this).data("i");
      choose(state.items[state.sel]);
    });
  }

  function mark() {
    $(".fsq-r").removeClass("sel").attr("aria-selected", "false");
    var el = $('.fsq-r[data-i="' + state.sel + '"]').addClass("sel").attr("aria-selected", "true");
    if (el.length && el[0].scrollIntoView) el[0].scrollIntoView({ block: "nearest" });
  }

  function keys(e) {
    var n = state.items.length;
    if (e.key === "Escape") { e.preventDefault(); hide(); return; }
    if (e.key === "ArrowDown" && n) { e.preventDefault(); state.sel = (state.sel + 1) % n; mark(); return; }
    if (e.key === "ArrowUp" && n) { e.preventDefault(); state.sel = (state.sel - 1 + n) % n; mark(); return; }
    if (e.key === "Tab") {
      var item = state.items[state.sel];
      var fill = item && item.go && item.go.fill;
      if (!fill && item && item.go && item.go.cmd) fill = item.go.cmd + " ";
      if (fill) { e.preventDefault(); $(".fsq-in input").val(fill); schedule(); }
      return;
    }
    if (e.key === "Enter") {
      e.preventDefault();
      clearTimeout(state.timer);
      var text = $(".fsq-in input").val() || "";
      if (text !== state.lastQuery && text.trim()) {
        // Enter right after typing: take the results of the current text
        state.lastQuery = null;
        state.enterPending = true;
        query();
        return;
      }
      if (n) choose(state.items[state.sel]);
    }
  }

  function output(text, ok) {
    var out = $(".fsq-out");
    out.toggleClass("ok", !!ok).text(text).show();
  }

  function choose(item) {
    if (!item || !item.go) return;
    remember(item);
    if (item.go.fill !== undefined) {
      $(".fsq-in input").val(item.go.fill).focus();
      schedule();
      return;
    }
    if (item.go.url !== undefined) {
      var url = item.go.url.charAt(0) === "?" || item.go.url.charAt(0) === "/" ? FW_root + item.go.url : item.go.url;
      hide();
      location.href = url;
      return;
    }
    if (item.go.cmd !== undefined) {
      output("› " + item.go.cmd, false);
      FW_cmd(FW_root + "?cmd=" + encodeURIComponent(item.go.cmd) + "&XHR=1", function (answer) {
        answer = (answer || "").replace(/\s+$/, "");
        output(answer ? answer : "✓ " + tr().done, !answer);
        // the command changed states (or devices): ask FHEM again
        state.lastQuery = null;
        state.answers = {};
        state.fresh = true;
        schedule();
      });
    }
  }

  // results arrived after Enter was pressed: open the first one
  var render0 = render;
  render = function (items) {
    render0(items);
    if (state.enterPending) {
      state.enterPending = false;
      if (items.length) choose(items[0]);
    }
  };

  $(document).on("keydown", function (e) {
    var tag = (e.target && e.target.tagName || "").toLowerCase();
    var typing = tag === "input" || tag === "textarea" || tag === "select" || (e.target && e.target.isContentEditable);
    if ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === "k" || e.key === "K")) {
      e.preventDefault();
      show(typing && e.target.classList.contains("maininput") ? e.target.value : "");
      return;
    }
    if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) {
      e.preventDefault();
      show();
    }
  });

  $(function () {
    css();
    button();
  });
})();
