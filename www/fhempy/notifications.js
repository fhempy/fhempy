/* Notification center (fhempy notifications): bell with the number of open
   notifications on every FHEMWEB page (loaded as extension, the device is
   given in the script url) and the list on the detail page of the device.
   Changes come from fhempy with FW_runJavascript, nothing polls. */
/* global FW_cmd, FW_root, $ */
(function () {
  "use strict";
  var script = document.currentScript ? document.currentScript.src : "";
  var devMatch = script.match(/[?&]dev=([^&]+)/);
  var langMatch = script.match(/[?&]lang=([A-Z]+)/);
  var api = window.fhempyNotifications;
  if (!api) {
    api = window.fhempyNotifications = { dev: null, lang: "EN", count: 0, open: false, pageDev: null };
  }

  var T = {
    DE: {
      bell: "Benachrichtigungen", none: "Alles erledigt, keine Benachrichtigungen.", later: "Ausgeblendet und später",
      dismiss: "Ausblenden", snooze: "Später", details: "Änderungen anzeigen", hide: "Änderungen ausblenden",
      more: "Mehr erfahren", all: "Alle anzeigen", show: "Wieder anzeigen", running: "Läuft …",
      started: "Gestartet", failed: "Fehler", snoozed: "bis", dismissed: "ausgeblendet",
      times: { "1h": "1 Stunde", "4h": "4 Stunden", "1d": "Morgen", "1w": "1 Woche" },
      ago: function (s) {
        if (s < 60) return "gerade eben";
        if (s < 3600) return "vor " + Math.floor(s / 60) + " Min.";
        if (s < 86400) return "vor " + Math.floor(s / 3600) + " Std.";
        var d = Math.floor(s / 86400);
        return d === 1 ? "gestern" : "vor " + d + " Tagen";
      }
    },
    EN: {
      bell: "Notifications", none: "All done, no notifications.", later: "Dismissed and snoozed",
      dismiss: "Dismiss", snooze: "Later", details: "Show changes", hide: "Hide changes",
      more: "Learn more", all: "Show all", show: "Show again", running: "Running …",
      started: "Started", failed: "Error", snoozed: "until", dismissed: "dismissed",
      times: { "1h": "1 hour", "4h": "4 hours", "1d": "Tomorrow", "1w": "1 week" },
      ago: function (s) {
        if (s < 60) return "just now";
        if (s < 3600) return Math.floor(s / 60) + " min ago";
        if (s < 86400) return Math.floor(s / 3600) + " h ago";
        var d = Math.floor(s / 86400);
        return d === 1 ? "yesterday" : d + " days ago";
      }
    }
  };
  var ICONS = { error: "⛔", warning: "⚠️", info: "ℹ️" };

  function tr() { return T[api.lang] || T.EN; }

  function esc(text) {
    return String(text === undefined || text === null ? "" : text).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // release notes are mostly markdown: headings, lists, bold, links
  function markdown(text) {
    var out = [];
    String(text || "").split(/\r?\n/).forEach(function (line) {
      var html = esc(line)
        .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
        .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, function (m, label, url) {
          return '<a href="' + url + '" target="_blank" rel="noopener">' + label + "</a>";
        })
        .replace(/`([^`]+)`/g, "<code>$1</code>");
      var heading = line.match(/^#{1,6}\s+/);
      var bullet = line.match(/^\s*[-*]\s+/);
      if (heading) out.push('<div class="fhn-mh">' + html.replace(/^#{1,6}\s+/, "") + "</div>");
      else if (bullet) out.push('<div class="fhn-li">' + html.replace(/^\s*[-*]\s+/, "") + "</div>");
      else if (line.trim()) out.push("<div>" + html + "</div>");
    });
    return out.join("");
  }

  function cmd(text, done) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(text) + "&XHR=1", function (answer) { if (done) done(answer); });
  }

  function css() {
    if ($("#fhempyNotificationsCss").length) return;
    $("head").append('<style id="fhempyNotificationsCss">' +
      "#fhnBell{order:2;width:34px}#fhnBell .fhn-n{position:absolute;top:-5px;right:-6px;min-width:18px;height:18px;padding:0 5px;box-sizing:border-box;border-radius:9px;background:#2F6FB3;color:#fff;font:var(--fw-b,700) var(--fs-s,11px)/18px var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);text-align:center}" +
      "#fhnBell .fhn-n.warning{background:#C77700}#fhnBell .fhn-n.error{background:#C62828}" +
      ".fhn-pop{position:fixed;z-index:100001;width:min(430px,96vw);max-height:min(76vh,720px);display:flex;flex-direction:column;background:#fff;color:#1C2128;border-radius:16px;box-shadow:0 24px 64px rgba(0,0,0,.28);overflow:hidden}" +
      ".fhn,.fhn-pop{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);font-size:var(--fs-m,14px);text-align:left;line-height:1.4}" +
      ".fhn-head{display:flex;align-items:center;justify-content:space-between;padding:14px 16px;border-bottom:1px solid #E3E6EB;font-weight:var(--fw-b,700);font-size:var(--fs-m,15px)}" +
      ".fhn-head a,.fhn-head a:visited{font-weight:600;font-size:var(--fs-m,13px)!important;color:#2F6FB3!important;text-decoration:none;cursor:pointer}.fhn-list{overflow:auto}" +
      ".fhn-item{display:flex;gap:12px;padding:14px 16px;border-bottom:1px solid #EEF0F3}.fhn-item:last-child{border-bottom:0}" +
      ".fhn-ic{width:32px;height:32px;flex:none;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:var(--fs-l,16px);background:#EAF1FA}" +
      ".fhn-item.warning .fhn-ic{background:#FFF1D6}.fhn-item.error .fhn-ic{background:#FDE7E7}.fhn-body{flex:1;min-width:0}" +
      ".fhn-meta{font-size:var(--fs-s,12px);color:#69717D;margin-bottom:2px}.fhn-title{font-weight:var(--fw-b,650);font-size:var(--fs-m,14.5px);word-wrap:break-word}" +
      ".fhn-msg{color:#3D4450;margin-top:3px;word-wrap:break-word}.fhn-more{margin-top:6px;font-size:var(--fs-m,13px)}.fhn-more a,.fhn-more a:visited{font-size:var(--fs-m,13px)!important;color:#2F6FB3!important;cursor:pointer;text-decoration:none;margin-right:14px}" +
      ".fhn-det{display:none;margin-top:8px;padding:10px 12px;max-height:260px;overflow:auto;background:#F6F7F9;border-radius:10px;font-size:var(--fs-m,13px);color:#3D4450}" +
      ".fhn-det .fhn-mh{font-weight:var(--fw-b,700);margin:8px 0 2px}.fhn-det .fhn-mh:first-child{margin-top:0}.fhn-det .fhn-li{padding-left:14px;position:relative}.fhn-det .fhn-li:before{content:'•';position:absolute;left:2px}" +
      ".fhn-det code{font-size:var(--fs-s,12px);background:rgba(127,127,127,.15);border-radius:4px;padding:0 3px}.fhn-det a{font-size:inherit!important;color:#2F6FB3!important}" +
      ".fhn-acts{display:flex;flex-wrap:wrap;gap:6px 4px;margin-top:10px;align-items:center}" +
      ".fhn-b{border:0;border-radius:999px;padding:7px 14px;font-weight:600;font-size:var(--fs-m,13px);line-height:1.2;font-family:inherit;cursor:pointer;background:#EEF0F3;color:#1C2128}" +
      ".fhn-b.p{background:#2F6FB3;color:#fff}.fhn-b:hover{filter:brightness(.96)}.fhn-b.p:hover{filter:brightness(1.1)}.fhn-b[disabled]{opacity:.6;cursor:default}" +
      ".fhn-b.t{background:transparent;color:#69717D;padding:7px 8px}.fhn-snz{position:relative;display:inline-block}" +
      ".fhn-menu{position:absolute;bottom:110%;left:0;background:#fff;border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.2);padding:4px 0;z-index:3;min-width:130px}" +
      ".fhn-menu div{padding:7px 14px;cursor:pointer;white-space:nowrap}.fhn-menu div:hover{background:#EEF3FB}" +
      ".fhn-res{font-size:var(--fs-s,12px);color:#69717D}.fhn-res.err{color:#C62828}.fhn-prog{display:inline-block;width:12px;height:12px;border:2px solid #2F6FB3;border-right-color:transparent;border-radius:50%;animation:fhnspin 1s linear infinite;vertical-align:-2px;margin-right:6px}" +
      "@keyframes fhnspin{to{transform:rotate(360deg)}}.fhn-empty-msg{padding:28px 16px;text-align:center;color:#69717D}.fhn-empty-msg b{display:block;font-size:var(--fs-xl,26px);margin-bottom:6px}" +
      ".fhn-sec{padding:10px 16px 4px;font-size:var(--fs-s,11px);font-weight:var(--fw-b,700);letter-spacing:.07em;text-transform:uppercase;color:#69717D;background:#FAFBFC;border-bottom:1px solid #EEF0F3}" +
      ".fhn-item.later{opacity:.7}.fhn{max-width:760px;margin:8px 0 18px;background:#fff;color:#1C2128;border-radius:16px;border:1px solid #E3E6EB;overflow:hidden}" +
      "@media (prefers-color-scheme:dark){.fhn-pop,.fhn{background:#1F2329;color:#E6E8EB;border-color:#343A42}.fhn-head,.fhn-item,.fhn-sec{border-color:#343A42}.fhn-sec{background:#1A1D22}" +
      ".fhn-msg,.fhn-det{color:#C9CED6}.fhn-det{background:#181B20}.fhn-b{background:#2C3138;color:#E6E8EB}.fhn-b.p{background:#3D7CC2;color:#fff}.fhn-b.t{background:transparent;color:#9AA1AB}" +
      ".fhn-menu{background:#2C3138}.fhn-menu div:hover{background:#2A3340}.fhn-ic{background:#22303F}.fhn-item.warning .fhn-ic{background:#3A2E16}.fhn-item.error .fhn-ic{background:#3D1F1F}}" +
      "@media (max-width:600px){.fhn-pop{left:2vw!important;right:2vw!important;width:96vw}}" +
      "</style>");
  }

  function item(n, later) {
    var t = tr();
    var now = Date.now() / 1000;
    var meta = esc(n.source) + " · " + esc(t.ago(Math.max(0, now - (n.updated || now))));
    if (n.state === "snoozed") meta += " · " + esc(t.snoozed) + " " + esc(new Date(n.snoozed_until * 1000).toLocaleString(api.lang === "DE" ? "de-DE" : "en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit" }));
    if (n.state === "dismissed") meta += " · " + esc(t.dismissed);
    var html = '<div class="fhn-item ' + esc(n.level) + (later ? " later" : "") + '" data-key="' + esc(n.key) + '">' +
      '<div class="fhn-ic">' + (ICONS[n.level] || ICONS.info) + "</div><div class=\"fhn-body\">" +
      '<div class="fhn-meta">' + meta + "</div>" +
      '<div class="fhn-title">' + (n.progress ? '<span class="fhn-prog"></span>' : "") + esc(n.title) + "</div>";
    if (n.message) html += '<div class="fhn-msg">' + esc(n.message) + "</div>";
    if (n.details || n.url) {
      html += '<div class="fhn-more">';
      if (n.details) html += '<a class="fhn-dt">' + esc(t.details) + "</a>";
      if (n.url) html += '<a href="' + esc(n.url) + '" target="_blank" rel="noopener">' + esc(t.more) + " ↗</a>";
      html += "</div>";
      if (n.details) html += '<div class="fhn-det">' + markdown(n.details) + "</div>";
    }
    html += '<div class="fhn-acts">';
    (n.actions || []).forEach(function (a, i) {
      var target = a.url ? ' data-url="' + esc(a.url) + '"' : ' data-run="' + (i + 1) + '"';
      html += '<button type="button" class="fhn-b' + (i === 0 ? " p" : "") + '"' + target +
        (n.progress ? " disabled" : "") + ">" + esc(a.label) + "</button>";
    });
    if (later) {
      html += '<button type="button" class="fhn-b t fhn-show">' + esc(t.show) + "</button>";
    } else {
      html += '<span class="fhn-snz"><button type="button" class="fhn-b t fhn-later">' + esc(t.snooze) + " ▾</button></span>" +
        '<button type="button" class="fhn-b t fhn-dis">' + esc(t.dismiss) + "</button>";
    }
    html += '<span class="fhn-res"></span></div></div></div>';
    return html;
  }

  function render(box, data, withLater) {
    var t = tr();
    var html = "";
    if (!data.open.length) html += '<div class="fhn-empty-msg"><b>✓</b>' + esc(t.none) + "</div>";
    data.open.forEach(function (n) { html += item(n, false); });
    if (withLater && data.later.length) {
      html += '<div class="fhn-sec">' + esc(t.later) + "</div>";
      data.later.forEach(function (n) { html += item(n, true); });
    }
    box.html(html);
    box.find(".fhn-dt").on("click", function () {
      var det = $(this).closest(".fhn-body").find(".fhn-det");
      det.toggle();
      $(this).text(det.is(":visible") ? t.hide : t.details);
    });
    box.find("[data-run]").on("click", function () {
      var btn = $(this);
      var key = btn.closest(".fhn-item").data("key");
      var res = btn.closest(".fhn-acts").find(".fhn-res");
      btn.prop("disabled", true);
      res.removeClass("err").html('<span class="fhn-prog"></span>' + esc(t.running));
      cmd("set " + api.dev + " run " + key + " " + btn.data("run"), function (answer) {
        answer = String(answer || "").trim();
        if (answer) { res.addClass("err").text(t.failed + ": " + answer); btn.prop("disabled", false); } else res.text("✓ " + t.started);
      });
    });
    box.find("[data-url]").on("click", function () {
      var url = String($(this).data("url"));
      if (/^https?:\/\//.test(url)) { window.open(url, "_blank", "noopener"); return; }
      close();
      window.location.href = url.charAt(0) === "?" ? FW_root + url : url;
    });
    box.find(".fhn-dis").on("click", function () {
      cmd("set " + api.dev + " dismiss " + $(this).closest(".fhn-item").data("key"));
    });
    box.find(".fhn-show").on("click", function () { cmd("set " + api.dev + " undismiss_all"); });
    box.find(".fhn-later").on("click", function (e) {
      e.stopPropagation();
      var wrap = $(this).parent();
      if (wrap.find(".fhn-menu").length) { wrap.find(".fhn-menu").remove(); return; }
      var key = $(this).closest(".fhn-item").data("key");
      var menu = $('<div class="fhn-menu"></div>');
      $.each(t.times, function (value, label) {
        $("<div></div>").text(label).on("click", function () { cmd("set " + api.dev + " snooze " + key + " " + value); }).appendTo(menu);
      });
      wrap.append(menu);
    });
  }

  function load(done) {
    if (!api.dev) return;
    cmd("get " + api.dev + " list", function (answer) {
      var data;
      try { data = JSON.parse(answer); } catch (e) { return; }
      if (data.lang) api.lang = data.lang;
      api.count = data.open.length;
      var worst = "";
      ["info", "warning", "error"].forEach(function (l) { data.open.forEach(function (n) { if (n.level === l) worst = l; }); });
      badge(api.count, worst);
      done(data);
    });
  }

  function badge(count, level) {
    var bell = $("#fhnBell");
    if (!bell.length) return;
    bell.find(".fhn-n").remove();
    if (count) bell.append('<span class="fhn-n ' + esc(level || "") + '">' + (count > 99 ? "99+" : count) + "</span>");
    bell.attr("title", tr().bell + (count ? " (" + count + ")" : ""));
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

  var BELL_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z"/><path d="M10 21h4"/></svg>';

  function bell() {
    if ($("#fhnBell").length) return;
    var bar = toolbar();
    if (!bar) return;
    css();
    var btn = $('<button type="button" id="fhnBell" aria-label="' + esc(tr().bell) + '">' + BELL_SVG + "</button>");
    btn.on("click", function (e) { e.preventDefault(); e.stopPropagation(); if (api.open) close(); else show(); });
    if (linkColour()) btn.css("color", linkColour());
    bar.append(btn);
    load(function () { /* badge only */ });
  }

  function show() {
    css();
    close();
    api.open = true;
    var t = tr();
    var pop = $('<div class="fhn-pop" role="dialog"><div class="fhn-head"><span>' + esc(t.bell) +
      '</span><a href="' + FW_root + "?detail=" + encodeURIComponent(api.dev) + '">' + esc(t.all) + "</a></div>" +
      '<div class="fhn-list"></div></div>');
    $("body").append(pop);
    place(pop);
    pop.on("click", function (e) { e.stopPropagation(); if (!$(e.target).closest(".fhn-snz").length) pop.find(".fhn-menu").remove(); });
    load(function (data) { render(pop.find(".fhn-list"), data, false); });
    $(document).on("click.fhn", close);
    $(document).on("keydown.fhn", function (e) { if (e.key === "Escape") close(); });
  }

  function place(pop) {
    var b = $("#fhnBell");
    if (!b.length) return;
    var r = b[0].getBoundingClientRect();
    var right = Math.max(8, window.innerWidth - r.right - 8);
    pop.css({ top: r.bottom + 8 + "px", right: right + "px" });
  }

  function close() {
    api.open = false;
    $(".fhn-pop").remove();
    $(document).off("click.fhn keydown.fhn");
  }

  function refreshPage() {
    var box = $("#fhempyNotifications .fhn-list");
    if (!box.length || !api.pageDev) return;
    load(function (data) { render(box, data, true); });
  }

  // fhempy tells the open pages about every change
  api.changed = function (info) {
    if (!info || (api.dev && info.dev !== api.dev)) return;
    api.dev = info.dev;
    badge(info.count, info.level);
    if (api.open) load(function (data) { render($(".fhn-pop .fhn-list"), data, false); });
    refreshPage();
  };

  api.page = function (dev) {
    api.dev = api.dev || dev;
    api.pageDev = dev;
    css();
    var box = $("#fhempyNotifications");
    box.html('<div class="fhn"><div class="fhn-head"><span>' + esc(tr().bell) + '</span></div><div class="fhn-list"></div></div>');
    load(function (data) {
      box.find(".fhn-head span").text(tr().bell);
      render(box.find(".fhn-list"), data, true);
    });
  };

  if (devMatch && !api.bellLoaded) {
    api.bellLoaded = true;
    api.dev = decodeURIComponent(devMatch[1]);
    api.lang = langMatch && langMatch[1] === "DE" ? "DE" : "EN";
    $(bell);
  }
})();
