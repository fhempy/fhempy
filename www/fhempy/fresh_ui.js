/* Fresh UI (fhempy module fresh_ui).
   FHEMWEB loads this script on every page as extension (FWEXT). It draws a
   new layout around the page FHEMWEB delivered: sidebar, rooms as cards,
   clear device pages, own plots, command bar (Ctrl+K), event monitor and settings.
   Data comes from FHEMWEB itself (jsonlist2, set/attr commands, its
   longpoll), so the module only gives the settings in the script url and
   answers the command bar. Pages this script does not know are shown as
   FHEMWEB made them, inside the new layout. ?fresh_ui=off shows a page classic.
   Icons: Lucide (ISC license, https://lucide.dev). */
/* global FW_widgets, FW_longpoll, FW_replaceWidgets */
(function () {
  "use strict";
  if (window.fhthLoaded) return;
  window.fhthLoaded = true;

  var script = document.currentScript ? document.currentScript.src : "";
  function param(name) {
    var m = script.match(new RegExp("[?&]" + name + "=([^&]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }
  var DEV = param("dev");
  var LANG = param("lang") === "DE" ? "DE" : "EN";
  var VERSION = param("v");
  // first 10 hex digits of the sha256 of fresh_ui.css (checked by a test): a
  // new stylesheet gets a new url, the browser never mixes a new script with
  // an old cached stylesheet
  var CSS_HASH = "72f69d000c";
  var CFG = { instances: {}, favorites: [] };
  try {
    var raw = param("cfg").replace(/-/g, "+").replace(/_/g, "/");
    CFG = JSON.parse(decodeURIComponent(escape(atob(raw + "===".slice((raw.length + 3) % 4)))));
  } catch (e) { /* defaults */ }
  CFG.instances = CFG.instances || {};
  CFG.favorites = CFG.favorites || [];

  var DEFAULTS = { enabled: true, theme: "auto", accent: "blue", density: "comfortable" };
  var html = document.documentElement;
  var urlParams = new URLSearchParams(location.search);
  if (urlParams.get("fresh_ui") === "off" || !DEV) return;
  var CACHE_KEY = "fhthInstance:" + location.port + location.pathname;

  /* ---------- early: colours before the first paint ---------- */
  var guess = null;
  try { guess = JSON.parse(localStorage.getItem(CACHE_KEY) || "null"); } catch (e) { guess = null; }
  var names = Object.keys(CFG.instances);
  if (guess && CFG.instances[guess.name]) guess = Object.assign({ name: guess.name }, CFG.instances[guess.name]);
  else if (!guess && names.length === 1) guess = Object.assign({ name: names[0] }, CFG.instances[names[0]]);
  if (guess && guess.enabled === false) return;
  html.classList.add("fhth", "fhth-boot");
  var darkQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var phoneQuery = window.matchMedia ? window.matchMedia("(max-width:760px), (max-width:1000px) and (max-height:500px)") : { matches: false };
  function applyLook(inst) {
    inst = Object.assign({}, DEFAULTS, inst || {});
    var dark = inst.theme === "dark" || (inst.theme === "auto" && darkQuery && darkQuery.matches);
    html.classList.toggle("fhth-dark", !!dark);
    ["violet", "teal", "green", "orange", "pink"].forEach(function (a) { html.classList.toggle("fhth-accent-" + a, inst.accent === a); });
    html.classList.toggle("fhth-compact", inst.density === "compact");
  }
  applyLook(guess);
  var root = (document.head && document.head.getAttribute("root")) || "/fhem";
  var cssLink = document.createElement("link");
  cssLink.rel = "stylesheet";
  cssLink.href = root + "/fhempy/fresh_ui.css?v=" + encodeURIComponent(VERSION) + "&h=" + CSS_HASH;
  document.head.appendChild(cssLink);
  var bootTimer = setTimeout(function () { html.classList.remove("fhth-boot"); }, 4000);

  var ICONS = {
    "house": '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/> <path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "star": '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.12 2.12 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.12 2.12 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.12 2.12 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.12 2.12 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.12 2.12 0 0 0 1.597-1.16z"/>',
    "search": '<path d="m21 21-4.34-4.34"/> <circle cx="11" cy="11" r="8"/>',
    "layout-grid": '<rect width="7" height="7" x="3" y="3" rx="1"/> <rect width="7" height="7" x="14" y="3" rx="1"/> <rect width="7" height="7" x="14" y="14" rx="1"/> <rect width="7" height="7" x="3" y="14" rx="1"/>',
    "workflow": '<rect width="8" height="8" x="3" y="3" rx="2"/> <path d="M7 11v4a2 2 0 0 0 2 2h4"/> <rect width="8" height="8" x="13" y="13" rx="2"/>',
    "activity": '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>',
    "chart-line": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/> <path d="m19 9-5 5-4-4-3 3"/>',
    "settings": '<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"/> <circle cx="12" cy="12" r="3"/>',
    "sun-moon": '<path d="M12 2v2"/> <path d="M14.837 16.385a6 6 0 1 1-7.223-7.222c.624-.147.97.66.715 1.248a4 4 0 0 0 5.26 5.259c.589-.255 1.396.09 1.248.715"/> <path d="M16 12a4 4 0 0 0-4-4"/> <path d="m19 5-1.256 1.256"/> <path d="M20 12h2"/>',
    "sun": '<circle cx="12" cy="12" r="4"/> <path d="M12 2v2"/> <path d="M12 20v2"/> <path d="m4.93 4.93 1.41 1.41"/> <path d="m17.66 17.66 1.41 1.41"/> <path d="M2 12h2"/> <path d="M20 12h2"/> <path d="m6.34 17.66-1.41 1.41"/> <path d="m19.07 4.93-1.41 1.41"/>',
    "moon": '<path d="M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401"/>',
    "bell": '<path d="M10.268 21a2 2 0 0 0 3.464 0"/> <path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"/>',
    "plus": '<path d="M5 12h14"/> <path d="M12 5v14"/>',
    "chevron-right": '<path d="m9 18 6-6-6-6"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-left": '<path d="m15 18-6-6 6-6"/>',
    "chevron-up": '<path d="m18 15-6-6-6 6"/>',
    "ellipsis": '<circle cx="12" cy="12" r="1"/> <circle cx="19" cy="12" r="1"/> <circle cx="5" cy="12" r="1"/>',
    "pencil": '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/> <path d="m15 5 4 4"/>',
    "copy": '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/> <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    "trash-2": '<path d="M10 11v6"/> <path d="M14 11v6"/> <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/> <path d="M3 6h18"/> <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    "lightbulb": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/> <path d="M9 18h6"/> <path d="M10 22h4"/>',
    "lamp-floor": '<path d="M12 10v12"/> <path d="M17.929 7.629A1 1 0 0 1 17 9H7a1 1 0 0 1-.928-1.371l2-5A1 1 0 0 1 9 2h6a1 1 0 0 1 .928.629z"/> <path d="M9 22h6"/>',
    "blinds": '<path d="M3 3h18"/> <path d="M20 7H8"/> <path d="M20 11H8"/> <path d="M10 19h10"/> <path d="M8 15h12"/> <path d="M4 3v14"/> <circle cx="4" cy="19" r="2"/>',
    "thermometer": '<path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0"/>',
    "droplets": '<path d="M7 16.3c2.2 0 4-1.83 4-4.05 0-1.16-.57-2.26-1.71-3.19S7.29 6.75 7 5.3c-.29 1.45-1.14 2.84-2.29 3.76S3 11.1 3 12.25c0 2.22 1.8 4.05 4 4.05"/> <path d="M12.56 6.6A11 11 0 0 0 14 3.02c.5 2.5 2 4.9 4 6.5s3 3.5 3 5.5a6.98 6.98 0 0 1-11.91 4.97"/>',
    "door-open": '<path d="M10 21H2"/> <path d="M10 3H7a2 2 0 0 0-2 2v16"/> <path d="M14 12h.01"/> <path d="M19 21V5a2 2 0 0 0-1.675-1.974l-6.163-1.013A1 1 0 0 0 10 3v18a1 1 0 0 0 1.124.992z"/> <path d="M22 21h-3"/>',
    "door-closed": '<path d="M19 21V5a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v16"/> <path d="M2 21h20"/> <path d="M9 12h.01"/>',
    "wind": '<path d="M12.8 19.6A2 2 0 1 0 14 16H2"/> <path d="M17.5 8a2.5 2.5 0 1 1 2 4H2"/> <path d="M9.8 4.4A2 2 0 1 1 11 8H2"/>',
    "plug": '<path d="M12 22v-5"/> <path d="M15 8V2"/> <path d="M17 8a1 1 0 0 1 1 1v4a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V9a1 1 0 0 1 1-1z"/> <path d="M9 8V2"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/> <circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
    "zap": '<path d="M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z"/>',
    "speaker": '<rect width="16" height="20" x="4" y="2" rx="2"/> <path d="M12 6h.01"/> <circle cx="12" cy="14" r="4"/> <path d="M12 14h.01"/>',
    "tv": '<path d="m17 2-5 5-5-5"/> <rect width="20" height="15" x="2" y="7" rx="2"/>',
    "power": '<path d="M12 2v10"/> <path d="M18.4 6.6a9 9 0 1 1-12.77.04"/>',
    "sofa": '<path d="M20 9V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v3"/> <path d="M2 16a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-5a2 2 0 0 0-4 0v1.5a.5.5 0 0 1-.5.5h-11a.5.5 0 0 1-.5-.5V11a2 2 0 0 0-4 0z"/> <path d="M4 18v2"/> <path d="M20 18v2"/> <path d="M12 4v9"/>',
    "cooking-pot": '<path d="M2 12h20"/> <path d="M20 12v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8"/> <path d="m4 8 16-4"/> <path d="m8.86 6.78-.45-1.81a2 2 0 0 1 1.45-2.43l1.94-.48a2 2 0 0 1 2.43 1.46l.45 1.8"/>',
    "bed-double": '<path d="M2 20v-8a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v8"/> <path d="M4 10V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v4"/> <path d="M12 4v6"/> <path d="M2 18h20"/>',
    "bath": '<path d="M10 4 8 6"/> <path d="M17 19v2"/> <path d="M2 12h20"/> <path d="M7 19v2"/> <path d="M9 5 7.621 3.621A2.121 2.121 0 0 0 4 5v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5"/>',
    "briefcase": '<path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/> <rect width="20" height="14" x="2" y="6" rx="2"/>',
    "trees": '<path d="M10 10v.2A3 3 0 0 1 8.9 16H5a3 3 0 0 1-1-5.8V10a3 3 0 0 1 6 0"/> <path d="M7 16v6"/> <path d="M13 19v3"/> <path d="M12 19h8.3a1 1 0 0 0 .7-1.7L18 14h.3a1 1 0 0 0 .7-1.7L16 9h.2a1 1 0 0 0 .8-1.7L13 3l-1.4 1.5"/>',
    "car": '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/> <circle cx="7" cy="17" r="2"/> <path d="M9 17h6"/> <circle cx="17" cy="17" r="2"/>',
    "baby": '<path d="M10 16c.5.3 1.2.5 2 .5s1.5-.2 2-.5"/> <path d="M15 12h.01"/> <path d="M19.38 6.813A9 9 0 0 1 20.8 10.2a2 2 0 0 1 0 3.6 9 9 0 0 1-17.6 0 2 2 0 0 1 0-3.6A9 9 0 0 1 12 3c2 0 3.5 1.1 3.5 2.5s-.9 2.5-2 2.5c-.8 0-1.5-.4-1.5-1"/> <path d="M9 12h.01"/>',
    "warehouse": '<path d="M18 21V10a1 1 0 0 0-1-1H7a1 1 0 0 0-1 1v11"/> <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 1.132-1.803l7.95-3.974a2 2 0 0 1 1.837 0l7.948 3.974A2 2 0 0 1 22 8z"/> <path d="M6 13h12"/> <path d="M6 17h12"/>',
    "sliders-horizontal": '<path d="M10 5H3"/> <path d="M12 19H3"/> <path d="M14 3v4"/> <path d="M16 17v4"/> <path d="M21 12h-9"/> <path d="M21 19h-5"/> <path d="M21 5h-7"/> <path d="M8 10v4"/> <path d="M8 12H3"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/> <path d="M3 3v5h5"/> <path d="M12 7v5l4 2"/>',
    "code": '<path d="m16 18 6-6-6-6"/> <path d="m8 6-6 6 6 6"/>',
    "circle-help": '<circle cx="12" cy="12" r="10"/> <path d="M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5"/> <path d="M12 17h.01"/>',
    "refresh-cw": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/> <path d="M21 3v5h-5"/> <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/> <path d="M8 16H3v5"/>',
    "play": '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"/>',
    "pause": '<rect x="14" y="3" width="5" height="18" rx="1"/> <rect x="5" y="3" width="5" height="18" rx="1"/>',
    "clock": '<circle cx="12" cy="12" r="10"/> <path d="M12 6v6l4 2"/>',
    "file-text": '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/> <path d="M14 2v5a1 1 0 0 0 1 1h5"/> <path d="M10 9H8"/> <path d="M16 13H8"/> <path d="M16 17H8"/>',
    "external-link": '<path d="M15 3h6v6"/> <path d="M10 14 21 3"/> <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    "terminal": '<path d="M12 19h8"/> <path d="m4 17 6-6-6-6"/>',
    "triangle-alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/> <path d="M12 9v4"/> <path d="M12 17h.01"/>',
    "list-filter": '<path d="M2 5h20"/> <path d="M6 12h12"/> <path d="M9 19h6"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/> <circle cx="12" cy="7" r="4"/>',
    "layers": '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/> <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12"/> <path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"/>',
    "info": '<circle cx="12" cy="12" r="10"/> <path d="M12 16v-4"/> <path d="M12 8h.01"/>',
    "palette": '<path d="M12 22a1 1 0 0 1 0-20 10 9 0 0 1 10 9 5 5 0 0 1-5 5h-2.25a1.75 1.75 0 0 0-1.4 2.8l.3.4a1.75 1.75 0 0 1-1.4 2.8z"/> <circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/> <circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/> <circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/> <circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/>',
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/> <path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "house-plug": '<path d="M10 12V8.964"/> <path d="M14 12V8.964"/> <path d="M15 12a1 1 0 0 1 1 1v2a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2a1 1 0 0 1 1-1z"/> <path d="M8.5 21H5a2 2 0 0 1-2-2v-9a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2h-5a2 2 0 0 1-2-2v-2"/>',
    "download": '<path d="M12 15V3"/> <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/> <path d="m7 10 5 5 5-5"/>',
    "shield-check": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/> <path d="m9 12 2 2 4-4"/>',
    "cpu": '<path d="M12 20v2"/> <path d="M12 2v2"/> <path d="M17 20v2"/> <path d="M17 2v2"/> <path d="M2 12h2"/> <path d="M2 17h2"/> <path d="M2 7h2"/> <path d="M20 12h2"/> <path d="M20 17h2"/> <path d="M20 7h2"/> <path d="M7 20v2"/> <path d="M7 2v2"/> <rect x="4" y="4" width="16" height="16" rx="2"/> <rect x="8" y="8" width="8" height="8" rx="1"/>',
    "keyboard": '<path d="M10 8h.01"/> <path d="M12 12h.01"/> <path d="M14 8h.01"/> <path d="M16 12h.01"/> <path d="M18 8h.01"/> <path d="M6 8h.01"/> <path d="M7 16h10"/> <path d="M8 12h.01"/> <rect width="20" height="16" x="2" y="4" rx="2"/>',
    "monitor": '<rect width="20" height="14" x="2" y="3" rx="2"/> <line x1="8" x2="16" y1="21" y2="21"/> <line x1="12" x2="12" y1="17" y2="21"/>',
    "grip-vertical": '<circle cx="9" cy="12" r="1"/> <circle cx="9" cy="5" r="1"/> <circle cx="9" cy="19" r="1"/> <circle cx="15" cy="12" r="1"/> <circle cx="15" cy="5" r="1"/> <circle cx="15" cy="19" r="1"/>',
    "eye": '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/> <circle cx="12" cy="12" r="3"/>',
    "eye-off": '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.8 10.8 0 0 1-1.444 2.49"/> <path d="M14.084 14.158a3 3 0 0 1-4.242-4.242"/> <path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143"/> <path d="m2 2 20 20"/>',
    "sparkles": '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"/> <path d="M20 2v4"/> <path d="M22 4h-4"/> <circle cx="4" cy="20" r="2"/>',
    "x": '<path d="M18 6 6 18"/> <path d="m6 6 12 12"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "wifi": '<path d="M12 20h.01"/> <path d="M2 8.82a15 15 0 0 1 20 0"/> <path d="M5 12.859a10 10 0 0 1 14 0"/> <path d="M8.5 16.429a5 5 0 0 1 7 0"/>',
    "wifi-off": '<path d="M12 20h.01"/> <path d="M8.5 16.429a5 5 0 0 1 7 0"/> <path d="M5 12.859a10 10 0 0 1 5.17-2.69"/> <path d="M19 12.859a10 10 0 0 0-2.007-1.523"/> <path d="M2 8.82a15 15 0 0 1 4.177-2.643"/> <path d="M22 8.82a15 15 0 0 0-11.288-3.764"/> <path d="m2 2 20 20"/>',
    "gauge": '<path d="m12 14 4-4"/> <path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    "flame": '<path d="M12 3q1 4 4 6.5t3 5.5a1 1 0 0 1-14 0 5 5 0 0 1 1-3 1 1 0 0 0 5 0c0-2-1.5-3-1.5-5q0-2 2.5-4"/>',
    "fan": '<path d="M10.827 16.379a6.082 6.082 0 0 1-8.618-7.002l5.412 1.45a6.082 6.082 0 0 1 7.002-8.618l-1.45 5.412a6.082 6.082 0 0 1 8.618 7.002l-5.412-1.45a6.082 6.082 0 0 1-7.002 8.618z"/> <path d="M12 12v.01"/>',
    "music": '<path d="M21 16V3a1 1 0 0 0-1.28-.96l-10 2.917a1 1 0 0 0-.72.96V19"/> <circle cx="18" cy="16" r="3"/> <circle cx="6" cy="19" r="3"/>',
    "save": '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/> <path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7"/> <path d="M7 3v4a1 1 0 0 0 1 1h7"/>',
    "menu": '<path d="M4 5h16"/> <path d="M4 12h16"/> <path d="M4 19h16"/>',
    "radar": '<path d="M19.07 4.93A10 10 0 0 0 6.99 3.34"/> <path d="M4 6h.01"/> <path d="M2.29 9.62a10 10 0 1 0 19.02-1.27"/> <path d="M16.24 7.76a6 6 0 1 0-8.01 8.91"/> <path d="M12 18h.01"/> <path d="M17.99 11.66a6 6 0 0 1-2.22 5.01"/> <circle cx="12" cy="12" r="2"/> <path d="m13.41 10.59 5.66-5.66"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "box": '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/> <path d="m3.3 7 8.7 5 8.7-5"/> <path d="M12 22V12"/>',
    "corner-down-left": '<path d="M20 4v7a4 4 0 0 1-4 4H4"/> <path d="m9 10-5 5 5 5"/>',
    "arrow-up": '<path d="m5 12 7-7 7 7"/> <path d="M12 19V5"/>',
    "arrow-down": '<path d="M12 5v14"/> <path d="m19 12-7 7-7-7"/>',
    "square": '<rect width="18" height="18" x="3" y="3" rx="2"/>',
    "utensils": '<path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"/> <path d="M7 2v20"/> <path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2zm0 0v7"/>',
    "shirt": '<path d="M20.38 3.46 16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23"/>',
    "gamepad-2": '<line x1="6" x2="10" y1="11" y2="11"/> <line x1="8" x2="8" y1="9" y2="13"/> <line x1="15" x2="15.01" y1="12" y2="12"/> <line x1="18" x2="18.01" y1="10" y2="10"/> <path d="M17.32 5H6.68a4 4 0 0 0-3.978 3.59l-.017.152C2.604 9.416 2 14.456 2 16a3 3 0 0 0 3 3c1 0 1.5-.5 2-1l1.414-1.414A2 2 0 0 1 9.828 16h4.344a2 2 0 0 1 1.414.586L17 18c.5.5 1 1 2 1a3 3 0 0 0 3-3c0-1.545-.604-6.584-.685-7.258q-.01-.075-.017-.151A4 4 0 0 0 17.32 5"/>',
    "sprout": '<path d="M14 9.536V7a4 4 0 0 1 4-4h1.5a.5.5 0 0 1 .5.5V5a4 4 0 0 1-4 4 4 4 0 0 0-4 4c0 2 1 3 1 5a5 5 0 0 1-1 3"/> <path d="M4 9a5 5 0 0 1 8 4 5 5 0 0 1-8-4"/> <path d="M5 21h14"/>',
    "package-plus": '<path d="M12 22V12"/> <path d="M16 17h6"/> <path d="M19 14v6"/> <path d="M21 10.535V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.729l7 4a2 2 0 0 0 2 .001l1.675-.955"/> <path d="M3.29 7 12 12l8.71-5"/> <path d="m7.5 4.27 8.997 5.148"/>',
    "scan-search": '<path d="M3 7V5a2 2 0 0 1 2-2h2"/> <path d="M17 3h2a2 2 0 0 1 2 2v2"/> <path d="M21 17v2a2 2 0 0 1-2 2h-2"/> <path d="M7 21H5a2 2 0 0 1-2-2v-2"/> <circle cx="12" cy="12" r="3"/> <path d="m16 16-1.9-1.9"/>',
    "rotate-ccw": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/> <path d="M3 3v5h5"/>',
    "lock-open": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/> <path d="M7 11V7a5 5 0 0 1 9.9-1"/>',
    "battery-low": '<path d="M22 14v-4"/> <path d="M6 14v-4"/> <rect x="2" y="6" width="16" height="12" rx="2"/>',
    "arrow-left": '<path d="m12 19-7-7 7-7"/> <path d="M19 12H5"/>'
  };


  /* ---------- texts ---------- */
  var T = {
    DE: {
      home: "Zuhause", devices: "Geräte", device: "Gerät", search: "Suchen, Befehl …", start: "Start", overview: "Übersicht",
      favorites: "Favoriten", rooms: "Räume", system: "System", allDevices: "Alle Geräte", automations: "Automationen",
      events: "Ereignisse & Log", charts: "Diagramme", settings: "Einstellungen", more: "Mehr", log: "Log",
      addDevice: "Gerät hinzufügen", save: "Änderungen speichern", copied: "Kopiert", copyFailed: "Kopieren nicht möglich, bitte markieren und Strg+C drücken", moreRooms: "Weitere",
      arrange: "Anordnen",
      open: "offen", closed: "zu", on: "Ein", off: "Aus", heating: "Heizt", target: "Soll",
      sections: { light: "Licht", "switch": "Schalter & Steckdosen", blind: "Beschattung", thermostat: "Klima",
        sensor: "Sensoren", contact: "Fenster & Türen", media: "Medien", automation: "Automationen",
        embed: "Diagramme & Ansichten", scene: "Szenen", generic: "Weitere Geräte", lock: "Schlösser",
        presence: "Anwesenheit", motion: "Bewegung", fan: "Lüfter" },
      openPct: "{n} % offen", playing: "Spielt", paused: "Pausiert", embedNote: "{t} aus FHEM, unverändert eingebettet",
      control: "Steuerung", refresh: "Neu laden", allCmds: "Alle Befehle", allCmdsHint: "Klick füllt die Befehlszeile", run: "Ausführen",
      today: "Heute", usedIn: "Verwendet in", values: "Werte", attributes: "Attribute", internals: "Internals",
      definition: "Definition", eventsTab: "Ereignisse", history: "Verlauf", filterValues: "Werte filtern …",
      helpFor: "Hilfe zu {t}", reading: "Reading", value: "Wert", changed: "Geändert", addAttr: "Attribut",
      attrHint: "mit Erklärung, Autovervollständigung beim Hinzufügen", rawDef: "Roh-Definition", likeCfg: "wie in fhem.cfg",
      copy: "Kopieren", edit: "Bearbeiten", rename: "Umbenennen", favorite: "Favorit", delete: "Löschen",
      classic: "Klassische Ansicht", eventMonitor: "Event-Monitor (gefiltert)", selectIcon: "Symbol wählen",
      noEvents: "Noch keine Ereignisse seit dem Öffnen der Seite.", noHistory: "Für dieses Gerät gibt es kein FileLog.",
      onFor: "{t} an", lastSwitched: "zuletzt geschaltet", startPage: "Startseite", none: "Nichts gefunden.",
      devicesGroup: "Geräte", actions: "Schnellaktionen", pagesHelp: "Seiten & Hilfe", roomsGroup: "Räume",
      readingsGroup: "Readings", commandGroup: "Befehl", suggestions: "Vorschläge", recent: "Zuletzt", tips: "Tipps",
      tipCmd: "Tipp: > für FHEM-Befehle", keySelect: "auswählen", keyOpen: "öffnen", keyTab: "Befehle zeigen",
      keyCmd: "FHEM-Befehl", keyClose: "schließen", done: "✓ ausgeführt · {ms} ms", liveEvents: "Live-Ereignisse",
      logfile: "Logdatei", warnings: "Warnungen", filterEvents: "Filter, z. B. WZ_.* oder power", all: "Alle",
      onlyChanges: "nur Änderungen", pause: "Pause", resume: "Weiter", commandLine: "Befehlszeile", tabCompletes: "Tab vervollständigt",
      enterCmd: "Befehl eingeben …", level: "Stufe", logSub: "Live-Ereignisse, Logdateien und Befehlszeile an einem Ort",
      didYouMean: "Meintest du {w}?", look: "Darstellung", lookDesc: "Gilt für diese FHEMWEB-Instanz. Andere Instanzen (z. B. für Tablets) können eigene Einstellungen haben.",
      light: "Hell", dark: "Dunkel", auto: "Auto", accent: "Akzentfarbe", density: "Dichte", densityHint: "Kompakt zeigt mehr Geräte pro Zeile",
      comfortable: "Bequem", compact: "Kompakt", navigation: "Navigation", navDesc: "Reihenfolge per Ziehen, Auge blendet einen Raum aus.",
      theme: "Theme", themeOn: "Fresh UI aktiv", themeOnHint: "Aus = klassisches FHEMWEB, nichts geht verloren",
      themeInfo: "Wird von fhempy (Gerät {d}) als FHEMWEB-Erweiterung geladen, an FHEMWEB selbst ändert sich nichts. Seiten anderer Module (Plots, readingsGroup, DOIF …) funktionieren weiter.",
      surface: "Oberfläche", access: "Zugriff & Passwort", notifications: "Benachrichtigungen", fhempyModules: "fhempy & Module",
      updates: "Updates", backup: "Sicherung", shortcuts: "Tastenkürzel", surfaceFor: "Oberfläche für Instanz {w}",
      devicesN: "{n} Geräte", devices1: "1 Gerät", found: "Gefunden", foundHint: "Von der Autodiscovery erkannte Geräte mit einem Klick anlegen",
      integration: "Integration hinzufügen", integrationHint: "fhempy-Module wie Tuya, Matter oder Wetter installieren",
      manual: "Manuell (define)", manualHint: "Ein FHEM-Gerät mit define anlegen", name: "Name", type: "Modul (TYPE)",
      def: "Parameter (DEF)", create: "Anlegen", cancel: "Abbrechen", ok: "OK", newName: "Neuer Name",
      aliasLbl: "Anzeigename (alias)", fhemName: "FHEM-Name", confirmDelete: "{d} wirklich löschen?",
      deleted: "{d} wurde gelöscht.", favHint: "Mit dem Stern auf einer Geräteseite kommen Geräte hierher.",
      allRoomsHint: "Kein Raum ist als echter Raum erkannt, darum stehen hier alle Räume. Das Modul home_organizer trennt echte Räume von technischen.",
      organizerHint: "Der home_organizer führt noch keinen echten Raum, darum stehen hier alle Räume. Dort kannst du Räume als echte Räume markieren.",
      installOrganizer: "home_organizer installieren", openOrganizer: "home_organizer öffnen", hideHint: "Hinweis ausblenden",
      room: "Raum", state: "Zustand", filterDevices: "Geräte filtern …", noAutodiscovery: "Die Autodiscovery ist nicht eingerichtet.",
      setUp: "Einrichten", active: "aktiv", openEditor: "Im Editor öffnen", noAutomations: "Keine Automationen gefunden.",
      allDetails: "Alle Details", closeIt: "Schließen", histNow: "Bis jetzt", last24: "Letzte 24 Stunden", oftenUsed: "Oft benutzt",
      plotDay: "Tag", plotWeek: "Woche", plotMonth: "Monat", plotYear: "Jahr", plotNow: "Jetzt", plotThisWeek: "Diese Woche", plotThisMonth: "Dieser Monat", plotThisYear: "Dieses Jahr", yesterday: "Gestern", plotLastWeek: "Letzte Woche", plotWeeks: "Wochen",
      plotPrev: "Früher", plotNext: "Später", plotNone: "Keine Daten in diesem Zeitraum", plotRange: "Kleinster und größter Wert", offlineShort: "FHEM antwortet nicht",
      noCharts: "Keine Diagramme (SVG) gefunden.", connectedPill: "verbunden", disconnectedPill: "getrennt",
      shortcutsList: [["Strg K", "Befehlsleiste öffnen"], ["/", "Befehlsleiste öffnen"], [">", "FHEM-Befehl in der Befehlsleiste"],
        ["Tab", "Befehl vervollständigen"], ["Esc", "schließen"], ["g dann r", "Räume"], ["g dann l", "Ereignisse & Log"]],
      classicBack: "Fresh UI", moreMenu: "Mehr", deviceCount: "{n} Geräte · {m} Räume",
      saveDone: "Gespeichert.",
      error: "Fehler", copyName: "Name der Kopie", hidden: "ausgeblendet",
      justNow: "gerade eben", agoS: "vor {n} s", agoM: "vor {n} Min.", agoH: "vor {n} Std.", agoD1: "vor 1 Tag", agoD: "vor {n} Tagen",
      arrangeHint: "Geräte und Bereiche mit der Maus oder dem Finger an ihren Platz ziehen. Ein Gerät in einen anderen Bereich ziehen setzt seine Gruppe.",
      arrangeDone: "Fertig", arrangeSaved: "Anordnung gespeichert.", arrangeNothing: "Nichts verändert.", newSection: "Neuer Bereich",
      newSectionName: "Name des Bereichs", dropHere: "Gerät hierher ziehen", moveUp: "Nach oben", moveDown: "Nach unten",
      quickCmds: "Schnellbefehle", stateIcons: "Status-Befehle", command: "Befehl", sortBy: "Sortieren nach {c}",
      saveTitle: "Änderungen speichern?", saveIntro: "Diese Änderungen sind noch nicht in {f} gespeichert:", saveNow: "Jetzt speichern",
      saveNoChanges: "Es gibt keine ungespeicherten Änderungen.", saveLast: "Letzte Befehle", saveDiff: "Unterschied zu {f}",
      saveDiffNone: "Die Datei {f} enthält schon alles, gespeichert wird nur der Zustand (Readings).", saveLoading: "Änderungen werden geladen …",
      saveDb: "Die Konfiguration liegt in configDB, ein Vergleich mit der Datei ist nicht möglich.", added: "neu", removed: "entfernt", moreLines: "… und {n} weitere Zeilen",
      live: "Live", liveMs: "Live · FHEM antwortet in {n} ms", netWait: "Verbinde …", netBack: "FHEM ist wieder da.", netStale: "Die Werte sind von {t} Uhr. Neue kommen, sobald FHEM antwortet.",
      netOffline: "Keine Verbindung zu FHEM.", netTimeout: "FHEM antwortet nicht.", netLogin: "Die Anmeldung ist abgelaufen.", netRefused: "FHEM hat den Befehl abgelehnt.", netReload: "Neu anmelden",
      actFailed: "Fehler", actLate: "wartet auf das Gerät", actNone: "nicht bestätigt", actNoneLong: "{d} hat den Befehl nicht bestätigt. Angezeigt wird der Zustand, den FHEM kennt.", actNotRun: "nicht ausgeführt", actNotSent: "Der Befehl wurde nicht ausgeführt.",
      allSent: "{t} ({n}) …", allDone: "{t} ({n}), bestätigt", allSome: "{t}: {n} von {m} bestätigt, offen: {d}", undo: "Rückgängig",
      day1: "1 Tag", days: "{n} Tage", troubleDead: "nicht erreichbar", troubleBattery: "Batterie schwach", isOn: "an", isOff: "aus", heats: "heizt", autoOff: "abgeschaltet",
      openSince: "seit {t} offen", blindIsUp: "oben", blindIsDown: "unten", blindUp: "Hoch", blindDown: "Runter", blindStop: "Stopp",
      rowSections: { light: "Licht", climate: "Klima", "switch": "Steckdosen", contact: "Fenster & Türen", blind: "Rollos", media: "Medien", safety: "Sicherheit", sensor: "Sensoren", more: "Weitere Geräte", auto: "Automatik", embed: "Diagramme & Ansichten" },
      nOfM: "{n} von {m} an", nOn: "{n} an", nOpen: "{n} offen", allClosed: "alle {n} zu", allShut: "alles zu", allUp: "alle {n} oben", allDown: "alle {n} unten", nUp: "{n} von {m} oben", nActive: "{n} aktiv",
      allOffBtn: "Alle aus", lightsOff: "Licht aus", showLess: "Weniger zeigen", restMore: "{n} weitere ohne Auffälligkeit", restAll: "{n} ohne Auffälligkeit", allTogether: "Alle zusammen", viewRows: "Kompakt", viewCards: "Karten",
      needsYou: "Braucht dich", nMore: "{n} weitere", allFine: "Alles in Ordnung: kein Fenster offen, keine Batterie schwach, alle Geräte erreichbar.", allUnknown: "Wird geprüft …",
      recentTitle: "Zuletzt passiert", recentNone: "Noch nichts, seit du hier bist.", byYou: "von dir", agoShort: "vor {t}", gone: "{d} gibt es nicht (mehr)."
    },
    EN: {
      home: "Home", devices: "devices", device: "Device", search: "Search, command …", start: "Start", overview: "Overview",
      favorites: "Favorites", rooms: "Rooms", system: "System", allDevices: "All devices", automations: "Automations",
      events: "Events & log", charts: "Charts", settings: "Settings", more: "More", log: "Log",
      addDevice: "Add device", save: "Save changes", copied: "Copied", copyFailed: "Copying is not possible, please select the text and press Ctrl+C", moreRooms: "More",
      arrange: "Arrange",
      open: "open", closed: "closed", on: "On", off: "Off", heating: "Heating", target: "Target",
      sections: { light: "Lights", "switch": "Switches & plugs", blind: "Blinds", thermostat: "Climate",
        sensor: "Sensors", contact: "Windows & doors", media: "Media", automation: "Automations",
        embed: "Charts & views", scene: "Scenes", generic: "More devices", lock: "Locks",
        presence: "Presence", motion: "Motion", fan: "Fans" },
      openPct: "{n} % open", playing: "Playing", paused: "Paused", embedNote: "{t} from FHEM, embedded as is",
      control: "Control", refresh: "Reload", allCmds: "All commands", allCmdsHint: "A click fills the command line", run: "Run",
      today: "Today", usedIn: "Used in", values: "Values", attributes: "Attributes", internals: "Internals",
      definition: "Definition", eventsTab: "Events", history: "History", filterValues: "Filter values …",
      helpFor: "Help for {t}", reading: "Reading", value: "Value", changed: "Changed", addAttr: "Attribute",
      attrHint: "with explanation, completion when adding", rawDef: "Raw definition", likeCfg: "as in fhem.cfg",
      copy: "Copy", edit: "Edit", rename: "Rename", favorite: "Favorite", delete: "Delete",
      classic: "Classic view", eventMonitor: "Event monitor (filtered)", selectIcon: "Select icon",
      noEvents: "No events since the page was opened.", noHistory: "There is no FileLog for this device.",
      onFor: "{t} on", lastSwitched: "last switched", startPage: "Start page", none: "Nothing found.",
      devicesGroup: "Devices", actions: "Quick actions", pagesHelp: "Pages & help", roomsGroup: "Rooms",
      readingsGroup: "Readings", commandGroup: "Command", suggestions: "Suggestions", recent: "Recent", tips: "Tips",
      tipCmd: "Tip: > for FHEM commands", keySelect: "select", keyOpen: "open", keyTab: "show commands",
      keyCmd: "FHEM command", keyClose: "close", done: "✓ done · {ms} ms", liveEvents: "Live events",
      logfile: "Log file", warnings: "Warnings", filterEvents: "Filter, e.g. LR_.* or power", all: "All",
      onlyChanges: "changes only", pause: "Pause", resume: "Resume", commandLine: "Command line", tabCompletes: "Tab completes",
      enterCmd: "Type a command …", level: "Level", logSub: "Live events, log files and the command line in one place",
      didYouMean: "Did you mean {w}?", look: "Appearance", lookDesc: "Applies to this FHEMWEB instance. Other instances (e.g. for tablets) can have their own settings.",
      light: "Light", dark: "Dark", auto: "Auto", accent: "Accent colour", density: "Density", densityHint: "Compact shows more devices per row",
      comfortable: "Comfortable", compact: "Compact", navigation: "Navigation", navDesc: "Drag to sort, the eye hides a room.",
      theme: "Theme", themeOn: "Fresh UI on", themeOnHint: "Off = classic FHEMWEB, nothing is lost",
      themeInfo: "Loaded by fhempy (device {d}) as FHEMWEB extension, FHEMWEB itself is not changed. Pages of other modules (plots, readingsGroup, DOIF …) keep working.",
      surface: "Interface", access: "Access & password", notifications: "Notifications", fhempyModules: "fhempy & modules",
      updates: "Updates", backup: "Backup", shortcuts: "Shortcuts", surfaceFor: "Interface of instance {w}",
      devicesN: "{n} devices", devices1: "1 device", found: "Found", foundHint: "Create devices found by autodiscovery with one click",
      integration: "Add integration", integrationHint: "Install fhempy modules like Tuya, Matter or weather",
      manual: "Manual (define)", manualHint: "Create a FHEM device with define", name: "Name", type: "Module (TYPE)",
      def: "Parameters (DEF)", create: "Create", cancel: "Cancel", ok: "OK", newName: "New name",
      aliasLbl: "Display name (alias)", fhemName: "FHEM name", confirmDelete: "Really delete {d}?",
      deleted: "{d} was deleted.", favHint: "The star on a device page brings devices here.",
      allRoomsHint: "No room is recognised as a real room, so all rooms are listed here. The home_organizer module separates real rooms from technical ones.",
      organizerHint: "The home_organizer lists no real room yet, so all rooms are listed here. Mark your real rooms there.",
      installOrganizer: "Install home_organizer", openOrganizer: "Open home_organizer", hideHint: "Hide hint",
      room: "Room", state: "State", filterDevices: "Filter devices …", noAutodiscovery: "Autodiscovery is not set up.",
      setUp: "Set up", active: "active", openEditor: "Open in editor", noAutomations: "No automations found.",
      allDetails: "All details", closeIt: "Close", histNow: "Until now", last24: "Last 24 hours", oftenUsed: "Used often",
      plotDay: "Day", plotWeek: "Week", plotMonth: "Month", plotYear: "Year", plotNow: "Now", plotThisWeek: "This week", plotThisMonth: "This month", plotThisYear: "This year", yesterday: "Yesterday", plotLastWeek: "Last week", plotWeeks: "weeks",
      plotPrev: "Earlier", plotNext: "Later", plotNone: "No data in this period", plotRange: "Lowest and highest value", offlineShort: "FHEM does not answer",
      noCharts: "No charts (SVG) found.", connectedPill: "connected", disconnectedPill: "disconnected",
      shortcutsList: [["Ctrl K", "Open the command bar"], ["/", "Open the command bar"], [">", "FHEM command in the command bar"],
        ["Tab", "Complete a command"], ["Esc", "Close"], ["g then r", "Rooms"], ["g then l", "Events & log"]],
      classicBack: "Fresh UI", moreMenu: "More", deviceCount: "{n} devices · {m} rooms",
      saveDone: "Saved.",
      error: "Error", copyName: "Name of the copy", hidden: "hidden",
      justNow: "just now", agoS: "{n} s ago", agoM: "{n} min ago", agoH: "{n} h ago", agoD1: "1 day ago", agoD: "{n} days ago",
      arrangeHint: "Drag devices and sections to their place with the mouse or your finger. Dragging a device into another section sets its group.",
      arrangeDone: "Done", arrangeSaved: "Arrangement saved.", arrangeNothing: "Nothing changed.", newSection: "New section",
      newSectionName: "Name of the section", dropHere: "Drag a device here", moveUp: "Move up", moveDown: "Move down",
      quickCmds: "Quick commands", stateIcons: "State commands", command: "Command", sortBy: "Sort by {c}",
      saveTitle: "Save changes?", saveIntro: "These changes are not saved in {f} yet:", saveNow: "Save now",
      saveNoChanges: "There are no unsaved changes.", saveLast: "Last commands", saveDiff: "Difference to {f}",
      saveDiffNone: "The file {f} already holds everything, only the state (readings) is saved.", saveLoading: "Loading changes …",
      saveDb: "The configuration is kept in configDB, it can't be compared with a file.", added: "new", removed: "removed", moreLines: "… and {n} more lines",
      live: "Live", liveMs: "Live · FHEM answers in {n} ms", netWait: "Connecting …", netBack: "FHEM is back.", netStale: "The values are from {t}. New ones come as soon as FHEM answers.",
      netOffline: "No connection to FHEM.", netTimeout: "FHEM does not answer.", netLogin: "The login has expired.", netRefused: "FHEM refused the command.", netReload: "Log in again",
      actFailed: "error", actLate: "waiting for the device", actNone: "not confirmed", actNoneLong: "{d} did not confirm the command. Shown is the state FHEM knows.", actNotRun: "not run", actNotSent: "The command was not run.",
      allSent: "{t} ({n}) …", allDone: "{t} ({n}), confirmed", allSome: "{t}: {n} of {m} confirmed, open: {d}", undo: "Undo",
      day1: "1 day", days: "{n} days", troubleDead: "not reachable", troubleBattery: "battery low", isOn: "on", isOff: "off", heats: "heating", autoOff: "disabled",
      openSince: "open for {t}", blindIsUp: "up", blindIsDown: "down", blindUp: "Up", blindDown: "Down", blindStop: "Stop",
      rowSections: { light: "Lights", climate: "Climate", "switch": "Plugs", contact: "Windows & doors", blind: "Blinds", media: "Media", safety: "Safety", sensor: "Sensors", more: "More devices", auto: "Automation", embed: "Charts & views" },
      nOfM: "{n} of {m} on", nOn: "{n} on", nOpen: "{n} open", allClosed: "all {n} closed", allShut: "all closed", allUp: "all {n} up", allDown: "all {n} down", nUp: "{n} of {m} up", nActive: "{n} active",
      allOffBtn: "All off", lightsOff: "lights off", showLess: "Show less", restMore: "{n} more, nothing unusual", restAll: "{n}, nothing unusual", allTogether: "All together", viewRows: "Compact", viewCards: "Cards",
      needsYou: "Needs you", nMore: "{n} more", allFine: "All fine: no window open, no battery low, all devices reachable.", allUnknown: "Checking …",
      recentTitle: "Last events", recentNone: "Nothing yet since you came here.", byYou: "by you", agoShort: "{t} ago", gone: "{d} does not exist (any more)."
    }
  };
  function byName(a, b) { return a.localeCompare(b, undefined, { sensitivity: "base" }); }
  function t(key, vars) {
    if (key === "devicesN" && vars && Number(vars.n) === 1) key = "devices1";
    var text = T[LANG][key] !== undefined ? T[LANG][key] : (T.EN[key] !== undefined ? T.EN[key] : key);
    if (typeof text !== "string") return text;
    return text.replace(/\{(\w+)\}/g, function (m, k) { return vars && vars[k] !== undefined ? vars[k] : m; });
  }
  var ATTR_HELP = {
    DE: { alias: "Anzeigename", room: "Raum (mehrere mit Komma)", group: "Gruppe im Raum", devStateIcon: "Symbol je Zustand",
      webCmd: "Schnellbefehle", "event-on-change-reading": "Nur Änderungen als Ereignis", "event-on-update-reading": "Ereignis bei jeder Aktualisierung",
      "event-min-interval": "Mindestabstand von Ereignissen", stateFormat: "Darstellung des Zustands", icon: "Symbol des Geräts",
      sortby: "Sortierung im Raum", verbose: "Log-Stufe (0-5)", disable: "Gerät abschalten", comment: "Kommentar",
      eventMap: "Befehle/Ereignisse umbenennen", userReadings: "Berechnete Readings", setList: "Befehle des Dummys",
      readingList: "Readings des Dummys", genericDeviceType: "Geräteart für Sprachassistenten", IODev: "Gateway",
      widgetOverride: "Andere Bedienelemente", webCmdLabel: "Beschriftung der Schnellbefehle", cmdIcon: "Symbole für Befehle",
      devStateStyle: "CSS des Zustands", userattr: "Eigene Attribute", suppressReading: "Readings unterdrücken",
      "timestamp-on-change-reading": "Zeitstempel nur bei Änderung", oldreadings: "Vorherige Werte merken",
      interval: "Abfrageintervall", useSetExtensions: "Zusatzbefehle wie on-for-timer", showtime: "Zeit statt Zustand zeigen" },
    EN: { alias: "Display name", room: "Room (several with comma)", group: "Group in the room", devStateIcon: "Icon per state",
      webCmd: "Quick commands", "event-on-change-reading": "Events only on change", "event-on-update-reading": "Event on every update",
      "event-min-interval": "Minimum event interval", stateFormat: "How the state is shown", icon: "Icon of the device",
      sortby: "Sort key in the room", verbose: "Log level (0-5)", disable: "Disable the device", comment: "Comment",
      eventMap: "Rename commands/events", userReadings: "Calculated readings", setList: "Commands of the dummy",
      readingList: "Readings of the dummy", genericDeviceType: "Device type for voice assistants", IODev: "Gateway",
      widgetOverride: "Other controls", webCmdLabel: "Labels of the quick commands", cmdIcon: "Icons for commands",
      devStateStyle: "CSS of the state", userattr: "Own attributes", suppressReading: "Suppress readings",
      "timestamp-on-change-reading": "Timestamp only on change", oldreadings: "Keep previous values",
      interval: "Poll interval", useSetExtensions: "Extra commands like on-for-timer", showtime: "Show time instead of state" }
  };

  /* ---------- helpers ---------- */
  function esc(v) {
    return String(v === undefined || v === null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function ic(name, cls) {
    return '<svg class="i ' + (cls || "") + '" viewBox="0 0 24 24" aria-hidden="true">' + (ICONS[name] || ICONS.box) + "</svg>";
  }
  function el(tag, attrs, inner) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (inner !== undefined) e.innerHTML = inner;
    return e;
  }
  function b64(obj) {
    var bytes = unescape(encodeURIComponent(JSON.stringify(obj)));
    return btoa(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function num(v) {
    var m = String(v === undefined || v === null ? "" : v).match(/-?\d+(?:[.,]\d+)?/);
    return m ? parseFloat(m[0].replace(",", ".")) : NaN;
  }
  function fmtNum(n, digits) {
    if (isNaN(n)) return "";
    return n.toLocaleString(LANG === "DE" ? "de-DE" : "en-US", { maximumFractionDigits: digits === undefined ? 1 : digits });
  }
  function q(sel, ctx) { return (ctx || document).querySelector(sel); }
  function qa(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }
  function debounce(fn, ms) {
    var timer;
    return function () { var a = arguments, me = this; clearTimeout(timer); timer = setTimeout(function () { fn.apply(me, a); }, ms); };
  }
  function regexEscape(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
  function ago(ts) {
    var d = Date.parse(String(ts).replace(" ", "T"));
    return isNaN(d) ? Infinity : (Date.now() - d) / 1000;
  }
  /* "updated 8442 s ago" nobody can read: seconds, then minutes, hours, days */
  function sinceText(sec) {
    sec = Math.max(0, Math.round(sec));
    if (sec < 10) return t("justNow");
    if (sec < 60) return t("agoS", { n: sec });
    if (sec < 3600) return t("agoM", { n: Math.floor(sec / 60) });
    if (sec < 86400) return t("agoH", { n: Math.floor(sec / 3600) });
    var d = Math.floor(sec / 86400);
    return d === 1 ? t("agoD1") : t("agoD", { n: d });
  }
  /* text of a FHEMWEB link without its icon: an svg icon brings its metadata
     (e.g. "Created by potrace 1.8 ...") into textContent */
  function linkText(node) {
    var c = node.cloneNode(true);
    qa("svg, img, script, style, title, metadata", c).forEach(function (n) { n.remove(); });
    return c.textContent.replace(/\s+/g, " ").trim();
  }
  function levenshtein(a, b) {
    var m = [], i, j;
    for (i = 0; i <= b.length; i++) m[i] = [i];
    for (j = 0; j <= a.length; j++) m[0][j] = j;
    for (i = 1; i <= b.length; i++) for (j = 1; j <= a.length; j++)
      m[i][j] = b.charAt(i - 1) === a.charAt(j - 1) ? m[i - 1][j - 1] : Math.min(m[i - 1][j - 1] + 1, m[i][j - 1] + 1, m[i - 1][j] + 1);
    return m[b.length][a.length];
  }
  function toast(text, isErr, undo) {
    var old = q(".fhth-toast");
    if (old) old.remove();
    var box = el("div", { "class": "fhth-toast" + (isErr ? " err" : ""), role: isErr ? "alert" : "status" }), label = el("span"), timer = 0;
    var say = function (msg, bad) {
      label.textContent = msg;
      box.classList.toggle("err", !!bad);
      clearTimeout(timer);
      timer = setTimeout(function () { box.remove(); }, bad ? 6000 : undo ? 8000 : 2600);
    };
    box.appendChild(label);
    if (undo) {
      var b = el("button", { type: "button" }, ic("rotate-ccw", "sm") + " " + esc(t("undo")));
      b.addEventListener("click", function () { box.remove(); undo(); });
      box.appendChild(b);
    }
    say(text, isErr);
    (q("#fhth") || document.body).appendChild(box);
    return { say: say };
  }

  /* ---------- FHEMWEB access ---------- */
  var S = {
    web: "", inst: Object.assign({}, DEFAULTS), csrf: "", rooms: [], technical: [], extraLinks: [],
    devices: {}, listeners: [], list: null, view: "", room: "", detail: "", favorites: CFG.favorites.slice(),
    events: [], eventListeners: [], lastValues: {}, started: Date.now(),
    byRoom: {}, flags: {}, mine: {}, dirty: {}, facts: {}, embeds: {}, unfold: {}, recent: [], timers: [], houseListeners: [], visit: 0, setsReady: false
  };
  function fhemUrl(query) { return root + (query || ""); }
  function noAnswer(kind) { var e = new Error(kind); e.fhth = kind; return e; }
  function post(command, timeout) {
    var url = root + "?XHR=1&cmd=" + encodeURIComponent(command) + (S.csrf ? "&fwcsrf=" + encodeURIComponent(S.csrf) : "");
    var ctl = window.AbortController ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { ctl.abort(); }, timeout || 60000) : 0;
    return fetch(url, { method: "POST", credentials: "same-origin", headers: { "cache-control": "no-cache" }, signal: ctl ? ctl.signal : undefined })
      .then(function (r) { return r.text().then(function (text) { clearTimeout(timer); return { status: r.status, text: text }; }); },
        function (e) { clearTimeout(timer); throw noAnswer(e && e.name === "AbortError" ? "timeout" : "offline"); });
  }
  /* FHEM makes a new csrf token when it starts: a page that stayed open gets
     the new one instead of failing with every command */
  function newToken() {
    return fetch(root + "?XHR=1", { credentials: "same-origin" }).then(function (r) {
      var token = r.headers.get("X-FHEM-csrfToken") || "";
      if (!token || token === S.csrf) return false;
      S.csrf = token;
      document.body.setAttribute("fwcsrf", token);
      if (window.FW_csrfToken !== undefined) window.FW_csrfToken = token;
      return true;
    });
  }
  function cmd(command, timeout) {
    return post(command, timeout).then(function (r) {
      if (r.status !== 400) return r;
      return newToken().then(function (fresh) { return fresh ? post(command, timeout) : r; });
    }).then(function (r) {
      if (r.status >= 400) throw noAnswer(r.status === 401 ? "login" : "refused");
      Net.heard();
      return r.text;
    }).catch(function (e) {
      if (e.fhth !== "refused") Net.failed(e.fhth || "offline");
      throw e;
    });
  }
  function whyText(e) {
    var k = e && e.fhth;
    return t(k === "timeout" ? "netTimeout" : k === "login" ? "netLogin" : k === "refused" ? "netRefused" : "netOffline");
  }
  function isError(text) {
    return /^(Unknown|Please define|Usage|.*not found|.*error|.*not a valid|.*Bad|.*no device|.*Undefined|.*choose one of|.*must)/i.test(String(text || "").trim());
  }
  function run(command, quiet) {
    return cmd(command).then(function (out) {
      out = String(out || "").trim();
      if (out && !quiet) toast(out.length > 400 ? out.slice(0, 400) + " …" : out, isError(out));
      return out;
    }, function (e) {
      toast(whyText(e), true);
      return "error: " + whyText(e);
    });
  }
  function jsonlist(spec) {
    return cmd("jsonlist2 " + spec).then(function (text) {
      try { return JSON.parse(text).Results || []; } catch (e) { return []; }
    });
  }
  function module(getName, data) {
    return cmd("get " + DEV + " " + getName + (data === undefined ? "" : " " + b64(data))).then(function (text) {
      try { return JSON.parse(text); } catch (e) { return null; }
    });
  }
  function setModule(setName, data) {
    return cmd("set " + DEV + " " + setName + " " + (typeof data === "string" ? data : b64(data)));
  }

  /* ---------- is FHEM there? ----------
     One truth for the whole page: FHEM answered lately (a command, a live
     value or a ping) or it did not. Shown in the header, never guessed. */
  var Net = (function () {
    var state = "wait", why = "", last = 0, since = 0, ms = null, timer = 0, probing = false;
    function show(next, reason) {
      why = reason || "";
      if (state !== next) {
        var was = state;
        state = next;
        if (next === "off") since = Date.now();
        html.classList.toggle("fhth-offline", next === "off");
        if (next === "ok" && was === "off") { toast(t("netBack")); House.load(); }
      }
      draw();
    }
    function text() {
      if (state === "ok") return ms === null ? t("live") : t("liveMs", { n: ms });
      if (state === "off") return t(why === "timeout" ? "netTimeout" : why === "login" ? "netLogin" : "netOffline");
      return t("netWait");
    }
    function tag() { return '<span class="fhth-live ' + state + '" title="' + esc(text()) + '"><i></i><span>' + esc(text()) + "</span></span>"; }
    function draw() {
      qa(".fhth-live", app || document).forEach(function (n) {
        n.className = "fhth-live " + state;
        n.innerHTML = "<i></i><span>" + esc(text()) + "</span>";
        n.title = text();
      });
      var bar = q("#fhth .fhth-netbar");
      if (state !== "off") { if (bar) bar.remove(); return; }
      if (!app) return;
      if (!bar) {
        bar = el("div", { "class": "fhth-netbar", role: "status" });
        app.insertBefore(bar, app.firstChild);
      }
      var d = new Date(since);
      bar.innerHTML = ic("wifi-off", "sm") + "<span><b>" + esc(text()) + "</b> " + esc(t("netStale", { t: String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0") })) +
        "</span>" + (why === "login" ? '<a class="fhth-btn sm" href="' + esc(location.href) + '">' + esc(t("netReload")) + "</a>" : "");
    }
    function probe() {
      if (probing) return;
      probing = true;
      var t0 = performance.now();
      cmd("jsonlist2 global NAME", 5000).then(function () { ms = Math.max(1, Math.round(performance.now() - t0)); draw(); }, function () { /* failed() was told */ })
        .then(function () { probing = false; plan(); });
    }
    function plan() {
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (document.hidden) { plan(); return; }
        if (state !== "off" && Date.now() - last < 25000) { plan(); return; }
        probe();
      }, state === "off" ? 3000 : 10000);
    }
    /* the live channel of FHEMWEB: when it closes, ask FHEM at once */
    function watch() {
      var c = window.FW_pollConn;
      if (!c || c.fhthWatched) return;
      c.fhthWatched = true;
      var gone = function () { if (!window.FW_pollConn || window.FW_pollConn === c) setTimeout(probe, 50); };
      if (window.WebSocket && c instanceof WebSocket) c.addEventListener("close", gone);
      else if (c.addEventListener) c.addEventListener("loadend", gone);
    }
    return {
      heard: function () { last = Date.now(); if (state !== "ok") show("ok"); },
      failed: function (reason) { show("off", reason); plan(); },
      draw: draw, html: tag,
      off: function () { return state === "off"; },
      ok: function () { return state === "ok"; },
      start: function () {
        var orig = window.FW_longpoll;
        if (typeof orig === "function") {
          window.FW_longpoll = function () { var r = orig.apply(this, arguments); watch(); return r; };
          watch();
        }
        var err = window.FW_errmsg;
        if (typeof err === "function") window.FW_errmsg = function (txt) { if (/^Connection lost/.test(String(txt))) return undefined; return err.apply(this, arguments); };
        document.addEventListener("visibilitychange", function () { if (!document.hidden && Date.now() - last > 5000) probe(); });
        window.addEventListener("online", probe);
        window.addEventListener("offline", function () { show("off", "offline"); plan(); });
        probe();
      }
    };
  })();

  /* ---------- the house in memory ----------
     All devices with the few values rooms and the start page need, in one
     request, kept up to date by the live channel. Pages are drawn from here
     at once. A copy in the browser draws the first page before FHEM answered. */
  var LEAN_A = "room alias group genericDeviceType devStateIcon webCmd webCmdLabel sortby disable column fixedrange fixedoffset SVGcache title".split(" ");
  var LEAN_R = ("state contact window temperature measured-temp actual-temp measuredTemperature current humidity co2 power luminance illuminance energy pressure " +
    "battery batteryState batteryPercent battery_level Activity availability reachable position pct level brightness dim bri desired-temp desiredTemperature desired " +
    "technical_rooms actuator ValvePosition valveposition valve volume Volume title currentTitle station presence motion").split(" ");
  var LEAN_I = ["TYPE", "STATE", "FHEMPYTYPE", "TEMPORARY", "LOGDEVICE", "GPLOTFILE", "LOGFILE"];
  var LEAN_SETS = /^(on|off|toggle|pct|brightness|dim|bri|level|position|desired-temp|desiredTemperature|desired|up|down|open|close|opens|closes|stop|play|pause|scene|ct|color_temp)$/;
  var House = (function () {
    var KEY = "fhthHouse:" + location.port + root, loading = null, saveTimer = 0, refreshTimer = 0, loadedAt = 0;
    function index() {
      S.byRoom = {};
      S.facts = {};
      S.list = Object.keys(S.devices).map(function (n) { return S.devices[n]; }).filter(function (d) { return !d.I.TEMPORARY; });
      var organizer = S.list.filter(function (d) { return d.I.FHEMPYTYPE === "home_organizer"; })[0];
      if (organizer && organizer.R.technical_rooms) S.technical = organizer.R.technical_rooms.v.toLowerCase().split(",").map(function (x) { return x.trim(); }).filter(Boolean);
      S.list.forEach(function (d) {
        d.room = d.A.room || ""; d.group = d.A.group || ""; d.gdt = d.A.genericDeviceType || ""; d.fhempy = d.I.FHEMPYTYPE || "";
        (d.room ? d.room.split(",") : ["Unsorted"]).forEach(function (r) { r = r.trim(); (S.byRoom[r] = S.byRoom[r] || []).push(d.name); });
      });
      // the order FHEMWEB shows them in
      var keyOf = function (n) { var a = S.devices[n].A; return String(a.sortby || a.alias || n).toLowerCase(); };
      Object.keys(S.byRoom).forEach(function (r) { S.byRoom[r].sort(function (a, b) { var x = keyOf(a), y = keyOf(b); return x < y ? -1 : x > y ? 1 : 0; }); });
    }
    function sameKeys(a, b) { return LEAN_A.every(function (k) { return a[k] === b[k]; }); }
    /* one FHEM device (few values) into the memory; true when attributes changed */
    function merge(r) {
      var a = r.Attributes || {}, i = r.Internals || {}, rd = r.Readings || {}, d = S.devices[r.Name], changed = !d;
      if (!d) d = S.devices[r.Name] = { name: r.Name, sets: {}, attrsList: "", I: {}, R: {}, A: {} };
      else changed = !sameKeys(d.A, a);
      LEAN_A.forEach(function (k) { if (a[k] === undefined) delete d.A[k]; else d.A[k] = a[k]; });
      LEAN_I.forEach(function (k) { if (i[k] === undefined) delete d.I[k]; else d.I[k] = i[k]; });
      LEAN_R.forEach(function (k) { if (rd[k] === undefined) delete d.R[k]; else d.R[k] = { v: String(rd[k].Value), t: rd[k].Time }; });
      finish(d);
      return changed;
    }
    function finish(d) {
      d.type = d.I.TYPE || "";
      d.alias = d.A.alias || d.name;
      d.kind = kindOf(d);
    }
    /* set commands decide what a device is; they hardly ever change */
    function loadSets(names, ready) {
      if (!names.length) return Promise.resolve();
      var part = names.slice(0, 60), rest = names.slice(60);
      return cmd('{ join("\\n", map { $defs{$_} ? "$_\\t".getAllSets($_) : () } split(",", "' + part.join(",") + '")) }').then(function (text) {
        var got = 0;
        String(text || "").split("\n").forEach(function (l) {
          var i = l.indexOf("\t"), d = i > 0 && S.devices[l.slice(0, i)];
          if (!d) return;
          d.sets = parseSets(l.slice(i + 1)); d.hasSets = true; got++;
          finish(d);
        });
        // Perl may be forbidden for this FHEMWEB (allowed): the long way
        return got ? null : loadDevices(part.join(","));
      }).then(function () {
        part.forEach(function (n) { if (S.devices[n]) { S.devices[n].hasSets = true; touch(n); } });
        S.facts = {};
        // the open room came first: it can be drawn
        if (ready) ready();
        return loadSets(rest);
      });
    }
    function load(ready) {
      if (loading) return loading;
      var first = !loadedAt;
      loading = jsonlist([".*"].concat(LEAN_A, LEAN_R, LEAN_I).join(" ")).then(function (res) {
        var seen = {}, changed = false;
        res.forEach(function (r) { seen[r.Name] = 1; if (merge(r)) changed = true; });
        if (!res.length) return changed;
        Object.keys(S.devices).forEach(function (n) { if (!seen[n]) { delete S.devices[n]; changed = true; } });
        loadedAt = Date.now();
        index();
        var missing = S.list.filter(function (d) { return !d.hasSets; }).map(function (d) { return d.name; });
        // the open room first
        var here = {};
        (S.byRoom[S.room] || []).forEach(function (n) { here[n] = 1; });
        missing.sort(function (a, b) { return (here[b] || 0) - (here[a] || 0); });
        return loadSets(missing, ready).then(function () { S.setsReady = true; return changed || missing.length > 0; });
      }).then(function (changed) {
        loading = null;
        save();
        S.houseListeners.forEach(function (fn) { fn(changed || first); });
        S.list.forEach(function (d) { touch(d.name); });
        return S.list;
      }, function (e) { loading = null; throw e; });
      return loading;
    }
    function save() {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(store, 1500);
    }
    function store() {
      if (!S.list) return;
      var devs = S.list.map(function (d) {
        var A = {}, R = {}, sets = {};
        LEAN_A.forEach(function (k) { if (d.A[k] !== undefined) A[k] = d.A[k]; });
        LEAN_R.forEach(function (k) { if (d.R[k]) R[k] = d.R[k]; });
        var web = String(d.A.webCmd || "").split(":");
        Object.keys(d.sets).forEach(function (k) { if (LEAN_SETS.test(k) || web.indexOf(k) >= 0) sets[k] = d.sets[k]; });
        return [d.name, { TYPE: d.I.TYPE, STATE: String(d.I.STATE || "").slice(0, 400), FHEMPYTYPE: d.I.FHEMPYTYPE }, A, R, d.hasSets ? sets : 0, d.sig];
      });
      try { localStorage.setItem(KEY, JSON.stringify({ v: VERSION, time: Date.now(), devs: devs, flags: S.flags, technical: S.technical, recent: S.recent })); } catch (e) { try { localStorage.removeItem(KEY); } catch (e2) { /* none */ } }
    }
    /* the copy of the last visit; false without one */
    function restore() {
      var c = null;
      try { c = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { c = null; }
      if (!c || c.v !== VERSION || !Array.isArray(c.devs)) return false;
      var fresh = Date.now() - c.time < 86400000;
      c.devs.forEach(function (x) {
        var d = S.devices[x[0]] = { name: x[0], I: x[1], A: x[2], R: x[3], sets: x[4] || {}, hasSets: !!x[4] && fresh, attrsList: "", sig: x[5] || undefined };
        finish(d);
      });
      S.recent = c.recent || [];
      S.flags = c.flags || {};
      S.technical = c.technical || [];
      S.setsReady = true;
      index();
      return true;
    }
    return {
      load: load, restore: restore, store: store, save: save, index: index, finish: finish, merge: merge,
      /* FHEM changed its configuration: read again, but not for every line of a long import */
      changed: function () { clearTimeout(refreshTimer); refreshTimer = setTimeout(function () { load().catch(function () { return null; }); }, Date.now() - loadedAt < 5000 ? 4000 : 1200); }
    };
  })();
  function deviceList(force) {
    if (S.list && !force) return Promise.resolve(S.list);
    return House.load();
  }
  function findType(type, fhempyType) {
    return (S.list || []).filter(function (d) { return d.type === type && (!fhempyType || d.fhempy === fhempyType); })[0];
  }
  /* draw a changed device once per frame, however many values arrived */
  function touch(name) {
    S.dirty[name] = 1;
    if (S.frame) return;
    S.frame = requestAnimationFrame(function () {
      S.frame = 0;
      var names = S.dirty;
      S.dirty = {};
      Rooms.live(names);
      S.listeners.slice().forEach(function (fn) { fn(names); });
    });
  }

  /* ---------- actions ----------
     The new value is shown at once, but it counts only when FHEM reports it.
     No answer, an error or a device that does not follow: the row says so and
     shows the value FHEM knows. */
  var actionSeq = 0;
  function unaimed(dev, fn) { var p = dev.P; dev.P = null; try { return fn(dev); } finally { dev.P = p; } }
  /* what a set command is meant to change */
  function aimOf(dev, args) {
    var w = String(args).trim().split(/\s+/), c = w[0], v = num(w[1]);
    var says = function (d) { return stateOf(d) === args; };
    if (w.length === 1 && (c === "on" || c === "off")) return { on: c === "on", ok: function (d) { return !/^set[_ -]/i.test(stateOf(d)) && isOn(d) === (c === "on"); } };
    if (w.length === 2 && !isNaN(v) && dev.kind !== "blind") {
      var show = {};
      show[c] = String(v);
      var a = { r: show, ok: function (d) { var is = num(rv(d, [c])); return says(d) || !isNaN(is) && Math.abs(is - v) <= Math.max(0.01, Math.min(1, (range(dev.sets[c]).step || 1) / 2)); } };
      if (dimSet(dev) === c && (dev.kind === "light" || dev.kind === "switch")) a.on = v > 0;
      return a;
    }
    return { any: true };
  }
  function settle(dev, p, phase, text) {
    if (dev.P !== p) return;
    clearTimeout(p.timer);
    if (phase === "ok") {
      dev.P = null;
      dev.okAt = Date.now();
      S.mine[dev.name] = Date.now();
      setTimeout(function () { touch(dev.name); }, 1300);
    } else {
      p.phase = phase;
      p.text = text;
      p.timer = setTimeout(function () { if (dev.P === p) { dev.P = null; touch(dev.name); } }, phase === "late" ? 60000 : 12000);
    }
    touch(dev.name);
    if (phase !== "late" && p.done) { p.done(phase === "ok"); p.done = null; }
  }
  function check(dev, event) {
    var p = dev.P;
    if (!p || p.soon || p.phase === "err") return false;
    if (event) p.seen = true;
    if (p.aim.any ? p.seen && p.phase !== "send" : unaimed(dev, p.aim.ok)) { settle(dev, p, "ok"); return true; }
    return false;
  }
  /* send: a promise with FHEM's answer, shared when one command is for several devices */
  function doSet(dev, args, send) {
    if (dev.P) clearTimeout(dev.P.timer);
    if (!send) Used.count(dev.name);
    var p = dev.P = { id: ++actionSeq, aim: aimOf(dev, args), phase: "send", args: args };
    touch(dev.name);
    var result = new Promise(function (resolve) { p.done = resolve; });
    (send || cmd("set " + dev.name + " " + args, 10000)).then(function (out) {
      if (dev.P !== p) return;
      out = String(out || "").trim();
      if (out && isError(out)) { settle(dev, p, "err", t("actFailed")); toast(dev.alias + ": " + out.slice(0, 300), true); return; }
      if (out) toast(out.slice(0, 400));
      p.phase = "wait";
      if (check(dev, false)) return;
      // no value came: ask FHEM itself before saying anything
      var ask = function (last) {
        return function () {
          if (dev.P !== p) return;
          jsonlist(dev.name + " " + LEAN_A.concat(LEAN_R, LEAN_I).join(" ")).then(function (res) {
            if (dev.P !== p) return;
            if (res[0]) unaimed(dev, function () { House.merge(res[0]); });
            if (p.aim.any || unaimed(dev, p.aim.ok)) settle(dev, p, "ok");
            else if (!last) { p.phase = "late"; p.text = t("actLate"); touch(dev.name); p.timer = setTimeout(ask(true), 9000); }
            // radio devices with batteries report "set_..." until they wake up
            else if (/^set[_ -]/i.test(stateOf(dev))) settle(dev, p, "late", t("actLate"));
            else { settle(dev, p, "err", t("actNone")); toast(t("actNoneLong", { d: dev.alias }), true); }
          }, function (e) { settle(dev, p, "err", whyText(e)); });
        };
      };
      p.timer = setTimeout(ask(false), 2500);
    }, function (e) {
      if (dev.P !== p) return;
      settle(dev, p, "err", t("actNotRun"));
      toast(dev.alias + ": " + whyText(e) + " " + t("actNotSent"), true);
    });
    return result;
  }
  /* + + + on a thermostat is one command, not three */
  function doSetSoon(dev, args) {
    if (dev.P) clearTimeout(dev.P.timer);
    var p = dev.P = { id: ++actionSeq, aim: aimOf(dev, args), phase: "send", args: args, soon: true };
    p.timer = setTimeout(function () { if (dev.P === p) doSet(dev, args); }, 700);
    touch(dev.name);
  }
  /* the command that brings back what is there now */
  function backCommand(dev) {
    return unaimed(dev, function () {
      var d = dimSet(dev), v = d ? num(rv(dev, [d])) : NaN;
      if (dev.kind === "blind") {
        var s = ["position", "pct", "level"].filter(function (n) { return dev.sets[n] !== undefined; })[0];
        var pos = num(rv(dev, ["position", "pct", "level"]));
        return s && !isNaN(pos) ? s + " " + pos : null;
      }
      if (dev.sets.on === undefined) return null;
      if (!isOn(dev)) return "off";
      return d && v > 0 ? d + " " + v : "on";
    });
  }
  /* one command for several devices, with the way back */
  function doSetAll(devs, args, text) {
    if (!devs.length) return;
    var back = devs.map(function (d) { return [d, backCommand(d)]; }).filter(function (x) { return x[1] !== null; });
    var send = cmd("set " + devs.map(function (d) { return d.name; }).join(",") + " " + args, 10000);
    var undo = back.length ? function () { back.forEach(function (x) { doSet(x[0], x[1]); }); } : null;
    var note = toast(t("allSent", { t: text, n: devs.length }), false, undo);
    Promise.all(devs.map(function (d) { return doSet(d, args, send).then(function (ok) { return ok ? null : d.alias; }); })).then(function (res) {
      var bad = res.filter(Boolean);
      note.say(bad.length ? t("allSome", { t: text, n: devs.length - bad.length, m: devs.length, d: bad.slice(0, 3).join(", ") }) : t("allDone", { t: text, n: devs.length }), bad.length > 0);
    });
  }

  /* ---------- device model ---------- */
  function parseSets(text) {
    var result = {};
    String(text || "").split(" ").forEach(function (word) {
      if (!word) return;
      var i = word.indexOf(":");
      var name = i < 0 ? word : word.slice(0, i);
      if (name && name !== "?") result[name] = i < 0 ? "" : word.slice(i + 1);
    });
    return result;
  }
  function makeDevice(r) {
    var dev = { name: r.Name, sets: parseSets(r.PossibleSets), attrsList: r.PossibleAttrs || "", I: r.Internals || {},
      R: {}, A: r.Attributes || {} };
    Object.keys(r.Readings || {}).forEach(function (k) { dev.R[k] = { v: String(r.Readings[k].Value), t: r.Readings[k].Time }; });
    House.finish(dev);
    return dev;
  }
  /* while a command runs the page shows the value it is meant to bring */
  function aimed(dev) { return dev.P && (dev.P.phase === "send" || dev.P.phase === "wait") ? dev.P.aim : null; }
  function rv(dev, names) {
    var aim = aimed(dev), i;
    if (aim && aim.r) for (i = 0; i < names.length; i++) if (aim.r[names[i]] !== undefined) return aim.r[names[i]];
    // "pct 44" or "dim 44" as state is newer than a reading of that name
    var m = String(stateOf(dev)).match(/^(pct|dim|bri|brightness|level|position|desired-temp) (\d+(?:\.\d+)?)$/);
    if (m && names.indexOf(m[1]) >= 0) return m[2];
    for (i = 0; i < names.length; i++) if (dev.R[names[i]] && dev.R[names[i]].v !== "") return dev.R[names[i]].v;
    return undefined;
  }
  function stateOf(dev) {
    var s = dev.R.state ? dev.R.state.v : dev.I.STATE;
    return s === undefined ? "" : String(s);
  }
  var STATE_DE = { on: "Ein", off: "Aus", open: "offen", opened: "offen", closed: "geschlossen", close: "geschlossen", tilted: "gekippt",
    present: "anwesend", absent: "abwesend", motion: "Bewegung", nomotion: "keine Bewegung", initialized: "bereit", disabled: "deaktiviert",
    defined: "angelegt", active: "aktiv", inactive: "inaktiv", playing: "Spielt", play: "Spielt", paused: "Pausiert", pause: "Pausiert",
    stopped: "Gestoppt", stop: "Gestoppt", connected: "verbunden", disconnected: "getrennt", online: "online", offline: "offline",
    alive: "erreichbar", dead: "nicht erreichbar", unreachable: "nicht erreichbar", locked: "verriegelt", unlocked: "entriegelt",
    home: "zuhause", away: "abwesend", up: "oben", down: "unten", ok: "OK", unknown: "unbekannt" };
  function trState(v) {
    var s = String(v), k = s.trim().toLowerCase().replace(/[\s_-]/g, "");
    return LANG === "DE" && STATE_DE[k] ? STATE_DE[k] : s;
  }
  function stateText(dev) { return trState(String(dev.I.STATE !== undefined ? dev.I.STATE : stateOf(dev)).replace(/<[^>]*>/g, "")); }
  var EMBED_TYPES = { SVG: 1, weblink: 1, readingsGroup: 1, readingsHistory: 1, FLOORPLAN: 1, InfoPanel: 1, Spotify: 0 };
  var AUTO_TYPES = { DOIF: 1, notify: 1, at: 1, watchdog: 1, sequence: 1, WeekdayTimer: 1, DOIFtools: 1, Heating_Control: 1, MSwitch: 1 };
  var LIGHT_TYPES = { HUEDevice: 1, LIGHTIFY: 1, WifiLight: 1, Shelly: 0, milight: 1, tradfri: 1 };
  var SENSOR_READINGS = [["temperature", "thermometer", "°C"], ["measured-temp", "thermometer", "°C"], ["humidity", "droplets", "%"],
    ["co2", "wind", "ppm"], ["power", "zap", "W"], ["luminance", "sun", "lx"], ["illuminance", "sun", "lx"], ["energy", "zap", "kWh"],
    ["pressure", "gauge", "hPa"], ["battery", "battery-low", "%"]];
  function kindOf(dev) {
    var t = dev.type, s = dev.sets, g = String(dev.A.genericDeviceType || "").toLowerCase();
    if (EMBED_TYPES[t]) return "embed";
    if (AUTO_TYPES[t]) return "automation";
    if (t === "LightScene") return "scene";
    var gmap = { light: "light", blind: "blind", blinds: "blind", shutter: "blind", thermostat: "thermostat", "switch": "switch",
      outlet: "switch", socket: "switch", contact: "contact", window: "contact", door: "contact", speaker: "media", media: "media",
      lock: "lock", fan: "fan", motion: "motion", sensor: "sensor", presence: "presence", temperature: "sensor", humidity: "sensor" };
    if (gmap[g]) return gmap[g];
    var has = function (n) { return s[n] !== undefined; };
    if (has("desired-temp") || has("desiredTemperature") || has("desired")) return "thermostat";
    if ((has("position") || has("pct")) && (has("up") || has("down") || has("open") || has("close") || has("stop"))) return "blind";
    if (has("on") && has("off")) {
      if (has("pct") || has("dim") || has("brightness") || has("bri") || LIGHT_TYPES[t] || has("ct") || has("color_temp")) return "light";
      return "switch";
    }
    if (has("play") && (has("pause") || has("stop"))) return "media";
    if (dev.R.contact || dev.R.window || /^(open|closed|tilted|offen|geschlossen)$/i.test(stateOf(dev))) return "contact";
    if (dev.R.presence && !Object.keys(s).length) return "presence";
    if (dev.R.motion && !Object.keys(s).length) return "motion";
    for (var i = 0; i < SENSOR_READINGS.length; i++) if (dev.R[SENSOR_READINGS[i][0]]) return "sensor";
    return "generic";
  }
  function sensorReading(dev) {
    for (var i = 0; i < SENSOR_READINGS.length; i++) if (dev.R[SENSOR_READINGS[i][0]]) return SENSOR_READINGS[i];
    return null;
  }
  function dimSet(dev) {
    var names = ["pct", "brightness", "dim", "bri", "level"];
    for (var i = 0; i < names.length; i++) if (dev.sets[names[i]] !== undefined) return names[i];
    return null;
  }
  function range(options, fallback) {
    var m = String(options || "").match(/slider,(-?[\d.]+),([\d.]+),(-?[\d.]+)/);
    if (m) return { min: parseFloat(m[1]), step: parseFloat(m[2]), max: parseFloat(m[3]) };
    m = String(options || "").match(/knob,.*min:(-?[\d.]+).*max:(-?[\d.]+)/);
    if (m) return { min: parseFloat(m[1]), step: 1, max: parseFloat(m[2]) };
    return fallback || { min: 0, step: 1, max: 100 };
  }
  function isOn(dev) {
    var aim = aimed(dev);
    if (aim && aim.on !== undefined) return aim.on;
    var s = stateOf(dev).toLowerCase();
    if (/^dim\d+/.test(s)) return parseFloat(s.slice(3)) > 0;
    if (/^(on|an|ein|true|yes|play|playing|dim|open|opened|home|present|active|1)\b/.test(s)) return true;
    if (/^(off|aus|false|no|stop|stopped|pause|paused|closed|absent|0)\b/.test(s)) return false;
    var d = dimSet(dev);
    if (d && !isNaN(num(rv(dev, [d])))) return num(rv(dev, [d])) > 0;
    if (d && /^\d+(\.\d+)?\s*%?$/.test(s)) return parseFloat(s) > 0;
    return false;
  }
  function iconOf(dev) {
    var k = dev.kind;
    if (k === "light") return /steh|floor/i.test(dev.alias) ? "lamp-floor" : "lightbulb";
    if (k === "switch") return "plug";
    if (k === "blind") return "blinds";
    if (k === "thermostat") return "thermometer";
    if (k === "contact") return isOpen(dev) ? "door-open" : "door-closed";
    if (k === "media") return /tv|fernseh/i.test(dev.alias) ? "tv" : "speaker";
    if (k === "sensor") { var r = sensorReading(dev); return r ? r[1] : "gauge"; }
    if (k === "automation") return "workflow";
    if (k === "embed") return "chart-line";
    if (k === "scene") return "sparkles";
    if (k === "lock") return isOn(dev) ? "lock-open" : "lock";
    if (k === "fan") return "fan";
    if (k === "presence") return "user";
    if (k === "motion") return "radar";
    return "box";
  }
  function isOpen(dev) { return /^(open|opened|tilted|offen|gekippt|on|true|1)/i.test(rv(dev, ["contact", "window"]) || stateOf(dev)); }
  function roomIcon(name) {
    var n = String(name).toLowerCase();
    var map = [[/wohn|living|lounge/, "sofa"], [/küche|kueche|kitchen/, "cooking-pot"], [/schlaf|bed/, "bed-double"],
      [/bad|wc|bath|toilet/, "bath"], [/büro|buero|office|arbeit/, "briefcase"], [/garten|garden|terrass|balkon|außen|aussen|outdoor/, "trees"],
      [/kind|baby|nursery/, "baby"], [/keller|cellar|basement|lager|technik/, "warehouse"], [/garage|auto|car/, "car"],
      [/ess|dining/, "utensils"], [/wasch|laundry/, "shirt"], [/spiel|game/, "gamepad-2"], [/flur|diele|gang|hall|eingang/, "door-open"]];
    for (var i = 0; i < map.length; i++) if (map[i][0].test(n)) return map[i][1];
    return "house";
  }

  /* live values: FHEMWEB longpoll lines [informId, value, html] */
  function onLine(d) {
    if (!d || typeof d[0] !== "string") return;
    Net.heard();
    // attributes or devices changed (FHEMWEB shows its "save" button)
    if (d[0].indexOf("#FHEMWEB") === 0) { if (/saveCheck/.test(d[0]) || /saveCheck/.test(String(d[1]))) House.changed(); return; }
    if (d.length < 3) return;
    var id = d[0];
    if (/-ts$/.test(id) || id.indexOf("sel_") === 0) return;
    var i = id.indexOf("-");
    var name = i < 0 ? id : id.slice(0, i);
    var reading = i < 0 ? null : id.slice(i + 1);
    if (reading && reading.indexOf("a-") === 0) return;
    var dev = S.devices[name];
    var now = new Date();
    var ts = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0") + " " + now.toTimeString().slice(0, 8);
    if (dev) {
      if (reading) {
        if (/^[A-Z]+$/.test(reading)) dev.I[reading] = d[1];
        else dev.R[reading] = { v: String(d[1]), t: ts };
      } else {
        dev.I.STATE = d[1];
        // FHEMWEB only looks for its icons on the page, not in what is kept for later
        var cell = DSI[name] && DSI[name].firstChild;
        if (cell && d[2] && !document.contains(cell)) cell.innerHTML = d[2];
      }
      check(dev, true);
      touch(name);
    }
    if (reading && !/^[A-Z]+$/.test(reading)) {
      var key = name + "-" + reading;
      var changed = S.lastValues[key] !== String(d[1]);
      S.lastValues[key] = String(d[1]);
      var ev = { time: ts.slice(11), name: name, reading: reading, value: String(d[1]), changed: changed };
      S.events.unshift(ev);
      if (S.events.length > 500) S.events.length = 500;
      S.eventListeners.forEach(function (fn) { fn(ev); });
    }
  }
  /* live values for all rooms of the home, so every page is up to date when it opens */
  function homeFilter() {
    var safe = function (r) { return r.replace(/[^A-Za-z0-9_]+/g, ".+"); };
    var rooms = homeRooms();
    if (!rooms.length) rooms = S.rooms;
    if (S.room && S.room !== "all" && !rooms.some(function (r) { return r.name === S.room; })) rooms = rooms.concat([{ name: S.room }]);
    var parts = rooms.length ? ["room=(" + rooms.map(function (r) { return safe(r.name); }).join("|") + ")"] : [];
    var covered = {};
    rooms.forEach(function (r) { (S.byRoom[r.name] || []).forEach(function (n) { covered[n] = 1; }); });
    S.favorites.concat(S.detail ? [S.detail] : []).forEach(function (n) { if (S.devices[n] && !covered[n]) parts.push(n); });
    return parts.join(",") || ".*";
  }
  function listen(filter) {
    if (S.filter === filter) return;
    S.filter = filter;
    setLongpollFilter(filter);
  }
  function setLongpollFilter(filter) {
    document.body.setAttribute("longpollfilter", encodeURIComponent(filter));
    if (typeof FW_longpoll === "function") {
      try {
        // the old websocket would report its close as "Connection lost"
        // before FHEMWEB opened its channel the attribute is enough (it reads it on start)
        var old = window.FW_pollConn;
        if (old && window.WebSocket && old instanceof WebSocket && old.readyState === 0) {
          // still connecting: change the filter when it is through
          old.addEventListener("open", function () { if (window.FW_pollConn === old) setLongpollFilter(S.filter || filter); });
        } else if (old) {
          if ("onclose" in old) { old.onclose = null; old.onerror = null; old.onmessage = null; }
          FW_longpoll();
        }
      } catch (e) { /* none */ }
    }
  }
  /* everything about some devices; the objects stay the same for all pages */
  function loadDevices(spec) {
    return jsonlist(spec).then(function (res) {
      return res.map(function (r) {
        var fresh = makeDevice(r), d = S.devices[fresh.name];
        if (!d) { d = S.devices[fresh.name] = fresh; d.room = d.A.room || ""; d.fhempy = d.I.FHEMPYTYPE || ""; }
        else ["sets", "attrsList", "I", "R", "A", "type", "alias", "kind"].forEach(function (k) { d[k] = fresh[k]; });
        d.full = true;
        d.hasSets = true;
        return d;
      });
    });
  }
  function setCommand(dev, args) { return doSet(dev, args); }

  /* ---------- the shell ---------- */
  function classicData() {
    // FHEMWEB numbers its menu blocks by position: "Save config" (unless hidden) and
    // extension links (if any) come before the rooms, so the rooms are not always roomBlock2.
    // Rooms are the links with a room parameter (except "Everything"), wherever they are;
    // with a smallscreen style the menu is a <select>.
    var menu = q("#menu");
    S.rooms = [];
    S.extraLinks = [];
    var roomOf = function (href) {
      var m = String(href || "").match(/[?&]room=([^&]*)/);
      return m ? decodeURIComponent(m[1].replace(/\+/g, " ")) : null;
    };
    var seen = {};
    var addRoom = function (room, label, href) {
      if (room === null || room === "all" || seen[room]) return;
      seen[room] = true;
      S.rooms.push({ name: room, label: label || room, href: href });
    };
    // touchpad/smallscreen styles write the menu links as <a onClick="location.href='...'"> without href
    var linkHref = function (a) {
      var href = a.getAttribute("href");
      if (href) return href;
      var m = String(a.getAttribute("onclick") || "").match(/location\.href\s*=\s*(['"])(.*?)\1/);
      return m ? m[2] : "";
    };
    var roomsBlock = -1;
    qa("table.room", menu).forEach(function (tbl, i) {
      qa("a", tbl).forEach(function (a) {
        var href = linkHref(a);
        var room = roomOf(href);
        if (room !== null && room !== "all") {
          if (roomsBlock < 0) roomsBlock = i;
          addRoom(room, linkText(a), href);
        } else if (roomsBlock >= 0 && i > roomsBlock) {
          S.extraLinks.push({ label: linkText(a), href: href, target: a.getAttribute("target") || "" });
        }
      });
    });
    qa("select option", menu).forEach(function (o) {
      var href = o.getAttribute("value") || "";
      addRoom(roomOf(href), o.textContent.trim(), href);
    });
  }
  var TECHNICAL = /^(system|logs?|unsorted|everything|hidden|plots|mqtt2?_device|mqtt2?|zigbee2mqtt|fhempy|dashboard|notify|doif|at|filelog|svg|cul|interfaces?|config|server|technik)$/i;
  function isTechnical(room) {
    if (S.technical.indexOf(String(room).toLowerCase()) >= 0) return true;
    return TECHNICAL.test(room);
  }
  function roomCount(room) { return (S.byRoom[room] || []).length || ""; }

  function navLink(href, icon, label, active, count, extra, alert) {
    return '<a class="fhth-nav' + (active ? " active" : "") + (alert ? " alert" : "") + '" href="' + esc(href) + '"' + (extra || "") + ">" + ic(icon) +
      ' <span class="t">' + esc(label) + "</span>" + (count !== undefined && (count !== "" || extra) ? '<span class="cnt">' + esc(count) + "</span>" : "") + "</a>";
  }
  function sidebar() {
    var home = S.rooms.filter(function (r) { return !isTechnical(r.name); });
    var tech = S.rooms.filter(function (r) { return isTechnical(r.name); });
    var total = S.list ? S.list.length : "";
    // the temperature says more about a room than the number of its devices
    var roomLink = function (r, icon) {
      var f = roomFacts(r.name);
      return navLink(roomUrl(r.name), icon, r.label, roomActive(r), degText(f.temp), ' data-nroom="' + esc(r.name) + '"', f.open.length + f.trouble.length > 0 && !isTechnical(r.name));
    };
    var roomActive = function (r) { return S.view === "room" && S.room === r.name; };
    var anyTechActive = tech.some(roomActive);
    return '<aside class="fhth-side">' +
      '<a class="fhth-brand" href="' + esc(fhemUrl("#fresh-start")) + '"><div class="fhth-logo">F</div><div><b>FHEM</b><small>' + esc(t("home")) +
      (total ? " · " + total + " " + esc(t("devices")) : "") + "</small></div></a>" +
      '<button class="fhth-searchbtn" data-act="palette">' + ic("search", "sm") + " " + esc(t("search")) + ' <span class="fhth-kbd">' + (/Mac/.test(navigator.platform) ? "⌘ K" : "Strg K".replace("Strg", LANG === "DE" ? "Strg" : "Ctrl")) + "</span></button>" +
      navLink(fhemUrl("#fresh-start"), "house", t("start"), S.view === "start") +
      navLink(fhemUrl("#fresh-favorites"), "star", t("favorites"), S.view === "favorites", S.favorites.length || "") +
      '<div class="fhth-navlabel">' + esc(t("rooms")) + "</div>" +
      home.map(function (r) { return roomLink(r, roomIcon(r.name)); }).join("") +
      (tech.length ? '<button class="fhth-nav" data-act="morerooms">' + ic(anyTechActive ? "chevron-down" : "chevron-right") + ' <span class="t">' + esc(t("moreRooms")) + '</span><span class="cnt">' + tech.length + "</span></button>" +
        '<div class="fhth-more-rooms' + (anyTechActive ? " open" : "") + '">' +
        tech.map(function (r) { return navLink(roomUrl(r.name), "layers", r.label, roomActive(r), roomCount(r.name)); }).join("") + "</div>" : "") +
      '<div class="fhth-navlabel">' + esc(t("system")) + "</div>" +
      navLink(fhemUrl("?room=all"), "layout-grid", t("allDevices"), S.view === "all", total) +
      navLink(fhemUrl("#fresh-automations"), "workflow", t("automations"), S.view === "automations", automationCount()) +
      navLink(fhemUrl("#fresh-log"), "activity", t("events"), S.view === "log") +
      navLink(fhemUrl("#fresh-charts"), "chart-line", t("charts"), S.view === "charts") +
      navLink(fhemUrl("#fresh-settings"), "settings", t("settings"), S.view === "settings") +
      '<div class="grow"></div>' +
      '<button class="fhth-save fhth-keep-hidden" data-act="save">' + ic("save", "sm") + " " + esc(t("save")) + "</button>" +
      '<div class="fhth-status">' + Net.html() + "</div>" +
      "</aside>";
  }
  function automationCount() {
    if (!S.list) return "";
    return S.list.filter(function (d) { return AUTO_TYPES[d.type]; }).length || "";
  }
  function topbar(crumbs) {
    return '<div class="fhth-top"><div class="fhth-crumb">' + crumbs + '</div><div class="sp"></div>' +
      '<div class="fhth-tools-slot"></div>' +
      '<button class="fhth-iconbtn" data-act="cycletheme" title="' + esc(t("look")) + '">' + ic("sun-moon") + "</button>" +
      '<button class="fhth-btn primary" data-act="add">' + ic("plus", "sm") + " " + esc(t("addDevice")) + "</button></div>";
  }
  function phoneTop(title, extra) {
    return '<div class="fhth-phtop"><div class="ttl">' + esc(title) + '</div><span class="fhth-phx">' + (extra || "") +
      '</span><div class="fhth-tools-slot"></div></div>';
  }
  function tabbar(active) {
    var item = function (href, icon, label, key) {
      return '<a href="' + esc(href) + '" class="' + (active === key ? "on" : "") + '">' + ic(icon) + esc(label) + "</a>";
    };
    return '<nav class="fhth-tabbar">' + item(fhemUrl("#fresh-start"), "house", t("start"), "start") +
      item(fhemUrl("#fresh-rooms"), "layout-grid", t("rooms"), "rooms") +
      '<button data-act="palette"><span class="fab">' + ic("search") + "</span></button>" +
      item(fhemUrl("#fresh-log"), "activity", t("log"), "log") + item(fhemUrl("#fresh-more"), "settings", t("more"), "more") + "</nav>";
  }
  function crumbRoom(room) {
    var r = S.rooms.filter(function (x) { return x.name === room; })[0];
    return '<a href="' + esc(fhemUrl("?room=" + encodeURIComponent(room))) + '">' + esc(r ? r.label : room) + "</a>";
  }
  function crumbs(parts) {
    return ic(parts.icon || "house", "sm") + " " + parts.items.map(function (p, i) {
      return i === parts.items.length - 1 ? "<b>" + p + "</b>" : p;
    }).join(" " + ic("chevron-right", "sm") + " ");
  }
  var app = null;
  function mount(opts) {
    if (!app) {
      app = el("div", { id: "fhth" });
      document.body.appendChild(app);
    }
    var phoneTab = opts.tab || (S.view === "room" || S.view === "device" ? "rooms" : S.view === "log" ? "log" : S.view === "start" ? "start" : "more");
    var cls = "fhth-content" + (opts.wide ? " wide" : "") + (opts.classic ? " classic-wrap" : "");
    qa(":scope > #content", app).forEach(function (n) { n.remove(); });
    document.title = (opts.title ? opts.title + " · " : "") + "FHEM";
    if (!q(".fhth-app", app)) {
      app.innerHTML = '<div class="fhth-app">' + sidebar() + '<div class="fhth-main">' + topbar(opts.crumbs) + phoneTop(opts.phoneTitle || "", opts.phoneExtra) +
        '<div class="fhth-before">' + (opts.beforeContent || "") + '</div><div class="' + cls + '"></div></div></div>' + tabbar(phoneTab);
      adoptTools();
    } else {
      // the frame stays, only what differs is drawn: no flicker, buttons of other modules stay
      drawSide();
      q(".fhth-crumb", app).innerHTML = opts.crumbs;
      q(".fhth-phtop .ttl", app).textContent = opts.phoneTitle || "";
      q(".fhth-phx", app).innerHTML = opts.phoneExtra || "";
      var before = q(".fhth-before", app), old = q(".fhth-roomscroll", before), x = old ? old.scrollLeft : 0;
      before.innerHTML = opts.beforeContent || "";
      if (q(".fhth-roomscroll", before)) q(".fhth-roomscroll", before).scrollLeft = x;
      q(".fhth-main > .fhth-content", app).replaceWith(el("div", { "class": cls }));
      q(".fhth-tabbar", app).outerHTML = tabbar(phoneTab);
    }
    var active = q(".fhth-roomscroll .active", app);
    if (active && phoneQuery.matches) { var sc = active.parentNode; sc.scrollLeft = Math.max(0, active.offsetLeft - (sc.clientWidth - active.offsetWidth) / 2); }
    watchSave();
    Net.draw();
    return q(".fhth-main > .fhth-content", app);
  }
  function drawSide() {
    var side = q(".fhth-side", app);
    if (!side) return;
    var open = q(".fhth-more-rooms.open", side), next = el("div", {}, sidebar()).firstChild;
    if (open) q(".fhth-more-rooms", next).classList.add("open");
    morph(side, next);
    Net.draw();
    watchSave();
  }
  /* buttons of other fhempy modules (notifications bell) */
  var toolsObserver = null;
  function adoptTools() {
    var bar = q("#fhempyTools");
    if (!bar) {
      // the scripts of the modules may load after this one
      if (!toolsObserver && window.MutationObserver) {
        toolsObserver = new MutationObserver(function () { if (q("#fhempyTools")) { toolsObserver.disconnect(); toolsObserver = null; adoptTools(); } });
        toolsObserver.observe(document.body, { childList: true });
      }
      return;
    }
    var slots = qa(".fhth-tools-slot", app);
    var visible = phoneQuery.matches ? slots[1] : slots[0];
    qa("button", bar).concat(qa(".fhth-tools-slot > button", app)).forEach(function (b) {
      if (b.id !== "fhempySearchBtn" && visible && b.parentNode !== visible) visible.appendChild(b);
    });
    if (!bar.fhthWatched && window.MutationObserver) {
      bar.fhthWatched = true;
      new MutationObserver(adoptTools).observe(bar, { childList: true });
    }
  }
  var saveObserver = null;
  function watchSave() {
    var check = q("#saveCheck");
    if (!check || !app) return;
    var update = function () { qa(".fhth-save", app).forEach(function (btn) { btn.classList.toggle("fhth-keep-hidden", check.style.visibility === "hidden" || getComputedStyle(check).visibility === "hidden"); }); };
    update();
    if (saveObserver) saveObserver.disconnect();
    saveObserver = new MutationObserver(update);
    saveObserver.observe(check, { attributes: true, attributeFilter: ["style", "class"] });
  }

  /* ---------- pages without reload ----------
     Pages are drawn from the memory of this script. FHEMWEB itself is only
     asked for a new page when it has something of its own to show there:
     plots, pages of modules, command output. */
  function readUrl() {
    var p = new URLSearchParams(location.search);
    S.room = p.get("room") || ""; S.detail = p.get("detail") || ""; S.cmd = "";
  }
  function roomFlag(room) { return S.flags["r:" + room] || {}; }
  function typeKey(dev) { return "t:" + dev.type + (dev.fhempy ? ":" + dev.fhempy : ""); }
  function roomSign(room) { return (S.byRoom[room] || []).slice().sort().join(","); }
  function isEmbedDev(d) { return d.kind === "embed" && d.type !== "SVG" || d.kind === "generic" && /<(table|embed|iframe|canvas|select|object)\b/i.test(String(d.I.STATE || "")); }
  function canShow(u) {
    var p = new URLSearchParams(u.search);
    if (p.get("cmd") || p.get("fresh_ui") || !S.list) return false;
    if (/^#fresh-/.test(u.hash)) return true;
    var detail = p.get("detail"), room = p.get("room");
    if (detail) return !!S.devices[detail] && S.flags[typeKey(S.devices[detail])] !== "own";
    if (room === "all") return true;
    if (!room || !S.byRoom[room]) return false;
    var f = roomFlag(room);
    return !(f.embed && f.sign === roomSign(room)) && !devsOf(room).some(isEmbedDev);
  }
  function go(url, replace) {
    var u = new URL(url, location.href), sheet = q(".fhth-overlay.sheet", app || document);
    // the page takes the place of the quick view in the history
    if (sheet) { sheet.fhthClose(true); replace = true; }
    closeLayers();
    if (u.origin !== location.origin || u.pathname !== location.pathname || !canShow(u)) { House.store(); location.href = u.href; return; }
    try { history.replaceState({ fhthY: window.scrollY }, ""); } catch (e) { /* none */ }
    if (u.href === location.href) replace = true;
    history[replace ? "replaceState" : "pushState"]({ fhthY: 0 }, "", u.href);
    show(0);
  }
  function show(y) {
    readUrl();
    try { route(null); } catch (e) { if (window.console) console.error("fresh_ui", e); location.reload(); return; }
    window.scrollTo(0, y || 0);
  }
  function onBack(e) {
    if (S.skipPop) { S.skipPop = false; return; }
    var sheet = q(".fhth-overlay.sheet", app || document);
    if (sheet) { sheet.fhthClose(true); return; }
    closeLayers();
    if (!canShow(new URL(location.href))) { location.reload(); return; }
    show(e.state && e.state.fhthY);
  }
  function closeLayers() {
    qa(".fhth-overlay", app || document).forEach(function (o) { if (o.fhthClose) o.fhthClose(); });
    qa(".fhth-menu", app || document).forEach(function (m) { m.remove(); });
  }
  function onLink(e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || a.target || a.hasAttribute("download") || !app || !app.contains(a) || a.closest(".fhth-dsi")) return;
    var u = new URL(a.getAttribute("href"), location.href);
    if (u.origin !== location.origin || u.pathname !== location.pathname || new URLSearchParams(u.search).get("cmd")) return;
    if (!u.search && !u.hash) return;
    e.preventDefault();
    go(u.href);
  }
  /* what FHEMWEB would show for this address (without running its scripts) */
  function classicPage(query) {
    return fetch(root + query, { credentials: "same-origin" }).then(function (r) { return r.text(); }).then(function (text) {
      return new DOMParser().parseFromString(text, "text/html").querySelector("#content");
    }).catch(function () { return null; });
  }
  /* the current page again, after the configuration changed */
  function again() {
    return House.load().catch(function () { return null; }).then(function () {
      if (canShow(new URL(location.href))) show(window.scrollY); else location.reload();
    });
  }
  again.next = function (url) { return House.load().catch(function () { return null; }).then(function () { go(url); }); };

  /* ---------- devStateIcon ----------
     Commands a user put into devStateIcon (regexp:icon:command) are shown on
     cards and on the device page. Where FHEMWEB drew the state cell, the live
     cell is moved over: FHEMWEB keeps updating it by its informId and its
     icons and links stay as the user made them. Without it the simple form is
     read and each matching command becomes a button. */
  var DSI = {};
  function dsiCommands(dev) {
    var spec = String(dev.A.devStateIcon || "");
    if (!spec || /^\{/.test(spec.trim()) || spec.toLowerCase() === "none") return [];
    var st = String(dev.I.STATE !== undefined ? dev.I.STATE : stateOf(dev));
    var out = [];
    spec.split(/\s+/).forEach(function (part) {
      var bits = part.split(":");
      if (bits.length < 3 || !bits[2]) return;
      var re;
      try { re = new RegExp("^" + bits[0] + "$"); } catch (e) { return; }
      if (re.test(st) && out.indexOf(bits[2]) < 0) out.push(bits[2]);
    });
    return out;
  }
  function dsiHtml(dev) {
    if (!dev.A.devStateIcon) return "";
    if (DSI[dev.name]) return '<div class="fhth-dsi" data-dsi="' + esc(dev.name) + '"></div>';
    var cmds = dsiCommands(dev);
    return cmds.length ? '<div class="cmds fhth-dsi">' + cmds.map(function (c) { return '<button class="fhth-mini-btn" data-act="cmd" data-cmd="' + esc(c) + '">' + esc(c) + "</button>"; }).join("") + "</div>" : "";
  }
  function placeDsi(root) {
    qa("[data-dsi]", root).forEach(function (slot) {
      var node = DSI[slot.getAttribute("data-dsi")];
      if (node && (node.parentNode !== slot || slot.childNodes.length > 1)) { slot.textContent = ""; slot.appendChild(node); }
    });
  }
  function keepDsi(dev, cell) {
    if (!dev.A.devStateIcon || !cell || !cell.getAttribute("informId")) return;
    var box = el("div", { "class": "fhth-dsicell" });
    box.appendChild(cell);
    DSI[dev.name] = box;
  }

  /* ---------- what a device tells at a glance ---------- */
  function durText(sec) {
    if (!isFinite(sec)) return "";
    if (sec < 60) return "< 1 min";
    if (sec < 3600) return Math.floor(sec / 60) + " min";
    if (sec < 86400) return Math.floor(sec / 3600) + " h";
    var d = Math.floor(sec / 86400);
    return d === 1 ? t("day1") : t("days", { n: d });
  }
  function openSince(dev) {
    var r = dev.R.contact || dev.R.window || dev.R.state;
    return r ? durText(ago(r.t)) : "";
  }
  /* battery low or device gone: the things nobody should have to look for */
  function trouble(dev) {
    var low = false, r = dev.R;
    if (/^(dead|unreachable)$/i.test(stateOf(dev)) || r.Activity && /^dead/i.test(r.Activity.v) || r.availability && /^offline/i.test(r.availability.v) || r.reachable && /^(0|false|no)$/i.test(r.reachable.v)) return t("troubleDead");
    ["battery", "batteryState"].forEach(function (k) {
      if (!r[k]) return;
      if (/^(low|critical|empty|leer|schwach|replace)/i.test(r[k].v) || /^\d+\s*%$/.test(r[k].v) && num(r[k].v) <= 15) low = true;
    });
    ["batteryPercent", "battery_level"].forEach(function (k) { if (r[k] && num(r[k].v) <= 15) low = true; });
    return low ? t("troubleBattery") : "";
  }
  function median(a) {
    if (!a.length) return NaN;
    var s = a.slice().sort(function (x, y) { return x - y; }), m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }
  var CUR_TEMP = ["measured-temp", "temperature", "actual-temp", "measuredTemperature", "current"];
  /* the numbers of a room, of a section or of the house */
  function factsOf(devs) {
    var f = { temps: [], hums: [], lights: 0, lightsOn: 0, open: [], contacts: 0, power: 0, hasPower: false, trouble: [] };
    devs.forEach(function (d) {
      if (d.kind === "thermostat" || d.kind === "sensor") {
        var tv = num(rv(d, d.kind === "thermostat" ? CUR_TEMP : ["temperature"])), hv = num(rv(d, ["humidity"]));
        if (!isNaN(tv)) f.temps.push(tv);
        if (!isNaN(hv)) f.hums.push(hv);
      }
      if (d.kind === "light") { f.lights++; if (isOn(d)) f.lightsOn++; }
      if (d.kind === "contact") { f.contacts++; if (isOpen(d)) f.open.push(d); }
      // only what can be switched: a meter of the whole house would count everything twice
      if (d.R.power && d.sets.on !== undefined && !isNaN(num(d.R.power.v))) { f.power += num(d.R.power.v); f.hasPower = true; }
      if (trouble(d)) f.trouble.push(d);
    });
    f.temp = median(f.temps);
    f.hum = median(f.hums);
    return f;
  }
  function devsOf(room) { return (S.byRoom[room] || []).map(function (n) { return S.devices[n]; }).filter(Boolean); }
  function roomFacts(room) { return S.facts[room] || (S.facts[room] = factsOf(devsOf(room))); }
  function homeRooms() { return S.rooms.filter(function (r) { return !isTechnical(r.name); }); }
  function homeDevs(rooms) {
    var seen = {}, out = [];
    rooms.forEach(function (r) { devsOf(r.name).forEach(function (d) { if (!seen[d.name]) { seen[d.name] = 1; out.push(d); } }); });
    return out;
  }
  function degText(v) { return isNaN(v) ? "" : fmtNum1(v) + "°"; }
  function fmtNum1(n) { return isNaN(n) ? "–" : n.toLocaleString(LANG === "DE" ? "de-DE" : "en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }
  /* values beside the rooms in the menu */
  var Rooms = {
    live: function (names) {
      var hit = {};
      Object.keys(names).forEach(function (n) {
        var d = S.devices[n];
        if (!d) return;
        noteChange(d);
        (d.room ? d.room.split(",") : ["Unsorted"]).forEach(function (r) { r = r.trim(); hit[r] = 1; delete S.facts[r]; });
      });
      qa(".fhth-side [data-nroom]", app || document).forEach(function (a) {
        var r = a.getAttribute("data-nroom");
        if (!hit[r]) return;
        var f = roomFacts(r);
        setText(q(".cnt", a), degText(f.temp));
        a.classList.toggle("alert", f.open.length + f.trouble.length > 0);
      });
    }
  };
  function setText(node, text) { if (node && node.textContent !== text) node.textContent = text; }
  /* changes this page has seen, also between two visits */
  function signOf(d) {
    return unaimed(d, function () {
      if (d.kind === "light" || d.kind === "switch" || d.kind === "fan" || d.kind === "media") return /^set[_ -]/i.test(stateOf(d)) || trouble(d) ? null : isOn(d) ? "on" : "off";
      if (d.kind === "contact") return isOpen(d) ? "open" : "closed";
      if (d.kind === "lock" || d.kind === "presence") return stateOf(d);
      return null;
    });
  }
  function noteChange(d) {
    if (d.sets && !d.hasSets) return;
    var s = signOf(d);
    if (s === null || s === d.sig) return;
    var first = d.sig === undefined;
    d.sig = s;
    if (first) return;
    var r = (d.kind === "contact" && (d.R.contact || d.R.window)) || d.R.state, when = r && r.t ? Date.parse(String(r.t).replace(" ", "T")) : NaN;
    if (isNaN(when)) when = Date.now();
    S.recent.unshift({ n: d.name, s: s, t: when, me: Date.now() - (S.mine[d.name] || 0) < 5000 || !!d.P });
    S.recent.sort(function (a, b) { return b.t - a.t; });
    if (S.recent.length > 30) S.recent.length = 30;
    House.save();
  }
  function phaseOf(dev) {
    if (dev.P) return dev.P.phase === "send" || dev.P.phase === "wait" ? "wait" : dev.P.phase;
    return Date.now() - (dev.okAt || 0) < 1200 ? "done" : "";
  }
  function detailUrl(name) { return fhemUrl("?detail=" + encodeURIComponent(name)); }
  function roomUrl(name) { return fhemUrl("?room=" + encodeURIComponent(name)); }
  function toggleHtml(on, label) { return '<button class="fhth-toggle' + (on ? " on" : "") + '" data-act="toggle" role="switch" aria-checked="' + (on ? "true" : "false") + '" aria-label="' + esc(label) + '"></button>'; }
  function dimHtml(dev, on) {
    var d = dimSet(dev), val = num(rv(dev, [d])), rg = range(dev.sets[d]);
    var p = isNaN(val) ? 0 : (val - rg.min) / (rg.max - rg.min) * 100;
    return '<input type="range" class="fhth-range" data-act="dim" data-set="' + esc(d) + '" aria-label="' + esc(dev.alias + " " + sliderLabel(d)) + '" min="' + rg.min + '" max="' + rg.max + '" step="' + rg.step +
      '" value="' + (isNaN(val) || !on ? rg.min : val) + '" style="--p:' + (on ? p : 0) + '%">';
  }
  function dimText(dev) {
    var d = dimSet(dev), val = d ? num(rv(dev, [d])) : NaN;
    if (isNaN(val)) return "";
    var rg = range(dev.sets[d]);
    // brightness of some lamps runs to 254: people read percent
    return fmtNum((rg.max > 100 ? (val - rg.min) / (rg.max - rg.min) * 100 : val), 0) + " %";
  }
  function firstSet(dev, names) { return names.filter(function (c) { return dev.sets[c] !== undefined; })[0] || ""; }
  function blindCmds(dev) { return { down: firstSet(dev, ["down", "close", "closes", "closed"]), up: firstSet(dev, ["up", "open", "opens"]), stop: firstSet(dev, ["stop"]) }; }
  /* "up", "down" or something between ("") */
  function blindEnd(dev) {
    var s = stateOf(dev).trim();
    if (/^(open|opened|opens|up|oben|offen)$/i.test(s)) return "up";
    if (/^(closed|closes|close|down|unten|geschlossen|zu)$/i.test(s)) return "down";
    var p = num(rv(dev, ["position", "pct", "level"]));
    return p >= 99 ? "up" : p <= 1 ? "down" : "";
  }
  function segHtml(c, attr, label) {
    var b = function (cmdName, icon, cls, title) { return '<button ' + attr + '="' + esc(cmdName) + '"' + (cmdName ? "" : " disabled") + ' aria-label="' + esc(label + " " + title) + '" title="' + esc(title) + '">' + ic(icon, "sm" + cls) + "</button>"; };
    return '<span class="fhth-ud">' + b(c.down, "chevron-down", "", t("blindDown")) + (c.stop ? b(c.stop, "square", "", t("blindStop")) : "") + b(c.up, "chevron-up", "", t("blindUp")) + "</span>";
  }
  /* webCmd: the commands the user wants at hand, in their order, with the names
     of webCmdLabel. A command without value whose set has a list is a selection. */
  function webItems(dev) {
    var labels = String(dev.A.webCmdLabel || "");
    labels = /^\s*\{/.test(labels) ? [] : labels.split(/[:\n]/);
    return String(dev.A.webCmd || "").split(":").map(function (c, i) {
      c = c.trim();
      var word = c.split(" ")[0], opts = String(dev.sets[word] || ""), kind = "button", list = null;
      if (c === word && opts && opts !== "noArg") {
        if (/^(slider|knob)|^colorpicker,CT/.test(opts)) kind = "slider";
        else if (/^(colorpicker|time|textField|multiple|uzsu|widgetList|bitfield|sortable|iconRadio)/.test(opts)) kind = "ask";
        else { kind = "select"; list = opts.replace(/^(select|selectnumbers),/, "").split(","); if (list.length < 2) kind = "button"; }
      }
      return { cmd: c, word: word, kind: kind, list: list, label: (labels[i] || "").trim() || c };
    }).filter(function (w) { return w.cmd; });
  }
  function webHtml(dev, w, attr) {
    var now = stateOf(dev), val = rv(dev, [w.word]);
    if (w.kind === "select") {
      var cur = val !== undefined ? String(val) : now;
      return '<label class="fhth-websel">' + (w.label !== w.cmd ? "<span>" + esc(w.label) + "</span>" : "") + '<select data-websel="' + esc(w.word) + '" aria-label="' + esc(dev.alias + " " + w.label) + '">' + (w.list.indexOf(cur) < 0 ? '<option value="" selected>' + esc(w.word) + "</option>" : "") +
        w.list.map(function (o) { return '<option value="' + esc(o) + '"' + (o === cur ? " selected" : "") + ">" + esc(o.replace(/#/g, " ")) + "</option>"; }).join("") + "</select></label>";
    }
    var on = now === w.cmd || w.cmd !== w.word && val !== undefined && w.word + " " + val === w.cmd;
    return '<button class="fhth-webbtn' + (on ? " on" : "") + '" ' + attr + '="' + esc(w.cmd) + '" title="set ' + esc(dev.name + " " + w.cmd) + '">' + esc(w.label) + "</button>";
  }
  /* what webCmd offers beyond the controls the row has anyway */
  function webRow(dev, shown) {
    var items = webItems(dev).filter(function (w) { return shown.indexOf(w.cmd) < 0 && w.kind !== "ask" && (w.kind !== "slider" || /^(slider|knob)/.test(dev.sets[w.word])); });
    return items.length ? '<span class="w">' + items.map(function (w) {
      if (w.kind === "slider") {
        var rg = range(dev.sets[w.word]), v = num(rv(dev, [w.word]));
        return '<label class="fhth-websl"><span>' + esc(w.label) + '</span><input type="range" class="fhth-range" data-plain="1" data-act="dim" data-set="' + esc(w.word) + '" aria-label="' + esc(dev.alias + " " + w.label) + '" min="' + rg.min + '" max="' + rg.max + '" step="' + rg.step + '" value="' + (isNaN(v) ? rg.min : v) + '" style="--p:' + (isNaN(v) ? 0 : (v - rg.min) / (rg.max - rg.min) * 100) + '%"></label>';
      }
      return webHtml(dev, w, 'data-act="cmd" data-cmd'); }).join("") + "</span>" : "";
  }
  /* one device, one line: what it is, how it is, what can be done */
  function rowHtml(dev) {
    var k = dev.kind, on = isOn(dev), phase = phaseOf(dev), bad = trouble(dev), s = "", ctl = "", cls = "", icon = iconOf(dev);
    var canSwitch = dev.sets.on !== undefined && dev.sets.off !== undefined;
    if (k === "light" || k === "switch" || k === "fan") {
      if (on) cls = " on";
      var pw = k !== "light" && dev.R.power ? num(dev.R.power.v) : NaN;
      s = on ? (dimSet(dev) && dimText(dev)) || (!isNaN(pw) ? fmtNum(pw, 0) + " W" : t("isOn")) : t("isOff");
      ctl = (dimSet(dev) ? dimHtml(dev, on) : "") + (canSwitch ? toggleHtml(on, dev.alias) : "");
    } else if (k === "blind") {
      var end = blindEnd(dev), pos = num(rv(dev, ["position", "pct", "level"]));
      s = end === "up" ? t("blindIsUp") : end === "down" ? t("blindIsDown") : isNaN(pos) ? stateText(dev) : fmtNum(pos, 0) + " %";
      ctl = segHtml(blindCmds(dev), 'data-act="cmd" data-cmd', dev.alias);
    } else if (k === "thermostat") {
      var cur = num(rv(dev, CUR_TEMP)), setName = firstSet(dev, ["desired-temp", "desiredTemperature", "desired"]);
      var target = num(rv(dev, [setName || "desired-temp", "desiredTemperature", "desired"])), valve = num(rv(dev, ["actuator", "ValvePosition", "valveposition", "valve"]));
      s = isNaN(cur) ? "" : fmtNum1(cur) + " °C";
      if (valve > 0) cls = " heat";
      ctl = setName ? '<span class="fhth-step"><button data-act="temp" data-set="' + esc(setName) + '" data-step="-1" aria-label="' + esc(dev.alias + " −") + '">−</button><b>' + (isNaN(target) ? "–" : fmtNum1(target) + "°") +
        '</b><button data-act="temp" data-set="' + esc(setName) + '" data-step="1" aria-label="' + esc(dev.alias + " +") + '">+</button></span>' : "";
    } else if (k === "contact") {
      var o = isOpen(dev), since = o ? openSince(dev) : "";
      s = o ? (since ? t("openSince", { t: since }) : t("open")) : t("closed");
      if (o) cls = " warn";
    } else if (k === "sensor") {
      s = SENSOR_READINGS.filter(function (r) { return dev.R[r[0]] && r[0] !== "battery"; }).slice(0, 2).map(function (r) {
        var v = num(dev.R[r[0]].v);
        return isNaN(v) ? trState(dev.R[r[0]].v) : (r[2] === "°C" ? fmtNum1(v) : fmtNum(v, r[2] === "kWh" ? 1 : 0)) + " " + r[2];
      }).join(" · ") || stateText(dev);
    } else if (k === "media") {
      var playing = /play/i.test(stateOf(dev)) && !/pause|stop/i.test(stateOf(dev)), title = rv(dev, ["title", "currentTitle", "station"]);
      if (playing) cls = " on";
      s = playing && title ? title : playing ? t("playing") : stateText(dev);
      var pc = playing ? firstSet(dev, ["pause", "stop"]) : firstSet(dev, ["play"]);
      if (pc) ctl = '<button class="fhth-rowbtn" data-act="cmd" data-cmd="' + pc + '" aria-label="' + esc(dev.alias + " " + pc) + '">' + ic(playing ? "pause" : "play", "sm") + "</button>";
    } else {
      s = stateText(dev);
      if (k !== "automation") {
        if (canSwitch) { if (on) cls = " on"; ctl = toggleHtml(on, dev.alias); }
      } else if (dev.A.disable === "1") s = t("autoOff");
    }
    if (bad) { cls = " warn"; icon = "triangle-alert"; s = k === "light" || k === "switch" ? bad : bad + (s ? " · " + s : ""); }
    if (phase === "late" || phase === "err") s = dev.P.text;
    s = String(s).replace(/\s+/g, " ").slice(0, 80);
    var icons = dsiHtml(dev), bc = k === "blind" ? blindCmds(dev) : {}, web = webRow(dev, (canSwitch ? ["on", "off", "toggle"] : []).concat([bc.up, bc.down, bc.stop, dimSet(dev), k === "thermostat" ? firstSet(dev, ["desired-temp", "desiredTemperature", "desired"]) : ""]));
    return '<div class="fhth-row' + cls + (ctl || icons ? "" : " t") + (web ? " x" : "") + (phase ? " p-" + phase : "") + '" data-dev="' + esc(dev.name) + '">' + ic(icon) + '<a class="n" href="' + esc(detailUrl(dev.name)) + '" title="' + esc(dev.name) + '">' + esc(dev.alias) + '</a><span class="s' + (s.length < 11 ? " k" : "") + '"' + (s.length > 20 ? ' title="' + esc(s) + '"' : "") + ">" + esc(s) + "</span>" +
      '<span class="fhth-mark" aria-live="polite">' + (phase === "done" ? ic("check", "sm") : phase === "late" ? ic("clock", "sm") : phase === "err" ? ic("x", "sm") : "") + "</span>" + icons + (ctl ? '<span class="c">' + ctl + "</span>" : "") + web + "</div>";
  }
  function groupHtml(icon, title, sum, rows, extra, cls) {
    return '<section class="fhth-g' + (cls ? " " + cls : "") + '"><header>' + ic(icon) + "<h2>" + esc(title) + '</h2><span class="sum">' + sum + "</span>" + (extra || "") + "</header>" + rows + "</section>";
  }

  /* bring a drawn part to its new state and touch only what differs: running
     transitions, the focus, a finger on a slider and icons of FHEMWEB stay */
  function morph(a, b) {
    var i, at, k = function (n) { return n.nodeType === 1 ? n.getAttribute("data-dev") || n.getAttribute("data-key") || n.getAttribute("data-k") : null; };
    if (a.hasAttribute("data-keep")) return;
    if (a === S.drag) return;
    for (i = a.attributes.length - 1; i >= 0; i--) { at = a.attributes[i]; if (!b.hasAttribute(at.name)) a.removeAttribute(at.name); }
    for (i = 0; i < b.attributes.length; i++) { at = b.attributes[i]; if (a.getAttribute(at.name) !== at.value) a.setAttribute(at.name, at.value); }
    if (a.tagName === "INPUT") { if (a.type === "range" && a.value !== b.value) a.value = b.value; return; }
    if (a.hasAttribute("data-dsi")) return;
    var ca = a.firstChild, cb = b.firstChild;
    while (cb) {
      var nb = cb.nextSibling, key = k(cb), hit = ca;
      if (key !== null) while (hit && k(hit) !== key) hit = hit.nextSibling;
      else if (hit && k(hit) !== null) hit = null;
      if (hit && hit.nodeType === cb.nodeType && hit.nodeName === cb.nodeName) {
        if (hit !== ca) a.insertBefore(hit, ca); else ca = ca.nextSibling;
        if (cb.nodeType === 1) morph(hit, cb); else if (hit.nodeValue !== cb.nodeValue) hit.nodeValue = cb.nodeValue;
      } else a.insertBefore(cb, ca);
      cb = nb;
    }
    while (ca) { var na = ca.nextSibling; ca.remove(); ca = na; }
  }
  function redrawInto(node, htmlText) {
    var next = node.cloneNode(false);
    next.innerHTML = htmlText;
    morph(node, next);
    placeDsi(node);
  }

  /* ---------- device cards ---------- */
  function cardHtml(dev) {
    var k = dev.kind, on = isOn(dev), phase = phaseOf(dev), bad = trouble(dev), cls = "fhth-card fhth-dev", state = stateText(dev), body = "", right = "";
    var name = esc(dev.alias);
    if (k === "light" || k === "switch") {
      if (on) cls += " on";
      var d = dimSet(dev);
      var val = d ? num(rv(dev, [d])) : NaN;
      state = on ? t("on") + (!isNaN(val) ? " · " + dimText(dev) : "") : t("off");
      right = '<button class="fhth-toggle' + (on ? " on" : "") + '" data-act="toggle" aria-label="' + esc(t("on")) + '"></button>';
      if (d) {
        var rg = range(dev.sets[d]);
        var p = isNaN(val) ? 0 : (val - rg.min) / (rg.max - rg.min) * 100;
        body = '<div class="fhth-minirow">' + ic("sun", "sm") + '<input type="range" class="fhth-range" data-act="dim" data-set="' + esc(d) +
          '" min="' + rg.min + '" max="' + rg.max + '" step="' + rg.step + '" value="' + (isNaN(val) ? rg.min : val) + '" style="--p:' + (on ? p : 0) + '%"></div>';
      }
    } else if (k === "blind") {
      var pos = num(rv(dev, ["position", "pct", "level"]));
      if (isNaN(pos)) pos = num(state);
      state = isNaN(pos) ? state : t("openPct", { n: fmtNum(pos, 0) });
      var down = ["down", "close", "closes"].filter(function (c) { return dev.sets[c] !== undefined; })[0];
      var up = ["up", "open", "opens"].filter(function (c) { return dev.sets[c] !== undefined; })[0];
      body = '<div class="fhth-seg"><button data-act="cmd" data-cmd="' + esc(down || "") + '"' + (down ? "" : " disabled") + ">" + ic("chevron-down", "sm") +
        '</button><button class="' + (!isNaN(pos) && pos > 0 && pos < 100 ? "on" : "") + '" data-act="open">' + (isNaN(pos) ? "–" : fmtNum(pos, 0) + " %") +
        '</button><button data-act="cmd" data-cmd="' + esc(up || "") + '"' + (up ? "" : " disabled") + ">" + ic("chevron-down", "sm").replace('class="i sm"', 'class="i sm" style="transform:rotate(180deg)"') + "</button></div>";
    } else if (k === "thermostat") {
      cls += " heat";
      var cur = num(rv(dev, ["measured-temp", "temperature", "actual-temp", "measuredTemperature", "current"]));
      var setName = ["desired-temp", "desiredTemperature", "desired"].filter(function (c) { return dev.sets[c] !== undefined; })[0];
      var target = num(rv(dev, [setName || "desired-temp", "desiredTemperature", "desired"]));
      var valve = rv(dev, ["actuator", "ValvePosition", "valveposition", "valve"]);
      state = valve !== undefined ? t("heating") + " · " + (LANG === "DE" ? "Ventil " : "Valve ") + String(valve).replace(/\s*%?$/, " %") :
        !isNaN(target) ? t("target") + " " + fmtNum(target, 1) + " °C" : stateText(dev);
      body = '<div class="fhth-tempctl"><div class="fhth-big">' + (isNaN(cur) ? "–" : fmtNum(cur, 1)) + '<small>°C</small></div><div class="sp"></div>' +
        (setName ? '<button class="pm" data-act="temp" data-set="' + esc(setName) + '" data-step="-1">−</button><div style="font-weight:650">' + (isNaN(target) ? "–" : fmtNum(target, 1)) + '°</div><button class="pm" data-act="temp" data-set="' + esc(setName) + '" data-step="1">+</button>' : "") + "</div>";
    } else if (k === "sensor") {
      var sr = sensorReading(dev);
      var v = num(rv(dev, [sr[0]]));
      if (sr[0] === "co2") { cls += v < 1000 ? " okc" : " warn"; state = "CO₂ · " + (v < 1000 ? (LANG === "DE" ? "gut" : "good") : (LANG === "DE" ? "lüften" : "ventilate")); }
      body = '<div class="fhth-big">' + (isNaN(v) ? esc(rv(dev, [sr[0]])) : fmtNum(v, sr[2] === "°C" ? 1 : 0)) + "<small>" + sr[2] + "</small></div>";
    } else if (k === "contact") {
      var o = isOpen(dev);
      cls += o ? " warn" : " okc";
      right = '<span class="fhth-pill ' + (o ? "warn" : "ok") + '">' + esc(o ? t("open") : t("closed")) + "</span>";
    } else if (k === "media") {
      var playing = /play/i.test(stateOf(dev)) && !/pause|stop/i.test(stateOf(dev));
      if (playing) cls += " on";
      var vol = rv(dev, ["volume", "Volume"]);
      state = (playing ? t("playing") : stateText(dev)) + (rv(dev, ["title", "currentTitle", "station"]) ? " · " + rv(dev, ["title", "currentTitle", "station"]) : "");
      right = vol !== undefined ? '<span class="fhth-pill ' + (playing ? "on" : "") + '">' + esc(fmtNum(num(vol), 0)) + " %</span>" : "";
    } else if (k === "automation") {
      right = '<span class="fhth-pill ' + (dev.A.disable === "1" ? "" : "acc") + '">' + esc(state.slice(0, 24)) + "</span>";
      state = dev.type;
    } else if (k === "scene") {
      right = '<span class="fhth-pill acc">' + esc(state) + "</span>";
      state = dev.type;
    } else {
      if (on) cls += " on";
    }
    var cb = k === "blind" ? blindCmds(dev) : {};
    body += webRow(dev, (dev.sets.on !== undefined && dev.sets.off !== undefined && (k === "light" || k === "switch" || k === "fan") ? ["on", "off", "toggle"] : []).concat([cb.up, cb.down, cb.stop, dimSet(dev), k === "thermostat" ? firstSet(dev, ["desired-temp", "desiredTemperature", "desired"]) : ""]));
    body += dsiHtml(dev);
    if (!body) cls += " flat";
    if (bad) { if (!/ warn/.test(cls)) cls += " warn"; state = bad + (k === "contact" ? "" : " · " + state); }
    if (phase === "late" || phase === "err") state = dev.P.text;
    if (phase) cls += " p-" + phase;
    return '<div class="' + cls + '" data-dev="' + esc(dev.name) + '"><div class="row"><div class="ic">' + ic(iconOf(dev)) + '</div><div class="txt"><div class="name">' + name +
      '</div><div class="state">' + esc(state) + "</div></div>" + '<span class="fhth-mark">' + (phase === "done" ? ic("check", "sm") : phase === "late" ? ic("clock", "sm") : phase === "err" ? ic("x", "sm") : "") + "</span>" + (right ? (right.indexOf("fhth-toggle") >= 0 ? right : '<div class="right">' + right + "</div>") : "") + "</div>" + body + "</div>";
  }
  function embedCard(dev, node) {
    var card = el("div", { "class": "fhth-card fhth-dev embed", "data-dev": dev.name });
    card.innerHTML = '<div class="row"><h2>' + esc(dev.alias) + '</h2><div class="sp"></div><a class="fhth-btn sm ghost" href="' + esc(fhemUrl("?detail=" + encodeURIComponent(dev.name))) + '">' + ic("chevron-right", "sm") + "</a></div>" +
      '<div class="embedbox"></div><div class="fhth-embednote">' + ic("layers", "sm") + " " + esc(t("embedNote", { t: dev.type })) + "</div>";
    if (node) q(".embedbox", card).appendChild(node);
    return card;
  }
  /* clicks on rows and cards: controls act, the rest opens the device */
  function bindCards(container) {
    var devOf = function (node) {
      var card = node.closest("[data-dev]");
      return card && container.contains(card) && !card.classList.contains("embed") && !card.hasAttribute("data-plot") ? S.devices[card.getAttribute("data-dev")] : null;
    };
    container.addEventListener("click", function (e) {
      if (e.defaultPrevented) return;
      var dev = devOf(e.target), hit = e.target.closest("[data-act]");
      // the name and the row open the quick view; with Ctrl or the middle button the page
      var nameLink = e.target.closest("a.n, .name a");
      if (dev && !hit && (nameLink ? !(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button) : !e.target.closest("a[href], input, button, select, .c, .w, .fhth-dsi")) && !container.closest(".arranging") && !container.classList.contains("arranging") && quickable(dev)) { e.preventDefault(); openSheet(dev); return; }
      // links work as links; those of devStateIcon run their command themselves
      if (!dev || e.target.closest("a[href]") || e.target.closest(".fhth-dsi") && !hit) return;
      if (!hit) { if (!e.target.closest("input, button, select, .c, .w")) go(detailUrl(dev.name)); return; }
      var what = hit.getAttribute("data-act");
      e.preventDefault();
      e.stopPropagation();
      if (what === "toggle") doSet(dev, isOn(dev) ? "off" : "on");
      else if (what === "cmd") { if (hit.getAttribute("data-cmd")) doSet(dev, hit.getAttribute("data-cmd")); }
      else if (what === "temp") {
        var setName = hit.getAttribute("data-set"), rg = range(dev.sets[setName], { min: 5, step: 0.5, max: 30 }), cur = num(rv(dev, [setName]));
        if (isNaN(cur)) cur = 20;
        var next = Math.min(rg.max, Math.max(rg.min, cur + parseFloat(hit.getAttribute("data-step")) * (rg.step || 0.5)));
        doSetSoon(dev, setName + " " + Math.round(next * 100) / 100);
      } else if (what === "open") go(detailUrl(dev.name));
    });
    container.addEventListener("change", function (e) {
      var dev = e.target.matches("[data-websel]") && devOf(e.target);
      if (dev && e.target.value) doSet(dev, e.target.getAttribute("data-websel") + " " + e.target.value);
    });
    bindRanges(container, function (r) { var dev = r.getAttribute("data-act") === "dim" && devOf(r); if (dev) doSet(dev, r.getAttribute("data-set") + " " + r.value); });
  }
  /* sliders: while the finger is down nothing redraws them */
  function bindRanges(container, done) {
    container.addEventListener("input", function (e) {
      var r = e.target;
      if (!r.matches || !r.matches(".fhth-range")) return;
      S.drag = r;
      r.style.setProperty("--p", ((r.value - r.min) / (r.max - r.min) * 100) + "%");
      var row = r.closest(".fhth-row"), s = row && q(".s", row);
      if (s && !r.hasAttribute("data-plain")) s.textContent = Math.round((r.value - r.min) / (r.max - r.min) * 100) + " %";
    });
    container.addEventListener("change", function (e) {
      if (!e.target.matches(".fhth-range")) return;
      S.drag = null;
      done(e.target);
    });
  }

  /* ---------- plots ----------
     FHEM does the work that needs FHEM (log files, databases, functions and
     labels of the .gplot file) and answers with its SVG. It is asked for in a
     large size and only read: the lines with their scale, the names, the ticks.
     Everything visible is drawn here, in the size and the colours of this page.
     Values with different scales get their own field below each other instead
     of two scales left and right of the same lines. */
  var Plots = (function () {
    var cache = {}, state = { zoom: "day", off: 0 }, seq = 0, NS = "http://www.w3.org/2000/svg";
    var ZOOMS = [["qday", "6 h"], ["day", "plotDay"], ["week", "plotWeek"], ["month", "plotMonth"], ["year", "plotYear"]];
    // colour family the user picked in the plot editor (l0 red, l1 green ...)
    var COLOR = { l0: "red", l1: "green", l2: "blue", l3: "magenta", l4: "orange", l5: "ink", l6: "aqua", l7: "grey", l8: "yellow" }, ORDER = ["blue", "orange", "aqua", "yellow", "magenta", "green", "violet", "red"];
    function isPlot(d) { return !!d && d.type === "SVG"; }
    function urlOf(dev) {
      var i = dev.I, big = !(S.devices[S.web] || { A: {} }).A.SVGcache;
      return fhemUrl("/SVG_showLog?dev=" + encodeURIComponent(dev.name) + "&logdev=" + encodeURIComponent(i.LOGDEVICE || "") + "&gplotfile=" + encodeURIComponent(i.GPLOTFILE || "") +
        "&logfile=" + encodeURIComponent(i.LOGFILE || "CURRENT") + "&pos=" + encodeURIComponent("zoom=" + state.zoom + ";off=" + state.off) + (big ? "&plotsize=2400,1200" : ""));
    }
    function pairs(text) {
      var n = String(text || "").match(/-?\d+(?:\.\d+)?(?:e[-+]?\d+)?/gi) || [], out = [];
      for (var i = 0; i + 1 < n.length; i += 2) out.push([+n[i], +n[i + 1]]);
      return out;
    }
    function at(n, name) { return parseFloat(n.getAttribute(name)); }
    /* the SVG of FHEM as data */
    function read(text) {
      var svg = new DOMParser().parseFromString(text, "text/html").querySelector("svg"), border = svg && q("rect.border", svg);
      if (!svg) return { error: "" };
      if (!border) return { error: (q("text", svg) || {}).textContent || "" };
      var p = { x: at(border, "x"), y: at(border, "y"), w: at(border, "width"), h: at(border, "height"), title: (q("#svg_title", svg) || {}).textContent || "", series: [], axes: [], t0: NaN, tmul: 0 };
      var info = {};
      qa("text[line_id]", svg).forEach(function (n) {
        var tip = q("title", n), m = tip && tip.textContent.match(/Min:(\S+) Max:(\S+) Last:(\S+)$/);
        info[n.getAttribute("line_id")] = { name: n.firstChild ? n.firstChild.nodeValue : "", min: m && m[1], max: m && m[2], last: m && m[3] };
      });
      var byId = {};
      qa("[y_mul]", svg).forEach(function (n) {
        var cls = n.getAttribute("class") || "", st = cls.match(/\bl(\d)(\w*)/), id = n.getAttribute("id") || "line_" + n.getAttribute("title") + cls;
        var s = byId[id];
        if (!s) {
          s = byId[id] = { id: id, name: (info[id] || {}).name || n.getAttribute("title") || "", info: info[id] || {}, style: st ? "l" + st[1] : "", fill: !!st && /^fill/.test(st[2]), dot: !!st && st[2] === "dot",
            step: /\b(steps|fsteps|histeps)\b/.test(cls), min: at(n, "y_min"), mul: at(n, "y_mul"), yh: at(n, "y_h"), log: n.getAttribute("scale") === "log", marks: [], pts: [] };
          p.series.push(s);
        }
        if (n.hasAttribute("t_mul")) { p.t0 = at(n, "x_off"); p.tmul = at(n, "t_mul"); } else { p.x0 = at(n, "x_off"); p.xmul = at(n, "x_mul"); }
        var tag = n.tagName.toLowerCase(), css = n.getAttribute("style") || "";
        if (tag === "path") {
          var d = (n.getAttribute("d") || "").trim();
          if (!d) return;
          var closed = /Z\s*$/.test(d), line = closed ? d.replace(/^M\s*\S+\s+L\s*(\S+)/, "M $1").replace(/\s*L\s*\S+\s*Z\s*$/, "") : d;
          s.marks.push({ line: line, area: closed ? d : "" });
          var pp = pairs(line), by = /C/.test(line) ? 3 : /Q/.test(line) ? 2 : 1;
          pp.forEach(function (x, i) { if (!(i % by)) s.pts.push(x); });
        } else if (tag === "polyline") {
          var pl = pairs(n.getAttribute("points")), str = function (l) { return l.length ? "M " + l.map(function (x) { return x.join(","); }).join(" L ") : ""; };
          if (!pl.length) return;
          var both = /stroke:\s*none/.test(css), only = /fill:\s*none/.test(css), inner = s.fill && !both && !only ? pl.slice(1, -1) : s.fill && only ? pl.slice(1) : pl;
          s.marks.push({ line: both ? "" : str(inner), area: s.fill && !only ? str(pl) + " Z" : "" });
          if (!both) s.pts = s.pts.concat(inner);
        } else if (tag === "rect" && !(Math.abs(at(n, "width") - at(n, "height")) < 0.01 && at(n, "width") < 30)) {
          var b = { x: at(n, "x"), y: at(n, "y"), w: at(n, "width"), h: at(n, "height") };
          s.bar = true;
          if (b.w > 0) { s.marks.push({ bar: b }); s.pts.push([b.x + b.w, b.y]); }
        } else if (tag === "line" && /horizontalLine/.test(cls)) {
          var y1 = at(n, "y1"), a = [at(n, "x1"), y1], z = [at(n, "x2"), y1];
          s.step = true; s.marks.push({ line: "M " + a + " L " + z }); s.pts.push(a, z);
        } else {
          var c = tag === "circle" ? [at(n, "cx"), at(n, "cy")] : tag === "rect" ? [at(n, "x") + at(n, "width") / 2, at(n, "y") + at(n, "height") / 2] : null;
          if (!c) {
            var pt = tag === "line" ? [[at(n, "x1"), at(n, "y1")], [at(n, "x2"), at(n, "y2")]] : pairs(n.getAttribute("points"));
            c = [0, 1].map(function (k) { return pt.reduce(function (sum, v) { return sum + v[k]; }, 0) / (pt.length || 1); });
          }
          s.marks.push({ dot: c }); s.pts.push(c);
        }
      });
      p.series.reverse();
      p.series.forEach(function (s, i) { s.pts = s.pts.filter(function (x) { return x[0] >= p.x - 1 && x[0] <= p.x + p.w + 1; }).sort(function (a, b) { return a[0] - b[0]; }); s.color = COLOR[s.style] || ORDER[i % ORDER.length]; });
      qa("g", svg).forEach(function (g) {
        var ticks = qa("text.ylabel", g).map(function (n) { return { y: at(n, "y") - 4, text: n.textContent.trim() }; });
        if (ticks.length) p.axes.push({ ticks: ticks });
      });
      var side = function (c) { return qa("text." + c + "[transform]", svg).map(function (n) { return n.textContent.trim(); }); };
      p.labels = side("ylabel").concat(side("y2label"));
      p.xticks = p.tmul ? [] : qa("text.ylabel[text-anchor=middle]:not([transform])", svg).filter(function (n) { return n.parentNode === svg; }).map(function (n) { return { x: at(n, "x"), text: n.textContent.trim() }; });
      p.fields = fieldsOf(p);
      return p;
    }
    function valueOf(s, y) { var v = s.min + (s.yh - y - 0.5) / s.mul; return s.log ? Math.pow(10, v) : v; }
    /* one field for every scale, with the ticks FHEM made for it */
    function fieldsOf(p) {
      var list = [], used = {};
      p.series.forEach(function (s) {
        var f = list.filter(function (x) { return Math.abs(x.min - s.min) < 1e-9 && Math.abs(x.mul - s.mul) < 1e-9 && x.log === s.log; })[0];
        if (!f) list.push(f = { min: s.min, mul: s.mul, yh: s.yh, log: s.log, series: [] });
        f.series.push(s);
      });
      list.forEach(function (f) {
        var fits = function (a) { return a.ticks.every(function (k) { var v = parseFloat(k.text); return !isNaN(v) && Math.abs(v - valueOf(f, k.y)) <= Math.max(1.6 / f.mul, Math.abs(v) * 0.02); }); };
        var i = p.axes.map(function (a, n) { return n; }).filter(function (n) { return !used[n] && fits(p.axes[n]); })[0];
        if (i !== undefined) { used[i] = 1; f.ticks = p.axes[i].ticks; f.label = p.labels[i] || ""; }
      });
      list.forEach(function (f) {
        if (f.ticks) return;
        var i = p.axes.map(function (a, n) { return n; }).filter(function (n) { return !used[n] && p.axes[n].ticks.some(function (k) { return isNaN(parseFloat(k.text)); }); })[0];
        if (i !== undefined) { used[i] = 1; f.ticks = p.axes[i].ticks; f.label = p.labels[i] || ""; f.words = f.ticks.length < 5; }
      });
      return list;
    }
    function two(n) { return String(n).padStart(2, "0"); }
    function when(sec, long) {
      var d = new Date(sec * 1000), day = LANG === "DE" ? two(d.getDate()) + "." + two(d.getMonth() + 1) + "." : d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
      return long ? day + " " + two(d.getHours()) + ":" + two(d.getMinutes()) : day;
    }
    /* times worth a label for this width */
    function timeTicks(from, to, width) {
      var H = 3600, D = 86400, span = to - from, max = Math.max(2, Math.floor(width / (span > 2 * D && span < 8.1 * D ? 82 : 62))), out = [], d = new Date(from * 1000), step = [300, 600, 900, 1800, H, 2 * H, 3 * H, 4 * H, 6 * H, 12 * H, D, 2 * D, 3 * D, 7 * D].filter(function (x) { return span / x <= max; })[0];
      if (step) {
        d.setHours(0, 0, 0, 0);
        for (var i = 0; i < 9000; i++) {
          var sec = d.getTime() / 1000;
          if (sec > to) break;
          if (sec >= from - 1) out.push({ t: sec, text: step >= D || d.getHours() + d.getMinutes() === 0 && span > 1.2 * D ? (span <= 8 * D ? d.toLocaleDateString(LANG === "DE" ? "de" : undefined, { weekday: "short" }) + " " : "") + when(sec) : two(d.getHours()) + ":" + two(d.getMinutes()) });
          if (step >= D) d.setDate(d.getDate() + step / D); else d.setMinutes(d.getMinutes() + step / 60);
        }
        return out;
      }
      var months = [1, 2, 3, 6, 12].filter(function (m) { return span / (30.4 * D * m) <= max; })[0] || 24;
      d = new Date(d.getFullYear(), 0, 1);
      while (d.getTime() / 1000 <= to) {
        if (d.getTime() / 1000 >= from - 1) out.push({ t: d.getTime() / 1000, text: months >= 12 || d.getMonth() === 0 && span > 400 * D ? String(d.getFullYear()) : d.toLocaleDateString(LANG === "DE" ? "de" : undefined, { month: "short" }) });
        d.setMonth(d.getMonth() + months);
      }
      return out;
    }
    function node(name, attrs, parent, text) {
      var n = document.createElementNS(NS, name);
      Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
      if (text !== undefined) n.textContent = text;
      if (parent) parent.appendChild(n);
      return n;
    }
    function show(v, s) {
      if (s.words) return s.words(v);
      var fine = Math.max(0, Math.min(2, Math.floor(Math.log(s.mul) / Math.LN10)));
      return fmtNum(Number(v.toFixed(fine)), fine);
    }
    /* draws one plot into its card */
    function paint(card, p) {
      var host = q(".fhth-plotbox", card), width = Math.floor(host.clientWidth);
      if (!width) return;
      var off = card.fhthOff || (card.fhthOff = {}), fields = p.fields, small = fields.length > 1, id = "fhthp" + (++seq);
      var H = fields.map(function (f) { return f.words ? 54 : small ? 130 : width < 500 ? 170 : 200; }), gap = small ? (fields.some(function (f) { return f.label; }) ? 38 : 24) : 0, top = 10;
      var longest = 2;
      fields.forEach(function (f) { (f.ticks || []).forEach(function (k) { longest = Math.max(longest, k.text.length); }); });
      var left = Math.min(90, longest * 6.6 + 8), W = width - left - 10, total = top + H.reduce(function (a, b) { return a + b + gap; }, 0) - gap + 24;
      if (fields.some(function (f) { return f.label; })) { top += 16; total += 16; }
      var X = function (x) { return left + (x - p.x) / p.w * W; };
      var svg = node("svg", { "class": "fhth-chart", width: width, height: total, viewBox: "0 0 " + width + " " + total, style: "width:" + width + "px;height:" + total + "px", role: "img", tabindex: "0", "aria-label": card.getAttribute("data-title") || "" });
      var xt = p.tmul ? timeTicks(p.t0, p.t0 + p.w / p.tmul, W).map(function (k) { return { x: p.x + (k.t - p.t0) * p.tmul, text: k.text }; }) : p.xticks, y0 = top, dots = [];
      fields.forEach(function (f, i) {
        var h = H[i], y1 = y0, base = y0 + h, Y = function (y) { return y1 + (y - p.y) / p.h * h; }, box = node("clipPath", { id: id + i }, svg);
        node("rect", { x: left, y: y0 - 2, width: W + 2, height: h + 4 }, box);
        if (f.label) node("text", { x: 0, y: y0 - 11, "class": "lab" }, svg, f.label);
        var last = -99;
        (f.ticks || []).slice().sort(function (a, b) { return b.y - a.y; }).forEach(function (k) {
          var y = Y(k.y);
          if (y < y0 - 1 || y > base + 1) return;
          node("line", { x1: left, x2: left + W, y1: y, y2: y, "class": "grid" }, svg);
          if (last !== -99 && last - y < 15) return;
          last = y;
          node("text", { x: left - 7, y: y + 4, "class": "tick", "text-anchor": "end" }, svg, LANG === "DE" && /^-?\d+\.\d+$/.test(k.text) ? k.text.replace(".", ",") : k.text);
        });
        xt.forEach(function (k) { var x = X(k.x); if (x > left + 1 && x < left + W) node("line", { x1: x, x2: x, y1: y0, y2: base, "class": "grid v" }, svg); });
        node("line", { x1: left, x2: left + W, y1: base, y2: base, "class": "base" }, svg);
        var move = function (d) { return d.replace(/(-?\d+(?:\.\d+)?)[ ,]+(-?\d+(?:\.\d+)?)/g, function (m, x, y) { return X(+x).toFixed(1) + "," + Y(+y).toFixed(1); }); };
        var names = f.words && f.ticks;
        f.series.forEach(function (s) {
          s.words = names ? function (v) { var best = names.slice().sort(function (a, b) { return Math.abs(valueOf(f, a.y) - v) - Math.abs(valueOf(f, b.y) - v); })[0]; return best.text; } : null;
          s.Y = Y;
          if (off[s.id]) return;
          var g = node("g", { "clip-path": "url(#" + id + i + ")", "class": "ser c-" + s.color + (s.dot ? " dot" : "") }, svg);
          // more values than the line can show: the span they cover and their mean
          if (!s.bar && !s.words && s.pts.length > W * 1.3 && !s.marks.some(function (m) { return m.dot; })) {
            var slots = [], n = Math.floor(W / 3);
            s.pts.forEach(function (v) { var k = Math.min(n, Math.max(0, Math.floor((v[0] - p.x) / p.w * n))), o = slots[k] || (slots[k] = { x: (k + 0.5) / n * W + left, a: v[1], z: v[1], sum: 0, n: 0 }); o.a = Math.min(o.a, v[1]); o.z = Math.max(o.z, v[1]); o.sum += v[1]; o.n++; });
            slots = slots.filter(Boolean);
            var xy = function (y) { return function (o) { return o.x.toFixed(1) + "," + Y(y(o)).toFixed(1); }; };
            node("path", { d: "M" + slots.map(xy(function (o) { return o.a; })).concat(slots.slice().reverse().map(xy(function (o) { return o.z; }))).join("L") + "Z", "class": "area band" }, g);
            node("path", { d: "M" + slots.map(xy(function (o) { return o.sum / o.n; })).join("L"), "class": "line" }, g);
          } else s.marks.forEach(function (m, i) {
            // FHEM gives the bars of a year the width of days: not over the neighbour
            var gap = m.bar && Math.min.apply(null, [s.marks[i - 1], s.marks[i + 1]].map(function (o) { return o && o.bar && Math.abs(o.bar.x - m.bar.x) || 1e9; }));
            if (m.area) node("path", { d: move(m.area), "class": "area" }, g);
            if (m.line) node("path", { d: move(m.line), "class": "line" + (s.pts.length > 700 ? " thin" : "") }, g);
            if (m.dot) node("circle", { cx: X(m.dot[0]).toFixed(1), cy: Y(m.dot[1]).toFixed(1), r: 3, "class": "pt" }, g);
            if (m.bar) {
              var bw = Math.max(1, Math.min(m.bar.w, gap) / p.w * W), thin = bw > 5 ? 2 : bw > 2 ? 0.6 : 0, w2 = Math.min(24, bw - thin), zero = Math.max(y1, Math.min(base, Y(s.yh + (s.log ? 0 : s.min * s.mul)))), ye = Y(m.bar.y), yb = Math.max(zero, ye), yt = Math.max(y1, Math.min(zero, ye)), r = ye <= zero ? Math.min(3, w2 / 2, Math.max(0, yb - yt)) : 0, xb = X(m.bar.x) + (bw - w2) / 2;
              if (yb - yt > 0.2) node("path", { d: "M" + xb + "," + yb + "V" + (yt + r) + "q0,-" + r + " " + r + ",-" + r + "h" + (w2 - 2 * r) + "q" + r + ",0 " + r + "," + r + "V" + yb + "Z", "class": "bar" }, g);
            }
          });
          dots.push({ s: s, n: node("circle", { r: 4, "class": "hit c-" + s.color, cx: -9, cy: -9 }, svg) });
        });
        y0 = base + gap;
      });
      var bottom = y0 - gap;
      xt.forEach(function (k) { var x = X(k.x); if (x < left - 1 || x > left + W + 1) return; node("text", { x: Math.max(left, x), y: bottom + 17, "class": "tick", "text-anchor": x < left + 14 ? "start" : x > left + W - 16 ? "end" : "middle" }, svg, k.text); });
      var cross = node("line", { "class": "cross", x1: -9, x2: -9, y1: top, y2: bottom }, svg), tip = el("div", { "class": "fhth-ptip" }), xs = [], cur = -1, hideAt = 0;
      dots.forEach(function (d) { d.s.pts.forEach(function (v) { xs.push(v[0]); }); });
      xs = xs.sort(function (a, b) { return a - b; }).filter(function (v, i, a) { return !i || v !== a[i - 1]; });
      var hide = function () { svg.classList.remove("hot"); tip.classList.remove("on"); cur = -1; };
      var focus = function (i) {
        if (i < 0 || i >= xs.length) return;
        cur = i;
        var x = xs[i], px = X(x);
        cross.setAttribute("x1", px); cross.setAttribute("x2", px);
        tip.textContent = "";
        tip.appendChild(el("b", {})).textContent = p.tmul ? when(p.t0 + (x - p.x) / p.tmul, true) : fmtNum(p.x0 + (x - p.x) / (p.xmul || 1), 2);
        dots.forEach(function (d) {
          // the value that counted at this moment
          var l = d.s.pts, a = 0, z = l.length - 1;
          while (a < z) { var m = (a + z + 1) >> 1; if (l[m][0] <= x) a = m; else z = m - 1; }
          var v = l.length && (l[a][0] <= x + 1) ? l[a] : null;
          d.n.setAttribute("cx", v ? X(d.s.step ? x : v[0]) : -9); d.n.setAttribute("cy", v ? d.s.Y(v[1]) : -9);
          if (!v) return;
          var row = tip.appendChild(el("div", {}));
          row.appendChild(el("i", { "class": "c-" + d.s.color }));
          row.appendChild(el("strong", {})).textContent = show(v.length > 2 ? v[2] : valueOf(d.s, v[1]), d.s);
          row.appendChild(el("span", {})).textContent = d.s.name;
        });
        svg.classList.add("hot"); tip.classList.add("on");
        var tw = tip.offsetWidth;
        tip.style.left = Math.max(0, Math.min(width - tw, px > width / 2 ? px - tw - 12 : px + 12)) + "px";
      };
      var point = function (e) {
        if (!xs.length) return;
        var x = p.x + (e.clientX - svg.getBoundingClientRect().left - left) / W * p.w, a = 0, z = xs.length - 1;
        while (a < z) { var m = (a + z) >> 1; if (xs[m] < x) a = m + 1; else z = m; }
        if (a && x - xs[a - 1] < xs[a] - x) a--;
        clearTimeout(hideAt);
        focus(a);
      };
      svg.addEventListener("pointermove", point);
      svg.addEventListener("pointerdown", point);
      svg.addEventListener("pointerleave", function (e) { if (e.pointerType === "touch") hideAt = setTimeout(hide, 2500); else hide(); });
      svg.addEventListener("blur", hide);
      svg.addEventListener("keydown", function (e) {
        if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
        e.preventDefault();
        focus(cur < 0 ? xs.length - 1 : cur + (e.key === "ArrowLeft" ? -1 : 1));
      });
      card.classList.remove("none");
      card.classList.add("drawn");
      host.textContent = "";
      host.appendChild(svg);
      host.appendChild(tip);
      var legend = q(".fhth-legend", card);
      legend.innerHTML = p.series.map(function (s) {
        var f = function (v) { return v === null || v === undefined || v === "" ? "" : s.words ? s.words(+v) : fmtNum(+v, 2); }, now = f(s.info.last), lo = f(s.info.min), hi = f(s.info.max);
        return '<button type="button" data-series="' + esc(s.id) + '" aria-pressed="' + !off[s.id] + '" class="' + (off[s.id] ? "off" : "") + '"><i class="c-' + s.color + (s.bar || s.fill ? " box" : s.dot ? " dot" : "") + '"></i>' + esc(s.name) + (now ? " <b>" + esc(now) + "</b>" : "") +
          (lo && hi && !s.words && lo !== hi ? ' <small title="' + esc(t("plotRange")) + '">' + esc(lo) + " – " + esc(hi) + "</small>" : "") + "</button>";
      }).join("");
    }
    function note(card, text) { card.classList.add("none"); q(".fhth-legend", card).textContent = ""; q(".fhth-plotbox", card).innerHTML = '<div class="fhth-empty">' + esc(text) + "</div>"; }
    function draw(card) {
      var dev = S.devices[card.getAttribute("data-plot")], hit = cache[card.fhthUrl];
      if (!dev || !hit) return;
      if (hit.hist) { if (hit.series.length) paint(card, hit); else note(card, t("plotNone")); return; }
      if (hit.img) { q(".fhth-plotbox", card).innerHTML = '<img alt="" src="' + esc(card.fhthUrl) + '">'; return; }
      if (hit.error !== undefined) { note(card, hit.error || t("plotNone")); return; }
      var named = String(hit.title).trim();
      q(".fhth-plotsub", card).textContent = /<L\d+>|\.log$|<TL>/.test(named) || named === dev.alias ? "" : named;
      if (!hit.series.some(function (s) { return s.pts.length; })) { note(card, t("plotNone")); return; }
      paint(card, hit);
    }
    function load(card, force) {
      var dev = S.devices[card.getAttribute("data-plot")];
      if (!dev) return;
      var hist = card.getAttribute("data-hist");
      // the snapshot of an older version does not know where the values come from
      if (!hist && dev.I.LOGDEVICE === undefined && !card.fhthAsked) { card.fhthAsked = true; loadDevices(dev.name).then(function () { load(card, force); }, function () { note(card, t("offlineShort")); }); return; }
      var span = hist && { qday: 6, day: 24, week: 168, month: 720, year: 720 }[card.hasAttribute("data-fixed") ? "day" : state.zoom] * 3600, shift = hist && (card.hasAttribute("data-fixed") ? 0 : state.off);
      var url = hist ? "hist:" + dev.name + ":" + hist + ":" + span + ":" + shift : urlOf(dev);
      card.fhthUrl = url;
      if (cache[url]) draw(card);
      if (cache[url] && !force && Date.now() - cache[url].time < 60000) { card.classList.remove("busy"); return; }
      card.classList.add("busy");
      (hist ? History.plot(dev, hist.split(","), Date.now() / 1000 + (shift - 1) * span, Date.now() / 1000 + shift * span) : fetch(url, { credentials: "same-origin" }).then(function (r) {
        if (/image\/png/.test(r.headers.get("content-type") || "")) return { img: true };
        return r.text().then(read);
      })).then(function (p) {
        p.time = Date.now();
        var keys = Object.keys(cache);
        if (keys.length > 60) keys.sort(function (a, b) { return cache[a].time - cache[b].time; }).slice(0, 20).forEach(function (k) { delete cache[k]; });
        cache[url] = p;
        if (card.fhthUrl !== url) return;
        card.classList.remove("busy");
        if (card.isConnected) draw(card);
      }, function () { card.classList.remove("busy"); if (!cache[url]) note(card, t("offlineShort")); });
    }
    function rangeText() {
      var d = new Date(), o = state.off, de = LANG === "DE", loc = de ? "de" : undefined;
      if (!o) return t({ qday: "plotNow", day: "today", week: "plotThisWeek", month: "plotThisMonth", year: "plotThisYear" }[state.zoom]);
      if (state.zoom === "qday") return o * 6 + " h";
      if (state.zoom === "day") { d.setDate(d.getDate() + o); return o === -1 ? t("yesterday") : d.toLocaleDateString(loc, { weekday: "short", day: "numeric", month: "short" }); }
      if (state.zoom === "week") return o === -1 ? t("plotLastWeek") : o + " " + t("plotWeeks");
      if (state.zoom === "month") return new Date(d.getFullYear(), d.getMonth() + o, 1).toLocaleDateString(loc, { month: "long", year: "numeric" });
      return String(d.getFullYear() + o);
    }
    function pastText() {
      var span = { qday: 6, day: 24, week: 168, month: 720, year: 720 }[state.zoom] * 3600, now = Date.now() / 1000;
      return when(now + (state.off - 1) * span, state.zoom === "qday" || state.zoom === "day") + " –";
    }
    function barHtml(hist) {
      return '<div class="fhth-plotbar' + (hist ? ' hist' : "") + '"><span class="fhth-segm">' + ZOOMS.filter(function (z) { return !hist || z[0] !== "year"; }).map(function (z) { return '<button type="button" data-pzoom="' + z[0] + '" class="' + (state.zoom === z[0] ? "on" : "") + '">' + esc(z[1].indexOf("plot") ? z[1] : t(z[1])) + "</button>"; }).join("") + '</span><span class="nav"><button type="button" class="fhth-iconbtn" data-poff="-1" aria-label="' + esc(t("plotPrev")) + '">' + ic("chevron-left", "sm") +
        '</button><button type="button" class="now" data-poff="0">' + esc(!hist ? rangeText() : state.off ? pastText() : t("histNow")) + '</button><button type="button" class="fhth-iconbtn" data-poff="1" aria-label="' + esc(t("plotNext")) + '"' + (state.off >= 0 ? " disabled" : "") + ">" + ic("chevron-right", "sm") + "</button></span></div>";
    }
    function cardHtml(dev, link) {
      return '<div class="fhth-plotcard" data-keep="1" data-dev="' + esc(dev.name) + '" data-plot="' + esc(dev.name) + '" data-title="' + esc(dev.alias) + '"><div class="phead">' + (link ? '<a href="' + esc(detailUrl(dev.name)) + '">' + esc(dev.alias) + "</a>" : "") + '<span class="fhth-plotsub"></span></div><div class="fhth-legend"></div><div class="fhth-plotbox"></div></div>';
    }
    /* the history of readings, without a plot device */
    function histHtml(dev, readings, fixed) {
      return (fixed ? "" : barHtml(true)) + '<div class="fhth-plotcard hist" data-keep="1" data-plot="' + esc(dev.name) + '" data-hist="' + esc(readings.join(",")) + '"' + (fixed ? " data-fixed" : "") + ' data-title="' + esc(dev.alias) + '"><div class="phead"><span class="fhth-plotsub"></span></div><div class="fhth-legend"></div><div class="fhth-plotbox"></div></div>';
    }
    /* cards below root get their plot as soon as they come into view */
    function mountAll(root) {
      var cards = qa("[data-plot]", root).filter(function (c) { return !c.fhthOn; });
      if (!cards.length) return;
      var see = new window.IntersectionObserver(function (list) { list.forEach(function (e) { e.target.fhthSeen = e.isIntersecting; if (e.isIntersecting && e.target.fhthDue) { e.target.fhthDue = false; load(e.target); } }); }, { rootMargin: "300px" });
      var size = new window.ResizeObserver(function (list) { list.forEach(function (e) { var w = Math.round(e.contentRect.width); if (e.target.fhthW !== undefined && e.target.fhthW !== w) draw(e.target.closest("[data-plot]")); e.target.fhthW = w; }); });
      cards.forEach(function (c) {
        c.fhthOn = c.fhthDue = true;
        see.observe(c);
        size.observe(q(".fhth-plotbox", c));
        c.addEventListener("click", function (e) {
          var b = e.target.closest("[data-series]");
          if (!b) return;
          var k = b.getAttribute("data-series");
          c.fhthOff = c.fhthOff || {};
          c.fhthOff[k] = !c.fhthOff[k];
          draw(c);
        });
      });
    }
    function again(force) { qa("[data-plot]", app || document).forEach(function (c) { if (c.fhthSeen) load(c, force); else c.fhthDue = true; }); }
    document.addEventListener("click", function (e) {
      var z = e.target.closest && e.target.closest("[data-pzoom]"), o = e.target.closest && e.target.closest("[data-poff]");
      if (!z && !o) return;
      e.preventDefault();
      if (z) { state.zoom = z.getAttribute("data-pzoom"); state.off = 0; } else { var by = +o.getAttribute("data-poff"); state.off = by ? Math.min(0, state.off + by) : 0; }
      qa(".fhth-plotbar", app).forEach(function (b) { b.outerHTML = barHtml(b.classList.contains("hist")); });
      again();
    });
    // the newest values, only while somebody looks at them
    setInterval(function () { if (!document.hidden && !state.off && app && q("[data-plot]", app)) again(true); }, 300000);
    document.addEventListener("visibilitychange", function () { if (!document.hidden && !state.off && app) again(); });
    return { is: isPlot, hist: histHtml, card: cardHtml, bar: barHtml, mount: mountAll, read: read };
  })();

  /* ---------- history of a reading ----------
     Every reading a FileLog or DbLog writes has a history, no plot needed. */
  var History = (function () {
    var logs = null, asking = null, YES = "(on|open|opened|present|true|yes|motion|playing|an|offen)", NO = "(off|closed|absent|false|no|no_?motion|stopped|paused|aus|zu)", ON = new RegExp("^" + YES + "$", "i"), OFF = new RegExp("^" + NO + "$", "i");
    function load() {
      if (logs) return Promise.resolve(logs);
      return asking || (asking = jsonlist("TYPE=(FileLog|DbLog) TYPE REGEXP logfile disable").then(function (res) {
        logs = res.map(function (r) {
          var i = r.Internals || {}, re = null;
          try { re = new RegExp("^(?:" + i.REGEXP + ")$"); } catch (e) { /* Perl only */ }
          return re && (r.Attributes || {}).disable !== "1" ? { name: r.Name, type: i.TYPE, re: re, file: i.logfile || "" } : null;
        }).filter(Boolean).sort(function (a, b) { return a.type < b.type ? 1 : -1; });
        return logs;
      }, function () { asking = null; return []; }));
    }
    function numeric(v) { return /^\s*-?\d+(\.\d+)?(\s*[^\s\d:.-]\S*)?\s*$/.test(String(v)); }
    function drawable(v) { return numeric(v) || ON.test(String(v).trim()) || OFF.test(String(v).trim()); }
    /* the logs that write this reading (after load) */
    function logsOf(dev, reading) {
      var r = dev.R[reading];
      if (!logs || !r || !drawable(r.v)) return [];
      var text = reading === "state" ? r.v : reading + ": " + r.v;
      return logs.filter(function (l) { return l.re.test(dev.name) || l.re.test(dev.name + ":" + text); });
    }
    function stamp(sec) { var d = new Date(sec * 1000); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19).replace("T", "_"); }
    /* a log with a file per day or month is asked file by file */
    function parts(file, from, to) {
      var out = [], at = new Date(from * 1000), unit = /%[djVWUu]/.test(file) ? "day" : /%[mbB]/.test(file) ? "month" : "year", a = from;
      for (var i = 0; i < 40 && a < to; i++) {
        var next = unit === "day" ? new Date(at.getFullYear(), at.getMonth(), at.getDate() + 1) : unit === "month" ? new Date(at.getFullYear(), at.getMonth() + 1, 1) : new Date(at.getFullYear() + 1, 0, 1);
        out.push([a, Math.min(to, next.getTime() / 1000 - 1)]);
        at = next; a = next.getTime() / 1000;
      }
      return out;
    }
    function points(text) {
      var out = [];
      String(text || "").split("\n").forEach(function (l) {
        var m = l.match(/^(\d{4})-(\d\d)-(\d\d)[_ ](\d\d):(\d\d):(\d\d)\S*\s+(\S+)/);
        if (!m) return;
        var v = ON.test(m[7]) ? 1 : OFF.test(m[7]) ? 0 : parseFloat(m[7]);
        if (!isNaN(v)) out.push({ t: new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]).getTime() / 1000, v: v });
      });
      return out;
    }
    function ask(dev, reading, from, to) {
      var list = logsOf(dev, reading), re = function (x) { return regexEscape(x).replace(/:/g, "\\x3a"); };
      var one = function (i) {
        var l = list[i], all = [];
        if (!l) return [];
        // a FileLog only returns numbers, so words are asked for as 1 and 0
        var line = "\\s" + re(dev.name) + "\\s" + (reading === "state" ? "" : re(reading) + "\\x3a\\s"), col = reading === "state" ? 3 : 4;
        var spec = l.type === "DbLog" ? dev.name + ":" + reading : numeric(dev.R[reading].v) ? col + ":" + line + (reading === "state" ? "[^\\x3a]*$" : "") + "::" :
          '"1":(?i)' + line + YES + "\\s*$:: \"0\":(?i)" + line + NO + "\\s*$::";
        return (l.type === "DbLog" ? [[from, to]] : parts(l.file, from, to)).reduce(function (p, x) {
          return p.then(function () { return cmd("get " + l.name + (l.type === "DbLog" ? " - - " : " CURRENT - ") + stamp(x[0]) + " " + stamp(x[1]) + " " + spec, 30000); }).then(function (text) { all = all.concat(points(text)); });
        }, Promise.resolve()).then(function () { return all.length ? all : one(i + 1); });
      };
      return Promise.resolve(one(0));
    }
    function scale(lo, hi) {
      if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
      var raw = (hi - lo) / 4, p = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), step = [1, 2, 5, 10].map(function (x) { return x * p; }).filter(function (x) { return x >= raw * 0.9; })[0];
      return { min: Math.floor(lo / step + 1e-9) * step, max: Math.ceil(hi / step - 1e-9) * step, step: step };
    }
    function plot(dev, readings, from, to) {
      return load().then(function () { return Promise.all(readings.map(function (r) { return ask(dev, r, from, to); })); }).then(function (res) {
        var W = 2400, H = 1000, p = { hist: true, x: 0, y: 0, w: W, h: H, t0: from, tmul: W / (to - from), series: [], fields: [], xticks: [], title: "" };
        res.forEach(function (list, i) {
          list.sort(function (a, b) { return a.t - b.t; });
          // the last value before this time still counts at its start
          var before = list.filter(function (x) { return x.t < from; }).pop();
          list = list.filter(function (x) { return x.t >= from && x.t <= to; });
          if (before) list.unshift({ t: from, v: before.v });
          if (!list.length) return;
          var seen = {};
          list = list.filter(function (x) { var k = x.t + ":" + x.v; if (seen[k]) return false; seen[k] = 1; return true; });
          var now = dev.R[readings[i]], bool = !!now && !numeric(now.v), vs = list.map(function (x) { return x.v; }), lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs);
          var sc = bool ? { min: -0.1, max: 1.1, step: 1 } : scale(lo, hi), mul = H / (sc.max - sc.min), last = list[list.length - 1];
          var f = { min: sc.min, mul: mul, yh: H, log: false, ticks: [], words: bool };
          for (var v = bool ? 0 : sc.min; v <= sc.max + 1e-9; v += sc.step) f.ticks.push({ y: H - (v - sc.min) * mul, text: bool ? trState(v ? wordOf(now.v, true) : wordOf(now.v, false)) : fmtNum(v, sc.step < 1 ? 1 - Math.floor(Math.log(sc.step) / Math.LN10 + 1e-9) - 1 : 0) });
          var s = { id: readings[i], name: readings[i] === "state" ? t("state") : readings[i], info: { last: last.v, min: lo, max: hi }, color: ["blue", "orange", "aqua"][i % 3], fill: bool, step: bool, min: f.min, mul: mul, yh: H, log: false, marks: [], pts: [] };
          s.pts = list.map(function (x) { return [(x.t - from) * p.tmul, H - (x.v - sc.min) * mul, x.v]; });
          // a value counts until the next one comes
          var end = (Math.min(to, Date.now() / 1000) - from) * p.tmul;
          if (end > s.pts[s.pts.length - 1][0]) s.pts.push([end, s.pts[s.pts.length - 1][1], last.v]);
          var d = "M", zero = H - (0 - sc.min) * mul;
          s.pts.forEach(function (x, n) { d += (n ? "L" : "") + (bool && n ? x[0].toFixed(1) + "," + s.pts[n - 1][1].toFixed(1) + "L" : "") + x[0].toFixed(1) + "," + x[1].toFixed(1); });
          s.marks.push({ line: d, area: bool ? "M" + s.pts[0][0].toFixed(1) + "," + zero.toFixed(1) + "L" + d.slice(1) + "L" + end.toFixed(1) + "," + zero.toFixed(1) + "Z" : "" });
          f.series = [s];
          p.fields.push(f); p.series.push(s);
        });
        return p;
      });
    }
    function wordOf(now, on) {
      var pairs = [["on", "off"], ["open", "closed"], ["present", "absent"], ["motion", "nomotion"], ["true", "false"], ["playing", "stopped"]];
      now = String(now).trim().toLowerCase();
      var hit = pairs.filter(function (x) { return x.indexOf(now) >= 0; })[0] || (/^(opened|offen|zu)$/.test(now) ? pairs[1] : pairs[0]);
      return hit[on ? 0 : 1];
    }
    return { load: load, has: function (dev, reading) { return logsOf(dev, reading).length > 0; }, plot: plot };
  })();

  /* ---------- quick view ----------
     A tap on a device in a room: its controls and the last 24 hours, without
     leaving the room. Everything else is one tap further. */
  var SHEET_KINDS = /^(light|switch|blind|thermostat|fan|media|sensor|contact|lock|presence|motion)$/;
  function quickable(dev) {
    return !!dev && S.flags[typeKey(dev)] !== "own" && (SHEET_KINDS.test(dev.kind) || dev.kind === "generic" && (webItems(dev).length > 0 || dev.sets.on !== undefined && dev.sets.off !== undefined));
  }
  function mainReadings(dev) {
    var has = function (k) { return dev.R[k] && History.has(dev, k); };
    var temps = CUR_TEMP.filter(has).slice(0, 1);
    var list = dev.kind === "thermostat" ? temps : dev.kind === "sensor" ? SENSOR_READINGS.map(function (r) { return r[0]; }).filter(has).slice(0, 2) :
      dev.kind === "blind" ? ["position", "pct", "level"].filter(has).slice(0, 1) : dev.kind === "switch" ? ["power"].filter(has) : [];
    return list.length ? list : has("state") ? ["state"] : temps;
  }
  function openSheet(dev) {
    closeLayers();
    var pushed = false, visit = S.visit;
    var o = overlay('<div class="fhth-sheet" role="dialog" aria-modal="true" aria-label="' + esc(dev.alias) + '"><div class="fhth-grab"></div><header></header><div class="ctl"></div><div class="hist"></div><div class="vals"></div><a class="fhth-more" href="' + esc(detailUrl(dev.name)) + '">' + esc(t("allDetails")) + ic("chevron-right", "sm") + "</a></div>");
    var ov = o.el, sheet = q(".fhth-sheet", ov), shut = ov.fhthClose;
    ov.classList.add("sheet");
    // "back" on the phone closes the sheet, the room below stays as it is
    try { history.pushState({ fhthSheet: true, fhthY: window.scrollY }, "", location.href); pushed = true; } catch (e) { /* none */ }
    var close = function (byBack) {
      if (!ov.isConnected) return;
      shut();
      if (pushed && byBack !== true) { S.skipPop = true; history.back(); }
    };
    ov.fhthClose = close;
    var draw = function () {
      if (!ov.isConnected) return;
      var phase = phaseOf(dev), bad = trouble(dev), st = phase === "late" || phase === "err" ? dev.P.text : sheetState(dev);
      redrawInto(q("header", sheet), '<span class="fhth-bigic' + (isOn(dev) ? " on" : dev.kind === "thermostat" ? " heat" : "") + '">' + ic(iconOf(dev)) + '</span><div class="n"><h2>' + esc(dev.alias) + '</h2><span class="s' + (phase ? " p-" + phase : "") + '">' + esc(st) + (bad ? " · " + esc(bad) : "") + '</span></div><button class="fhth-iconbtn" data-close aria-label="' + esc(t("closeIt")) + '">' + ic("x", "sm") + "</button>");
      var parts = panelParts(dev);
      redrawInto(q(".ctl", sheet), (parts.items ? '<div class="fhth-ctlgrid">' + parts.items + "</div>" : "") + parts.quick);
      var drawn = mainReadings(dev), vals = SENSOR_READINGS.map(function (r) { return r[0]; }).concat(["batteryPercent", "batteryState"]).filter(function (k, i, a) { return dev.R[k] && a.indexOf(k) === i && drawn.indexOf(k) < 0; }).slice(0, 6);
      redrawInto(q(".vals", sheet), dev.kind === "sensor" || dev.kind === "thermostat" ? vals.map(function (k) { return '<div class="fhth-row"><span class="n">' + esc(k) + '</span><span class="s">' + esc(dev.R[k].v) + "</span></div>"; }).join("") : "");
    };
    draw();
    placeDsi(sheet);
    var listener = function (names) { if (names[dev.name]) draw(); };
    S.listeners.push(listener);
    History.load().then(function () { return dev.full ? null : loadDevices(dev.name); }).catch(function () { return null; }).then(function () {
      if (!ov.isConnected || S.visit !== visit) return;
      draw();
      var list = mainReadings(dev), at = q(".hist", sheet);
      if (!list.length) return;
      at.innerHTML = "<h3>" + esc(t("last24")) + "</h3>" + Plots.hist(dev, list, true);
      Plots.mount(at);
    });
    bindRanges(sheet, function (r) { doSet(dev, r.getAttribute("data-set") + " " + r.value); });
    sheet.addEventListener("change", function (e) { if (e.target.matches("[data-websel]") && e.target.value) doSet(dev, e.target.getAttribute("data-websel") + " " + e.target.value); });
    sheet.addEventListener("click", function (e) {
      if (e.target.closest("[data-close]")) { close(); return; }
      var hit = e.target.closest("[data-dact], [data-act=cmd]");
      if (!hit) return;
      e.stopPropagation();
      var what = hit.getAttribute("data-dact");
      if (what === "toggle") doSet(dev, isOn(dev) ? "off" : "on");
      else if (what === "quick" || hit.hasAttribute("data-act")) doSet(dev, hit.getAttribute("data-cmd"));
    });
    // pull the sheet down
    var y0 = null;
    sheet.addEventListener("touchstart", function (e) { e.stopPropagation(); y0 = sheet.scrollTop <= 0 && !e.target.closest("input, select, .fhth-chart") ? e.touches[0].clientY : null; }, { passive: true });
    sheet.addEventListener("touchmove", function (e) { if (y0 !== null) sheet.style.transform = "translateY(" + Math.max(0, e.touches[0].clientY - y0) + "px)"; }, { passive: true });
    sheet.addEventListener("touchend", function (e) { var far = y0 !== null && e.changedTouches[0].clientY - y0 > 90; y0 = null; if (far) close(); else sheet.style.transform = ""; });
    q("[data-close]", sheet).focus({ preventScroll: true });
  }
  function sheetState(dev) {
    if (dev.kind === "light" || dev.kind === "switch") return isOn(dev) ? dimSet(dev) && dimText(dev) || t("isOn") : t("isOff");
    if (dev.kind === "contact") return isOpen(dev) ? t("open") : t("closed");
    if (dev.kind === "thermostat") { var c = num(rv(dev, CUR_TEMP)); return isNaN(c) ? stateText(dev) : fmtNum1(c) + " °C"; }
    return stateText(dev).slice(0, 60);
  }

  /* ---------- used most ----------
     What is switched in this browser, and when: kept here, never sent. */
  var Used = (function () {
    var KEY = "fhthUsed:" + location.port + root, data = null;
    function get() { if (!data) { try { data = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { data = {}; } } return data; }
    function day() { return Math.floor(Date.now() / 86400000); }
    function part() { return Math.floor(new Date().getHours() / 6); }
    function faded(u) { return Math.pow(0.95, Math.max(0, day() - u.d)); }
    return {
      count: function (name) {
        var all = get(), u = all[name] || (all[name] = { d: day(), n: [0, 0, 0, 0] }), f = faded(u);
        u.n = u.n.map(function (x) { return Math.round(x * f * 100) / 100; });
        u.d = day();
        u.n[part()]++;
        var names = Object.keys(all);
        if (names.length > 80) names.sort(function (a, b) { return all[a].d - all[b].d; }).slice(0, 20).forEach(function (n) { delete all[n]; });
        try { localStorage.setItem(KEY, JSON.stringify(all)); } catch (e) { /* full */ }
      },
      /* now counts three times as much as the rest of the day */
      top: function (n) {
        var all = get(), p = part();
        var score = function (u) { return (u.n[p] * 2 + u.n.reduce(function (a, b) { return a + b; }, 0)) * faded(u); };
        return Object.keys(all).filter(function (k) { return S.devices[k] && score(all[k]) >= 2; }).sort(function (a, b) { return score(all[b]) - score(all[a]); }).slice(0, n).map(function (k) { return S.devices[k]; });
      }
    };
  })();

  /* ---------- room page ---------- */
  function classicRows(content) {
    var rows = {};
    qa("tr[class*='devname_']", content).forEach(function (tr) {
      var m = tr.className.match(/devname_(\S+)/);
      if (m) rows[m[1]] = tr;
    });
    return rows;
  }
  // FHEMWEB puts plots (SVG) and other page end modules without group attribute
  // after the room table, not into a device row: nodes per device name
  function pageEndParts(content) {
    var parts = {}, order = [], zoom = null, last = null;
    var main = q(":scope > table.roomoverview", content);
    var node = main ? main.nextSibling : null;
    var nameOf = function (n) {
      if (n.nodeType !== 1) return "";
      var m = (" " + n.className + " ").match(/ SVG_(\S+) /);
      if (m) return m[1];
      var inf = n.getAttribute("informid") || n.getAttribute("data-name") || n.getAttribute("dev") || "";
      if (!inf) { var sub = q("[informid], [data-dev]", n); inf = sub ? (sub.getAttribute("informid") || sub.getAttribute("data-dev")) : ""; }
      return String(inf).split("-")[0];
    };
    while (node) {
      var next = node.nextSibling;
      // svg.js renames the zoom links to Room_<room>_svgZoomControl
      if (node.nodeType === 1 && (/svgZoomControl$/.test(node.getAttribute("data-name") || "") || q("[data-name$=svgZoomControl]", node))) zoom = node;
      else if (node.nodeType === 1 && !/^(BR|SCRIPT|STYLE)$/.test(node.tagName) || node.nodeType === 3 && node.textContent.trim()) {
        var name = nameOf(node) || last || "";
        if (name) {
          if (!parts[name]) { parts[name] = el("div"); order.push(name); }
          parts[name].appendChild(node);
          last = name;
        }
      }
      node = next;
    }
    return { parts: parts, order: order, zoom: zoom };
  }
  function needsEmbed(dev, tr) {
    if (Plots.is(dev)) return false; // drawn here
    if (dev.kind === "embed") return true;
    if (!tr) return false;
    var cell = tr.querySelector("td[informId]") || tr.cells[1];
    if (!cell) return false;
    return !!cell.querySelector("table, embed, iframe, canvas, object, .fhemWidget input[type=text], select") && dev.kind === "generic";
  }
  function scenesRow(devs) {
    var items = [];
    devs.filter(function (d) { return d.kind === "scene"; }).forEach(function (d) {
      var opts = String(d.sets.scene || "").split(",").filter(function (s) { return s && !/^(select|multiple)/.test(s); });
      opts.slice(0, 8).forEach(function (s) {
        var on = stateOf(d) === s;
        var icon = /aus|off/i.test(s) ? "power" : /tv|fernseh|kino|movie/i.test(s) ? "tv" : /nacht|night|gemüt|cozy|abend|evening/i.test(s) ? "moon" : "sun";
        items.push('<button class="fhth-scene' + (on ? " on" : "") + '" data-scene="' + esc(d.name) + '" data-value="' + esc(s) + '"><span class="ic">' + ic(icon) + "</span>" + esc(s) + "</button>");
      });
    });
    return items.length ? '<div class="fhth-scenes">' + items.join("") + "</div>" : "";
  }
  // devices without group attribute land in a few broad sections (like the mockups)
  var AUTO_SECTION = { light: "light", "switch": "light", blind: "climate", thermostat: "climate", fan: "climate",
    sensor: "sensors", contact: "sensors", lock: "sensors", presence: "sensors", motion: "sensors", embed: "sensors",
    media: "more", generic: "more", automation: "auto", scene: "auto" };
  var SECTION_ORDER = ["light", "climate", "sensors", "more", "auto"];
  var SECTION_ICON = { light: "lightbulb", "switch": "plug", blind: "blinds", thermostat: "thermometer", sensor: "gauge", contact: "door-closed",
    media: "speaker", automation: "workflow", embed: "chart-line", scene: "sparkles", generic: "box", lock: "lock", presence: "user", motion: "radar", fan: "fan",
    climate: "thermometer", sensors: "gauge", more: "box", auto: "workflow" };
  function autoTitle(key, kinds) {
    var de = LANG === "DE", has = function (k) { return kinds.indexOf(k) >= 0; }, only = function (list) { return kinds.every(function (k) { return list.indexOf(k) >= 0; }); };
    if (key === "light") return only(["light"]) ? (de ? "Licht" : "Lights") : only(["switch"]) ? t("sections")["switch"] : (de ? "Licht & Schalter" : "Lights & switches");
    if (key === "climate") return only(["blind"]) ? t("sections").blind : only(["thermostat", "fan"]) ? t("sections").thermostat : (de ? "Beschattung & Klima" : "Blinds & climate");
    if (key === "sensors") return only(["embed"]) ? t("sections").embed : has("embed") ? (de ? "Sensoren & Diagramme" : "Sensors & charts") : only(["contact"]) ? t("sections").contact : (de ? "Sensoren" : "Sensors");
    if (key === "more") return only(["media"]) ? t("sections").media : only(["generic"]) ? t("sections").generic : (de ? "Medien & Weitere" : "Media & more");
    return only(["automation"]) ? t("sections").automation : only(["scene"]) ? t("sections").scene : (de ? "Automationen & Szenen" : "Automations & scenes");
  }
  function hasScenes(d) { return d.kind === "scene" && String(d.sets.scene || "").split(",").some(function (s) { return s && !/^(select|multiple)/.test(s); }); }
  function sectionsOf(devs, groupOrder) {
    var groups = {}, order = [];
    devs.forEach(function (d) {
      var g = String(d.A.group || "").split(",")[0].trim();
      if (!g && hasScenes(d)) return; // shown as buttons in the scenes row
      var key = g ? "g:" + g : "k:" + (AUTO_SECTION[d.kind] || "more");
      if (!groups[key]) { groups[key] = { key: key, title: g, auto: !g, devs: [] }; order.push(key); }
      groups[key].devs.push(d);
    });
    order.sort(function (a, b) {
      var ga = a.indexOf("g:") === 0, gb = b.indexOf("g:") === 0;
      if (ga && gb) return groupOrder.indexOf(a.slice(2)) - groupOrder.indexOf(b.slice(2));
      if (ga !== gb) return ga ? -1 : 1;
      return SECTION_ORDER.indexOf(a.slice(2)) - SECTION_ORDER.indexOf(b.slice(2));
    });
    return order.map(function (k) {
      var s = groups[k], counts = {};
      s.devs.forEach(function (d) { counts[d.kind] = (counts[d.kind] || 0) + 1; });
      var kinds = Object.keys(counts);
      if (s.auto) {
        s.title = autoTitle(k.slice(2), kinds);
        // an order set with "Arrange" (sortby) wins over the kind
        s.devs.sort(function (a, b) {
          var sa = a.A.sortby ? String(a.A.sortby).toLowerCase() : "\uffff", sb = b.A.sortby ? String(b.A.sortby).toLowerCase() : "\uffff";
          return sa < sb ? -1 : sa > sb ? 1 : KIND_RANK.indexOf(a.kind) - KIND_RANK.indexOf(b.kind);
        });
      }
      s.icon = kinds.length === 1 ? SECTION_ICON[kinds[0]] : SECTION_ICON[s.auto ? k.slice(2) : kinds.sort(function (a, b) { return counts[b] - counts[a]; })[0]] || "box";
      return s;
    });
  }
  var KIND_RANK = ["light", "switch", "thermostat", "blind", "fan", "sensor", "contact", "lock", "presence", "motion", "embed", "media", "generic", "scene", "automation"];
  // in the compact view every kind of device has its own small group
  var ROW_SECTION = { light: "light", "switch": "switch", fan: "climate", thermostat: "climate", blind: "blind", contact: "contact", media: "media",
    sensor: "sensor", lock: "safety", presence: "safety", motion: "safety", generic: "more", scene: "auto", automation: "auto", embed: "embed" };
  var ROW_ORDER = ["light", "climate", "switch", "contact", "blind", "media", "safety", "sensor", "more", "auto", "embed"];
  var ROW_ICON = { light: "lightbulb", climate: "thermometer", "switch": "zap", contact: "door-closed", blind: "blinds", media: "speaker", safety: "shield-check", sensor: "gauge", more: "box", auto: "workflow", embed: "chart-line" };
  function rowKind(d) { return d.kind === "sensor" && (d.R.temperature || d.R.humidity) ? "climate" : ROW_SECTION[d.kind] || "more"; }
  /* attribute column of the FHEMWEB instance: the user ordered the groups of this room */
  function hasColumn(room) {
    var a = String(((S.devices[S.web] || {}).A || {}).column || "");
    return a.split(/\s+/).some(function (p) {
      var i = p.indexOf(":");
      if (i < 1) return false;
      try { return new RegExp("^(?:" + p.slice(0, i).replace(/%20/g, " ") + ")$").test(room); } catch (e) { return false; }
    });
  }
  function rowSections(devs, groupOrder) {
    var groups = {}, list = [];
    devs.forEach(function (d) {
      var g = String(d.A.group || "").split(",")[0].trim();
      if (!g && hasScenes(d)) return;
      // devices without a kind of their own are grouped by TYPE like in FHEMWEB
      var kind = rowKind(d), type = !g && kind === "more" ? d.type : "", key = g ? "g:" + g : "k:" + kind + (type ? ":" + type : "");
      if (!groups[key]) list.push(groups[key] = { key: key, title: g || type || t("rowSections")[kind], auto: !g, kind: g ? "" : kind, devs: [] });
      groups[key].devs.push(d);
    });
    list.forEach(function (s) {
      if (s.kind) {
        // thermostats before the plain sensors
        if (s.kind === "climate" && !s.devs.some(function (d) { return d.A.sortby; })) s.devs = s.devs.filter(function (d) { return d.kind !== "sensor"; }).concat(s.devs.filter(function (d) { return d.kind === "sensor"; }));
      } else {
        var count = {};
        s.devs.forEach(function (d) { var k = rowKind(d); count[k] = (count[k] || 0) + 1; });
        s.kind = Object.keys(count).sort(function (a, b) { return count[b] - count[a]; })[0];
      }
      s.icon = ROW_ICON[s.kind];
    });
    // what is used most comes first in every room, unless the user ordered the groups
    var own = hasColumn(S.room), at = function (s) { var i = groupOrder.indexOf(s.title); return i < 0 ? 999 : i; };
    return list.sort(function (a, b) {
      if (own && a.auto !== b.auto) return a.auto ? 1 : -1;
      if (own && !a.auto) return at(a) - at(b);
      return ROW_ORDER.indexOf(a.kind) - ROW_ORDER.indexOf(b.kind) || at(a) - at(b) || byName(a.title, b.title);
    });
  }
  /* what the group says in one line */
  function sumHtml(devs) {
    var f = factsOf(devs), out = [], of = function (k) { return devs.filter(function (d) { return d.kind === k; }); };
    var sw = of("switch"), blinds = of("blind"), autos = of("automation");
    if (!f.hasPower && f.lights && sw.length) out.push(esc(t("nOfM", { n: f.lightsOn + sw.filter(isOn).length, m: f.lights + sw.length })));
    else if (f.lights) out.push(esc(t("nOfM", { n: f.lightsOn, m: f.lights })));
    if (f.temps.length) out.push(fmtNum1(f.temp) + " °C" + (f.hums.length ? " · " + fmtNum(f.hum, 0) + " %" : ""));
    if (f.hasPower) out.push(fmtNum(f.power, 0) + " W");
    else if (sw.length && !f.lights) out.push(esc(t("nOfM", { n: sw.filter(isOn).length, m: sw.length })));
    if (f.contacts) out.push(f.open.length ? '<em class="bad">' + esc(f.contacts === 1 ? t("open") : t("nOpen", { n: f.open.length })) + "</em>" : '<em class="good">' + esc(f.contacts === 1 ? t("closed") : t("allClosed", { n: f.contacts })) + "</em>");
    if (blinds.length > 1) {
      var up = blinds.filter(function (d) { return blindEnd(d) === "up"; }).length, down = blinds.filter(function (d) { return blindEnd(d) === "down"; }).length;
      out.push(esc(up === blinds.length ? t("allUp", { n: up }) : down === blinds.length ? t("allDown", { n: down }) : t("nUp", { n: up, m: blinds.length })));
    }
    if (autos.length) out.push(esc(t("nActive", { n: autos.filter(function (d) { return d.A.disable !== "1"; }).length })));
    return out.slice(0, 3).join(" · ") || String(devs.length);
  }
  function plain(d) {
    if (d.P || trouble(d)) return false;
    return d.kind === "contact" ? !isOpen(d) : d.kind === "blind" ? blindEnd(d) !== "" : d.kind === "automation" && d.A.disable !== "1";
  }
  /* groups where only the exception matters show the exception */
  function quiet(devs) {
    if (devs.length < 3) return false;
    var k = devs[0].kind;
    if (!/^(contact|blind|automation)$/.test(k) || devs.some(function (d) { return d.kind !== k || d.A.devStateIcon; })) return false;
    return k !== "blind" || sameEnd(devs);
  }
  function sameEnd(devs) { var e = blindEnd(devs[0]); return e !== "" && devs.every(function (d) { return blindEnd(d) === e; }); }
  function sectionHtml(s, view, room, all) {
    var plots = s.devs.some(Plots.is), embeds = plots || s.devs.some(function (d) { return S.embeds[d.name]; }), rows = view === "rows";
    var lights = s.devs.filter(function (d) { return d.kind === "light" && d.sets.off !== undefined; }), blinds = s.devs.filter(function (d) { return d.kind === "blind"; });
    var head = "", body = "", foot = "", shown = s.devs, openKey = room + "|" + s.key;
    if (lights.length > 1 && lights.some(isOn)) head = '<button class="fhth-rowbtn" data-sact="off">' + esc(t("allOffBtn")) + "</button>";
    if (rows && !all && quiet(s.devs)) {
      var rest = s.devs.filter(plain);
      if (rest.length && !S.unfold[openKey]) shown = s.devs.filter(function (d) { return rest.indexOf(d) < 0; });
      if (rest.length) foot = '<button class="fhth-rest" data-sact="fold" data-fold="' + esc(openKey) + '" aria-expanded="' + (S.unfold[openKey] ? "true" : "false") + '"><span>' +
        esc(S.unfold[openKey] ? t("showLess") : shown.length ? t("restMore", { n: rest.length }) : t("restAll", { n: rest.length })) + "</span>" + ic(S.unfold[openKey] ? "chevron-up" : "chevron-down", "sm") + "</button>";
    }
    if (rows && blinds.length > 1) {
      var c = blindCmds(blinds[0]);
      if (blinds.every(function (d) { return d.sets[c.up] !== undefined && d.sets[c.down] !== undefined; }))
        body = '<div class="fhth-row all"><span class="n">' + esc(t("allTogether")) + '</span><span class="c">' + segHtml(c, "data-sall", t("allTogether")) + "</span></div>";
    }
    if (plots) body += Plots.bar();
    body += '<div class="fhth-grid">' + shown.map(function (d) {
      if (Plots.is(d)) return Plots.card(d, true);
      if (S.embeds[d.name]) return '<div data-keep="1" data-dev="' + esc(d.name) + '" data-embed="1"></div>';
      return rows ? rowHtml(d) : cardHtml(d);
    }).join("") + "</div>";
    return '<section class="fhth-section' + (embeds ? " wide" : "") + '" data-key="' + esc(s.key) + '" data-title="' + esc(s.title) + '" data-auto="' + (s.auto ? "1" : "") + '"><div class="fhth-sechead"><span class="fhth-grip">' + ic("grip-vertical", "sm") + "</span>" + ic(s.icon) +
      "<h2>" + esc(s.title) + '</h2><span class="sum">' + sumHtml(s.devs) + '</span>' + head + '<span class="fhth-zoomslot" data-keep="1"></span></div>' + body + foot + "</section>";
  }
  function viewMode() { try { return localStorage.getItem("fhthRoomView") === "cards" ? "cards" : "rows"; } catch (e) { return "rows"; } }
  function setViewMode(v) { try { localStorage.setItem("fhthRoomView", v); } catch (e) { /* private mode */ } }
  function roomTools() {
    var v = viewMode();
    return '<span class="fhth-segm">' + [["rows", "viewRows"], ["cards", "viewCards"]].map(function (x) { return '<button class="' + (v === x[0] ? "on" : "") + '" data-ract="view" data-view="' + x[0] + '">' + esc(t(x[1])) + "</button>"; }).join("") +
      '</span><button class="fhth-iconbtn" data-ract="arrange" title="' + esc(t("arrange")) + '" aria-label="' + esc(t("arrange")) + '">' + ic("pencil", "sm") + "</button>";
  }
  function roomChips(room) {
    return '<div class="fhth-roomscroll">' + homeRooms().map(function (r) {
      return '<a class="fhth-chip' + (r.name === room ? " active" : "") + '" href="' + esc(roomUrl(r.name)) + '">' + ic(roomIcon(r.name), "sm") + " " + esc(r.label) + "</a>";
    }).join("") + "</div>";
  }
  function renderRoom(content) {
    var room = S.room, visit = S.visit;
    var label = (S.rooms.filter(function (r) { return r.name === room; })[0] || {}).label || room;
    var rows = content ? classicRows(content) : {}, flag = roomFlag(room);
    var pageEnd = content ? pageEndParts(content) : { parts: {}, order: [], zoom: null };
    var names, groupOrder;
    if (content) {
      groupOrder = qa(".devType", content).map(function (d) { return linkText(d); });
      names = Object.keys(rows).concat(pageEnd.order.filter(function (n) { return !rows[n]; }));
    } else {
      groupOrder = flag.groups || [];
      var skip = flag.skip || [];
      names = (S.byRoom[room] || []).filter(function (n) { return skip.indexOf(n) < 0; });
    }
    // devices FHEMWEB lists but the memory does not know yet
    if (names.some(function (n) { return !S.devices[n]; }) && !renderRoom.waited) {
      renderRoom.waited = true;
      House.load().catch(function () { return null; }).then(function () { if (S.visit === visit) renderRoom(content); renderRoom.waited = false; });
      return;
    }
    var box = mount({ crumbs: crumbs({ icon: "house", items: ['<a href="' + esc(fhemUrl("#fresh-start")) + '">' + esc(t("rooms")) + "</a>", esc(label)] }), phoneTitle: label, title: label,
      phoneExtra: Net.html() + '<span class="sp"></span><button class="fhth-iconbtn" data-act="roommenu" aria-label="' + esc(t("more")) + '">' + ic("ellipsis") + "</button>", beforeContent: roomChips(room) });
    box.innerHTML = '<div class="fhth-pagehead room"><h1>' + esc(label) + "</h1>" + Net.html() + '<div class="sp"></div><div class="fhth-headtools"></div></div><div class="fhth-scenes-slot"></div><div class="fhth-sections"></div>';
    var devs = names.map(function (n) { return S.devices[n]; }).filter(Boolean);
    if (!devs.length) {
      q(".fhth-sections", box).innerHTML = '<div class="fhth-card fhth-classic fhth-empty">' + esc(t("none")) + "</div>";
      if (content && content.textContent.trim()) { var c = q(".fhth-classic", box); c.classList.remove("fhth-empty"); c.textContent = ""; c.appendChild(content); }
      return;
    }
    S.embeds = {};
    devs.forEach(function (d) {
      if (!Plots.is(d) && (pageEnd.parts[d.name] || content && needsEmbed(d, rows[d.name]))) S.embeds[d.name] = 1;
      else if (rows[d.name]) keepDsi(d, rows[d.name].querySelector("td[informId]"));
    });
    if (content) learnRoom(room, names, groupOrder, Object.keys(S.embeds).length > 0);
    var secBox = q(".fhth-sections", box), slot = q(".fhth-scenes-slot", box);
    var htmlNow = function () {
      var view = viewMode();
      return (view === "rows" ? rowSections(devs, groupOrder) : sectionsOf(devs, groupOrder)).map(function (s) { return sectionHtml(s, view, room, box.classList.contains("arranging")); }).join("");
    };
    var draw = function () {
      secBox.classList.toggle("fhth-rows", viewMode() === "rows");
      redrawInto(slot, scenesRow(devs));
      redrawInto(secBox, htmlNow());
      Plots.mount(secBox);
    };
    secBox.classList.toggle("fhth-rows", viewMode() === "rows");
    slot.innerHTML = scenesRow(devs);
    secBox.innerHTML = htmlNow();
    devs.forEach(function (d) {
      if (!S.embeds[d.name]) return;
      var at = qa("[data-embed]", secBox).filter(function (n) { return n.getAttribute("data-dev") === d.name; })[0], node = pageEnd.parts[d.name];
      if (!at) return;
      if (!node) {
        var tr = rows[d.name], cell = tr && (tr.querySelector("td[informId]") || tr.cells[1]);
        node = cell ? el("div") : null;
        // plots and other page modules fill the whole row (one cell with colspan)
        var tds = cell ? qa(":scope > td", tr) : [];
        (tds.length === 1 ? tds : tds.slice(1)).forEach(function (td) { while (td.firstChild) node.appendChild(td.firstChild); });
      } else if (pageEnd.zoom) { pageEnd.zoom.classList.add("fhth-zoom"); q(".fhth-zoomslot", at.closest(".fhth-section")).appendChild(pageEnd.zoom); pageEnd.zoom = null; }
      var card = embedCard(d, node);
      card.setAttribute("data-keep", "1");
      card.setAttribute("data-embed", "1");
      at.replaceWith(card);
    });
    placeDsi(secBox);
    Plots.mount(secBox);
    bindCards(secBox);
    var ask = devs.filter(function (d) { return webItems(d).some(function (w) { return (w.kind === "select" || w.kind === "slider") && d.R[w.word] === undefined; }); }).map(function (d) { return d.name; });
    if (ask.length) loadDevices(ask.join(",")).then(function () { if (S.visit === visit && !box.classList.contains("arranging")) draw(); }, function () { return null; });
    var mine = {};
    devs.forEach(function (d) { mine[d.name] = 1; });
    S.listeners.push(function (touched) {
      if (!box.classList.contains("arranging") && Object.keys(touched).some(function (n) { return mine[n]; })) draw();
    });
    var byName = {};
    devs.forEach(function (d) { byName[d.name] = d; });
    arrangeRoom(box, secBox, room, byName, draw);
    box.addEventListener("click", function (e) {
      if (box.classList.contains("arranging")) return;
      var sc = e.target.closest("[data-scene]"), b = e.target.closest("[data-sact], [data-sall]");
      if (sc) {
        var sd = S.devices[sc.getAttribute("data-scene")];
        if (sd) doSet(sd, "scene " + sc.getAttribute("data-value"));
      }
      if (!b) return;
      var sec = b.closest(".fhth-section"), key = sec.getAttribute("data-key"), title = sec.getAttribute("data-title");
      var s = (viewMode() === "rows" ? rowSections(devs, groupOrder) : sectionsOf(devs, groupOrder)).filter(function (x) { return x.key === key; })[0];
      if (!s) return;
      if (b.getAttribute("data-sact") === "fold") { var k = b.getAttribute("data-fold"); S.unfold[k] = !S.unfold[k]; draw(); }
      else if (b.getAttribute("data-sact") === "off") doSetAll(s.devs.filter(function (d) { return d.kind === "light" && isOn(d) && d.sets.off !== undefined; }), "off", label + " · " + t("lightsOff"));
      else if (b.getAttribute("data-sall")) doSetAll(s.devs.filter(function (d) { return d.kind === "blind"; }), b.getAttribute("data-sall"), label + " · " + title + " " + b.getAttribute("title").toLowerCase());
    });
    if (content) {
      // keep the classic content (widgets of embedded devices, informIds)
      content.classList.add("fhth-keep-hidden");
      app.appendChild(content);
      return;
    }
    // unknown to this browser: look what FHEMWEB itself shows here
    if (flag.sign === roomSign(room) && !devs.some(function (d) { return d.A.devStateIcon && !DSI[d.name]; })) return;
    classicPage("?room=" + encodeURIComponent(room)).then(function (page) {
      if (!page) return;
      var r = classicRows(page), ends = pageEndParts(page), list = Object.keys(r).concat(ends.order), order = qa(".devType", page).map(function (d) { return linkText(d); });
      var own = ends.order.some(function (n) { return !Plots.is(S.devices[n]); }) || Object.keys(r).some(function (n) { return S.devices[n] && needsEmbed(S.devices[n], r[n]); });
      learnRoom(room, list, order, own);
      Object.keys(r).forEach(function (n) { var td = r[n].querySelector("td[informId]"); if (S.devices[n] && td && !DSI[n]) keepDsi(S.devices[n], document.importNode(td, true)); });
      if (S.visit !== visit) return;
      if (own) { House.store(); location.reload(); return; }
      if (order.join("|") !== groupOrder.join("|") || list.length !== names.length) { show(window.scrollY); return; }
      draw();
    });
  }
  function learnRoom(room, names, groups, embed) {
    S.flags["r:" + room] = { sign: roomSign(room), groups: groups, embed: embed, skip: (S.byRoom[room] || []).filter(function (n) { return names.indexOf(n) < 0; }) };
    House.save();
  }

  /* ---------- arrange a room ----------
     Drag cards inside and between sections and drag whole sections, all in
     Fresh UI. Stored the FHEM way, so the classic view shows the same order:
     sortby of the devices, group when a card moves to another section and the
     FHEMWEB attribute column (Room:group1,group2,...) for the section order. */
  function columnEsc(v) { return String(v).replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/ /g, "%20"); }
  function fhemArg(v) { return String(v).replace(/;/g, ";;"); }
  function arrangeRoom(box, secBox, room, byName, draw) {
    var before = null, dragging = null, dragKind = "", startX = 0, startY = 0, moved = false;
    var tools = q(".fhth-headtools", box);
    var snapshot = function () {
      return qa(".fhth-section", secBox).map(function (sec) {
        return { key: sec.getAttribute("data-key"), title: sec.getAttribute("data-title"), auto: !!sec.getAttribute("data-auto"),
          devs: qa(".fhth-grid > [data-dev]", sec).map(function (c) { return c.getAttribute("data-dev"); }) };
      });
    };
    var drawTools = function () {
      tools.innerHTML = box.classList.contains("arranging")
        ? '<span class="fhth-arrhint">' + esc(t("arrangeHint")) + '</span><button class="fhth-btn sm" data-ract="newsec">' + ic("plus", "sm") + " " + esc(t("newSection")) +
          '</button><button class="fhth-btn sm" data-ract="cancel">' + esc(t("cancel")) + '</button><button class="fhth-btn sm primary" data-ract="done">' + ic("check", "sm") + " " + esc(t("arrangeDone")) + "</button>"
        : roomTools();
    };
    drawTools();
    var setMode = function (on) {
      box.classList.toggle("arranging", on);
      draw(); // folded groups show all devices while arranging
      qa(".fhth-grid", secBox).forEach(function (g) { g.setAttribute("data-drop", t("dropHere")); });
      if (on) before = snapshot();
      drawTools();
    };
    var addSection = function (title) {
      var sec = el("section", { "class": "fhth-section", "data-key": "g:" + title, "data-title": title, "data-auto": "" },
        '<div class="fhth-sechead"><span class="fhth-grip">' + ic("grip-vertical", "sm") + "</span>" + ic("box", "sm") + "<h2>" + esc(title) + '</h2><span class="sum">0</span></div><div class="fhth-grid" data-drop="' + esc(t("dropHere")) + '"></div>');
      secBox.insertBefore(sec, secBox.firstChild);
    };
    var save = function () {
      var after = snapshot().filter(function (s) { return s.devs.length; });
      var was = {}, wasOrder = {};
      before.forEach(function (s) { wasOrder[s.key] = s.devs.join(","); s.devs.forEach(function (d) { was[d] = s.key; }); });
      var keysBefore = before.filter(function (s) { return s.devs.length; }).map(function (s) { return s.key; }).join("|");
      var orderChanged = after.map(function (s) { return s.key; }).join("|") !== keysBefore;
      var cmds = [];
      after.forEach(function (s) {
        var movedIn = s.devs.some(function (d) { return was[d] !== s.key; });
        var materialize = !s.auto || orderChanged || movedIn;
        if (materialize) s.devs.forEach(function (d) {
          var groups = String((byName[d] && byName[d].A.group) || "").split(",").map(function (g) { return g.trim(); }).filter(Boolean);
          if (groups[0] === s.title) return;
          var rest = groups.filter(function (g) { return g !== s.title; });
          if (was[d] && was[d].indexOf("g:") === 0) rest = rest.filter(function (g) { return g !== was[d].slice(2); });
          cmds.push("attr " + d + " group " + fhemArg([s.title].concat(rest).join(",")));
        });
        if (movedIn || wasOrder[s.key] !== s.devs.join(",")) s.devs.forEach(function (d, i) { cmds.push("attr " + d + " sortby " + String((i + 1) * 10).padStart(3, "0")); });
      });
      var column = Promise.resolve();
      var titles = after.map(function (s) { return s.title; });
      if (orderChanged && titles.every(function (x) { return !/[,|:]/.test(x); })) {
        column = jsonlist(S.web + " column").then(function (res) {
          var old = String((((res[0] || {}).Attributes) || {}).column || "");
          var mine = columnEsc(room) + ":" + titles.map(columnEsc).join(",");
          var parts = old.split(/\s+/).filter(Boolean).filter(function (p) {
            var r = p.split(":")[0].replace(/%20/g, " ");
            try { return !new RegExp("^" + r + "$").test(room); } catch (e) { return true; }
          });
          cmds.push("attr " + S.web + " column " + fhemArg(parts.concat([mine]).join(" ")));
        });
      }
      return column.then(function () {
        if (!cmds.length) { toast(t("arrangeNothing")); setMode(false); return; }
        return cmds.reduce(function (p, c) { return p.then(function () { return run(c, true); }); }, Promise.resolve()).then(function () {
          toast(t("arrangeSaved"));
          delete S.flags["r:" + room];
          House.load().catch(function () { return null; }).then(function () { House.store(); location.reload(); });
        });
      });
    };
    tools.addEventListener("click", function (e) {
      var b = e.target.closest("[data-ract]");
      if (!b) return;
      var act = b.getAttribute("data-ract");
      if (act === "arrange") setMode(true);
      else if (act === "view") { setViewMode(b.getAttribute("data-view")); show(0); }
      else if (act === "cancel") location.reload();
      else if (act === "done") save();
      else if (act === "newsec") formDialog(t("newSection"), [{ name: "title", label: t("newSectionName"), value: "" }], t("ok"), function (v) {
        var title = String(v.title || "").trim();
        if (title) addSection(title);
      });
    });
    S.arrange = function () { setMode(true); };
    // clicks on cards don't switch anything while arranging
    secBox.addEventListener("click", function (e) { if (box.classList.contains("arranging")) { e.preventDefault(); e.stopPropagation(); } }, true);
    // pointer events: mouse, pen and finger alike
    secBox.addEventListener("pointerdown", function (e) {
      if (!box.classList.contains("arranging") || e.button > 0) return;
      var grip = e.target.closest(".fhth-sechead");
      var card = e.target.closest(".fhth-grid > [data-dev]");
      dragging = grip ? grip.closest(".fhth-section") : card;
      if (!dragging) return;
      dragKind = grip ? "section" : "card";
      startX = e.clientX; startY = e.clientY; moved = false;
      e.preventDefault();
      try { secBox.setPointerCapture(e.pointerId); } catch (x) { /* old browsers */ }
    });
    secBox.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      if (!moved && Math.abs(e.clientX - startX) + Math.abs(e.clientY - startY) < 6) return;
      moved = true;
      dragging.classList.add("dragging");
      var over = document.elementFromPoint(e.clientX, e.clientY);
      if (!over) return;
      if (dragKind === "card") {
        var target = over.closest(".fhth-grid > [data-dev]");
        var grid = over.closest(".fhth-grid") || (over.closest(".fhth-section") && q(".fhth-grid", over.closest(".fhth-section")));
        if (target && target !== dragging) {
          var r = target.getBoundingClientRect();
          var after = e.clientY > r.bottom - 4 || (e.clientY > r.top && e.clientX > r.left + r.width / 2);
          target.parentNode.insertBefore(dragging, after ? target.nextSibling : target);
        } else if (grid && !target && grid !== dragging.parentNode) grid.appendChild(dragging);
      } else {
        var sec = over.closest(".fhth-section");
        if (sec && sec !== dragging) {
          var rs = sec.getBoundingClientRect();
          secBox.insertBefore(dragging, e.clientY > rs.top + rs.height / 2 ? sec.nextSibling : sec);
        }
      }
      if (e.clientY < 60) window.scrollBy(0, -12); else if (e.clientY > window.innerHeight - 60) window.scrollBy(0, 12);
    });
    var end = function () {
      if (!dragging) return;
      dragging.classList.remove("dragging");
      dragging = null;
      qa(".fhth-section", secBox).forEach(function (sec) { var n = q(".fhth-sechead .sum", sec); if (n) n.textContent = qa(".fhth-grid > [data-dev]", sec).length; });
    };
    secBox.addEventListener("pointerup", end);
    secBox.addEventListener("pointercancel", end);
  }

  /* ---------- device page ---------- */
  // FHEMWEB writes the FW_detailFn output into the second row of the first
  // table, before the set/get selects and the Internals/Readings tables. The
  // output can hold tables of its own (e.g. the plot editor of an SVG), so
  // the end is the first direct child FHEMWEB made itself.
  function detailModuleContent(content) {
    var tbl = content && q(":scope > table", content);
    if (!tbl || tbl.rows.length < 2 || !tbl.rows[1].cells[0]) return null;
    var td = tbl.rows[1].cells[0];
    var fhemwebPart = function (n) {
      return n.nodeType === 1 && (n.classList.contains("makeSelect") ||
        (n.classList.contains("makeTable") && /\b(internals|readings|attributes|probably associated with)\b/i.test(n.className + " " + ((q(".mkTitle", n) || {}).textContent || ""))));
    };
    var nodes = [], node = td.firstChild;
    while (node && !fhemwebPart(node)) {
      nodes.push(node);
      node = node.nextSibling;
    }
    var blank = function (n) { return n.nodeType === 1 ? n.tagName === "BR" : !n.textContent.trim(); };
    while (nodes.length && blank(nodes[nodes.length - 1])) nodes.pop();
    var meaningful = nodes.some(function (n) { return n.nodeType === 1 ? !/^(BR|SCRIPT|STYLE)$/.test(n.tagName) : n.textContent.trim(); });
    if (!meaningful) return null;
    var box = el("div");
    nodes.forEach(function (n) { box.appendChild(n); });
    // the plot editor of an SVG is long, the plot comes first
    var editor = q("form#pedit", box);
    if (editor) {
      var fold = el("details", { "class": "fhth-fold" }, "<summary>" + esc(linkText(q(".makeTable > span", editor) || el("span", {}, "Plot Editor")) || "Plot Editor") + "</summary>");
      editor.parentNode.insertBefore(fold, editor);
      fold.appendChild(editor);
    }
    return box;
  }
  function connectivity(dev) {
    var v = rv(dev, ["connection", "availability", "presence", "alive", "network", "Connection", "online"]);
    if (v === undefined) return "";
    if (!/^(disconnected|offline|dead|absent|unreachable|false|0|closed|error|failed)$/i.test(v)) return "";
    return '<span class="fhth-pill err">' + ic("wifi-off", "sm") + " " + esc(t("disconnectedPill")) + "</span>";
  }
  function usesOf(name) {
    return jsonlist("DEF=.*" + regexEscape(name) + ".* TYPE alias DEF").then(function (res) {
      return res.filter(function (r) { return r.Name !== name; });
    });
  }
  function useKind(type) {
    if (AUTO_TYPES[type]) return ["workflow", t("automations").replace(/en$/, "")];
    if (type === "LightScene") return ["sparkles", LANG === "DE" ? "Szene" : "Scene"];
    if (type === "FileLog" || type === "DbLog") return ["file-text", "Log"];
    if (type === "SVG") return ["chart-line", LANG === "DE" ? "Diagramm" : "Chart"];
    if (type === "structure") return ["layers", LANG === "DE" ? "Gruppe" : "Group"];
    return ["box", type];
  }
  /* switch, sliders and the commands of webCmd */
  function panelParts(dev) {
    var setNames = Object.keys(dev.sets);
    var web = webItems(dev);
    var items = "", first = web.filter(function (w) { return w.kind === "slider"; }).map(function (w) { return w.word; });
    if (dev.sets.on !== undefined && dev.sets.off !== undefined)
      items += '<div class="fhth-ctl"><div class="fhth-lbl">' + esc(t("on")) + " / " + esc(t("off")) + '</div><button class="fhth-toggle' + (isOn(dev) ? " on" : "") + '" data-dact="toggle"></button></div>';
    var sliders = setNames.filter(function (s) { return /^(slider|knob)/.test(dev.sets[s]) || (/colorpicker,CT/.test(dev.sets[s])); }).filter(function (s) { return first.indexOf(s) < 0; });
    sliders = first.concat(sliders).slice(0, 4);
    sliders.forEach(function (s) {
      var ct = /colorpicker,CT/.test(dev.sets[s]);
      var rg = ct ? (function () { var m = dev.sets[s].match(/CT,(\d+),(\d+),(\d+)/); return m ? { min: +m[1], step: +m[2], max: +m[3] } : { min: 153, step: 1, max: 500 }; })() : range(dev.sets[s]);
      var val = num(rv(dev, [s]));
      var shown = isNaN(val) ? "–" : (ct && val > 0 && val < 1000 ? fmtNum(Math.round(1e6 / val / 100) * 100, 0) + " K" : fmtNum(val, 1) + (/pct|brightness|dim|position|volume|level/.test(s) ? " %" : /temp/.test(s) ? " °C" : ""));
      var p = isNaN(val) ? 0 : (val - rg.min) / (rg.max - rg.min) * 100;
      items += '<div class="fhth-ctl stack"><div class="fhth-ctlhead"><div class="fhth-lbl">' + esc(sliderLabel(s)) + "</div><b>" + esc(shown) + '</b></div><input type="range" class="fhth-range' + (ct ? " ct" : /temp/.test(s) ? " acc" : "") +
        '" data-dact="slide" data-set="' + esc(s) + '" min="' + rg.min + '" max="' + rg.max + '" step="' + rg.step + '" value="' + (isNaN(val) ? rg.min : val) + '" style="--p:' + p + '%"></div>';
    });
    var both = dev.sets.on !== undefined && dev.sets.off !== undefined;
    var quick = web.filter(function (w) { return w.kind !== "slider" && !(both && /^(on|off|toggle)$/.test(w.cmd)); });
    var quickHtml = quick.length ? '<div class="fhth-quick">' + quick.map(function (w) { return webHtml(dev, w, 'data-dact="quick" data-cmd'); }).join("") + "</div>" : "";
    var dsi = dsiHtml(dev);
    if (dsi) quickHtml = '<div class="fhth-quick"><span class="fhth-lbl">' + esc(t("stateIcons")) + "</span>" + dsi + "</div>" + quickHtml;
    return { items: items, quick: quickHtml };
  }
  function renderDevice(content) {
    var name = S.detail;
    var modContent = detailModuleContent(content);
    var dsiCell = content && q("#ddtable td[informId]", content), visit = S.visit;
    var gone = function () {
      if (content && content.textContent.trim()) { renderClassic(content); return; }
      toast(t("gone", { d: name }), true);
      go(fhemUrl("#fresh-start"), true);
    };
    // known devices are drawn from memory, the details follow
    var refresh = S.devices[name] ? drawDevice(S.devices[name]) : null;
    loadDevices(name).then(function (list) {
      if (S.visit !== visit) return;
      var dev = list[0];
      if (!dev) { gone(); return; }
      if (content) { S.flags[typeKey(dev)] = modContent ? "own" : "plain"; House.save(); }
      if (refresh) refresh(); else refresh = drawDevice(dev);
      if (content) return;
      // does the module of this device show something of its own here?
      classicPage("?detail=" + encodeURIComponent(name)).then(function (page) {
        if (!page) return;
        var own = !!detailModuleContent(page), cell = q("#ddtable td[informId]", page);
        S.flags[typeKey(dev)] = own ? "own" : "plain";
        if (S.visit !== visit) return;
        if (own) { House.store(); location.reload(); return; }
        if (cell && dev.A.devStateIcon && !DSI[name]) { keepDsi(dev, document.importNode(cell, true)); refresh(true); }
      });
    }, function () { if (!refresh && S.visit === visit) gone(); });
    function drawDevice(dev) {
      var uses = [];
      if (dsiCell) keepDsi(dev, dsiCell);
      var rooms = String(dev.A.room || "").split(",").filter(Boolean);
      var mainRoom = rooms.filter(function (r) { return !isTechnical(r); })[0] || rooms[0];
      if (S.home && rooms.map(function (r) { return r.trim(); }).indexOf(S.home) >= 0) mainRoom = S.home;
      S.home = mainRoom || "";
      var box = mount({ title: dev.alias, crumbs: crumbs({ icon: "house", items: ["<span>" + esc(t("rooms")) + "</span>"].concat(mainRoom ? [crumbRoom(mainRoom)] : []).concat([esc(dev.alias)]) }),
        phoneTitle: "", phoneExtra: '<a class="fhth-iconbtn" aria-label="' + esc(t("rooms")) + '" href="' + esc(mainRoom ? fhemUrl("?room=" + encodeURIComponent(mainRoom)) : fhemUrl("#fresh-start")) + '" style="order:-1">' + ic("chevron-left", "sm") + "</a>" + Net.html() + '<span class="sp"></span><button class="fhth-iconbtn" data-dact="fav">' + ic("star") + '</button><button class="fhth-iconbtn" data-dact="menu">' + ic("ellipsis") + "</button>" });
      var fav = function () { return S.favorites.indexOf(name) >= 0; };
      var open = { values: true }, attrEdit = null, devEvents = [];
      try { open = JSON.parse(localStorage.getItem("fhthDevOpen") || "null") || open; } catch (e) { /* defaults */ }
      function headHtml() {
        var on = isOn(dev);
        var cls = (dev.kind === "light" || dev.kind === "switch" || dev.kind === "media") && on ? " on" : dev.kind === "thermostat" ? " heat" : dev.kind === "contact" && !isOpen(dev) ? " okc" : "";
        var st = stateText(dev);
        var d = dimSet(dev);
        if ((dev.kind === "light" || dev.kind === "switch")) st = on ? t("on") + (d && !isNaN(num(rv(dev, [d]))) ? " · " + dimText(dev) : "") : t("off");
        var phase = phaseOf(dev), bad = trouble(dev);
        if (phase === "late" || phase === "err") st = dev.P.text;
        return '<div class="fhth-bigic' + cls + '">' + ic(iconOf(dev), "xl") + '</div><div style="min-width:0"><h1>' + esc(dev.alias) + '</h1><div class="meta">' + (Plots.is(dev) ? "" : '<span class="fhth-pill state ' + (phase === "err" ? "err" : phase === "late" ? "warn" : on ? "on" : "") + (phase ? " p-" + phase : "") + '">' + (phase === "done" ? ic("check", "sm") : phase === "late" ? ic("clock", "sm") : "") + esc(st.slice(0, 40)) + "</span>") + (bad ? '<span class="fhth-pill warn">' + ic("triangle-alert", "sm") + " " + esc(bad) + "</span>" : "") + connectivity(dev) +
          '</div><div class="facts">' + [dev.alias !== dev.name ? '<span class="mono">' + esc(dev.name) + "</span>" : "", "<span>" + esc(dev.fhempy ? "fhempy " + dev.fhempy : dev.type) + "</span>"].concat(rooms.map(function (r) {
            return '<a href="' + esc(fhemUrl("?room=" + encodeURIComponent(r))) + '">' + esc(r) + "</a>"; })).filter(Boolean).join("<i>·</i>") + "</div></div>" +
          '<div class="actions"><span class="desk">' + Net.html() + '</span><button class="fhth-iconbtn' + (fav() ? " on" : "") + '" data-dact="fav" title="' + esc(t("favorite")) + '" aria-label="' + esc(t("favorite")) + '">' + ic("star", "sm") + '</button><button class="fhth-iconbtn" data-dact="menu" aria-label="' + esc(t("more")) + '">' + ic("ellipsis", "sm") + "</button></div>";
      }
      var cmdOpen = false, setNames = Object.keys(dev.sets);
      var selected = dimSet(dev) || setNames.filter(function (s) { return dev.sets[s] !== "noArg"; })[0] || setNames[0];
      // one compact card above the sections: switch, sliders, the quick commands of
      // webCmd and one command line with all set commands in a list
      function controlHtml() {
        setNames = Object.keys(dev.sets);
        if (!selected || dev.sets[selected] === undefined) selected = dimSet(dev) || setNames.filter(function (s) { return dev.sets[s] !== "noArg"; })[0] || setNames[0];
        var parts = panelParts(dev), items = parts.items, quickHtml = parts.quick;
        if (!setNames.length && !items && !quickHtml) return "";
        var any = items || quickHtml, all = setNames.length > 0 ? '<button class="fhth-allcmds' + (cmdOpen ? " open" : "") + '" data-dact="allcmds" aria-expanded="' + cmdOpen + '">' + esc(t("allCmds")) + ' <em>' + setNames.length + "</em>" + ic(cmdOpen ? "chevron-up" : "chevron-down", "sm") + "</button>" + (cmdOpen ? cmdFormHtml() : "") : "";
        return '<section class="fhth-g fhth-control"><header>' + ic("sliders-horizontal") + "<h2>" + esc(t("control")) + "</h2></header>" +
          (any ? '<div class="body">' + (items ? '<div class="fhth-ctlgrid">' + items + "</div>" : "") + quickHtml + "</div>" : "") + all + "</section>";
      }
      function argNeeded(w) { var o = String(dev.sets[w] || ""); return o !== "noArg" && o !== ""; }
      function cmdFormHtml() {
        var opts = String(dev.sets[selected] || "");
        var field;
        var list = opts.replace(/^(select|multiple|multiple-strict|uzsuToggle|uzsuSelect|selectnumbers),?/, "");
        if (opts === "noArg") field = "";
        else if (/^(slider|knob|colorpicker|time|textField)/.test(opts) || !opts) field = '<input class="val" data-dact="val" placeholder="' + esc(t("value")) + '" value="' + esc(rv(dev, [selected]) !== undefined ? num(rv(dev, [selected])) || rv(dev, [selected]) : "") + '">';
        else field = '<select class="val" data-dact="val">' + list.split(",").map(function (o) { return '<option value="' + esc(o) + '">' + esc(o) + "</option>"; }).join("") + "</select>";
        return '<div class="fhth-cmdform"><span class="mono">set ' + esc(dev.name) + '</span><select class="cmd" data-dact="pickset" title="' + esc(t("command")) + '">' +
          setNames.slice().sort(byName).map(function (s) { return '<option value="' + esc(s) + '"' + (s === selected ? " selected" : "") + ">" + esc(s) + "</option>"; }).join("") + "</select>" +
          field + '<div class="sp"></div><button class="fhth-btn sm primary" data-dact="run">' + ic("play", "sm") + " " + esc(t("run")) + "</button></div>";
      }
      function usesHtml() {
        var items = uses.map(function (u) {
          var k = useKind((u.Internals || {}).TYPE);
          var def = String((u.Internals || {}).DEF || "").replace(/\s+/g, " ");
          return '<a class="fhth-ctlrow" href="' + esc(fhemUrl("?detail=" + encodeURIComponent(u.Name))) + '"><span class="ic">' + ic(k[0], "sm") + '</span><div class="fhth-lbl" style="min-width:0">' + esc((u.Attributes || {}).alias || u.Name) +
            '<small style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(k[1]) + " · " + esc(def.slice(0, 60)) + '</small></div><span class="sp"></span><span class="faint">' + ic("chevron-right", "sm") + "</span></a>";
        });
        if (fav()) items.push('<a class="fhth-ctlrow" href="' + esc(fhemUrl("#fresh-favorites")) + '"><span class="ic">' + ic("star", "sm") + '</span><div class="fhth-lbl">' + esc(t("favorites")) + "<small>" + esc(t("start")) + '</small></div><span class="sp"></span><span class="faint">' + ic("chevron-right", "sm") + "</span></a>");
        if (!items.length) return "";
        return '<section class="fhth-g fhth-uses"><header>' + ic("workflow") + "<h2>" + esc(t("usedIn")) + '</h2><span class="sum">' + items.length + "</span></header>" + items.join("") + "</section>";
      }
      var fileLog = null;
      var historyLines = null;
      function todayHtml() {
        if (!fileLog || !historyLines) return "";
        var stateLines = historyLines.map(function (l) { var m = l.match(/^(\S+)_(\d\d):(\d\d)\S*\s+\S+\s+(.*)$/); return m ? { h: +m[2] + m[3] / 60, ev: m[4] } : null; }).filter(Boolean);
        if (!stateLines.length) return "";
        var onOff = stateLines.filter(function (l) { return /^(on|off)$/i.test(l.ev) || /^state: (on|off)/i.test(l.ev); });
        var bars = [], onHours = 0;
        if (onOff.length) {
          var nowH = new Date().getHours() + new Date().getMinutes() / 60;
          for (var b = 0; b < 48; b++) {
            var at = b / 2;
            if (at > nowH) { bars.push('<i class="off"></i>'); continue; }
            var last = null;
            onOff.forEach(function (l) { if (l.h <= at + 0.5) last = /on/i.test(l.ev); });
            if (last) onHours += 0.5;
            bars.push('<i class="' + (last ? "" : "off") + '" style="height:' + (last ? 100 : 40) + '%"></i>');
          }
        }
        return '<section class="fhth-g"><header>' + ic("history") + "<h2>" + esc(t("today")) + '</h2></header><div class="body">' +
          (bars.length ? '<div class="fhth-hist">' + bars.join("") + '</div><div style="display:flex;justify-content:space-between;font-size:11px;color:var(--faint);margin-top:6px"><span>00:00</span><span>12:00</span><span>24:00</span></div>' +
            '<div style="margin-top:12px;font-size:13px" class="muted">' + esc(t("onFor", { t: fmtNum(onHours, 1) + " h" })) + " · " + stateLines.length + " " + esc(t("eventsTab")) + "</div>"
            : '<div class="muted" style="font-size:13px">' + stateLines.length + " " + esc(t("eventsTab")) + " · " + esc(stateLines[stateLines.length - 1].ev) + "</div>") + "</div></section>";
      }
      // sortable by name, value or time of the last change (newest first)
      var rsort = "name", rdir = 1;
      try { var saved = JSON.parse(localStorage.getItem("fhthReadingSort") || "null"); if (saved && /^(name|value|changed)$/.test(saved.c)) { rsort = saved.c; rdir = saved.d === -1 ? -1 : 1; } } catch (e) { /* defaults */ }
      // every row is one line, a long value is cut and opens with a click
      var opened = {};
      function openAttrs(key, cls) { return 'class="' + (cls ? cls + " " : "") + "line" + (opened[key] ? " open" : "") + '" data-dact="open" data-k="' + esc(key) + '"'; }
      function readingsTable(filter) {
        var keys = Object.keys(dev.R).filter(function (k) { return k.charAt(0) !== "." && (!filter || k.toLowerCase().indexOf(filter) >= 0 || String(dev.R[k].v).toLowerCase().indexOf(filter) >= 0); });
        keys.sort(function (a, b) {
          var r;
          if (rsort === "changed") r = String(dev.R[a].t || "").localeCompare(String(dev.R[b].t || ""));
          else if (rsort === "value") r = String(dev.R[a].v).localeCompare(String(dev.R[b].v), undefined, { numeric: true, sensitivity: "base" });
          else r = 0;
          return (r || byName(a, b)) * rdir;
        });
        if (!keys.length) return '<div class="fhth-empty">–</div>';
        var head = function (col, label, cls) {
          var on = rsort === col;
          return '<th class="sortable' + (cls ? " " + cls : "") + (on ? " on" : "") + '" data-dact="rsort" data-col="' + col + '" title="' + esc(t("sortBy", { c: label })) + '">' + esc(label) +
            (on ? ic(rdir === 1 ? "chevron-up" : "chevron-down", "sm") : "") + "</th>";
        };
        return '<table class="fhth-table fhth-readings"><tr>' + head("name", t("reading")) + head("value", t("value"), "v") + head("changed", t("changed"), "t") + "</tr>" +
          keys.map(function (k, i) {
            var hist = History.has(dev, k);
            return "<tr " + openAttrs("r:" + k, (i % 2 ? "z" : "") + (ago(dev.R[k].t) < 60 ? " fresh" : "")) + '><td class="k" title="' + esc(k) + '">' + esc(k) + (hist ? ic("chart-line", "sm") : "") + '</td><td class="v">' + esc(dev.R[k].v) +
              '</td><td class="t" title="' + esc(dev.R[k].t || "") + " · " + esc(sinceText(ago(dev.R[k].t))) + '">' + esc(String(dev.R[k].t || "").slice(0, 19)) + "</td></tr>" + (hist && opened["r:" + k] ? '<tr class="hist" data-key="h:' + esc(k) + '" data-keep="1"><td colspan="3">' + Plots.hist(dev, [k], false) + "</td></tr>" : "");
          }).join("") + "</table>";
      }
      function attrRows() {
        var help = ATTR_HELP[LANG];
        var rowsHtml = Object.keys(dev.A).sort(byName).map(function (a) {
          if (attrEdit === a) return '<div class="fhth-attrrow"><div class="k" title="' + esc(a) + '">' + esc(a) + '</div><input class="fhth-field" data-dact="attrval" value="' + esc(dev.A[a]) + '"><div class="tools"><button class="fhth-btn sm primary" data-dact="attrsave" data-attr="' + esc(a) + '">' + ic("check", "sm") + '</button><button class="fhth-btn sm" data-dact="attrcancel">' + ic("x", "sm") + "</button></div></div>";
          return "<div " + openAttrs("a:" + a, "fhth-attrrow") + '><div class="k" title="' + esc(a) + '">' + esc(a) + '</div><div class="v"><span class="fhth-attrval">' + esc(dev.A[a]) + "</span>" + (help[a] ? ' <span class="help">· ' + esc(help[a]) + "</span>" : "") +
            '</div><div class="tools"><button title="' + esc(t("edit")) + '" data-dact="attredit" data-attr="' + esc(a) + '">' + ic("pencil", "sm") + '</button><button title="deleteattr" data-dact="attrdel" data-attr="' + esc(a) + '">' + ic("trash-2", "sm") + "</button></div></div>";
        }).join("");
        if (attrEdit === "+") {
          var names = String(dev.attrsList).split(" ").map(function (w) { return w.split(":")[0]; }).filter(Boolean);
          rowsHtml += '<div class="fhth-attrrow"><input class="fhth-field" list="fhth-attrnames" data-dact="attrname" placeholder="' + esc(t("addAttr")) + '"><datalist id="fhth-attrnames">' +
            names.map(function (n) { return '<option value="' + esc(n) + '">' + esc(help[n] || "") + "</option>"; }).join("") + '</datalist><input class="fhth-field" data-dact="attrval" placeholder="' + esc(t("value")) + '"><div class="tools"><button class="fhth-btn sm primary" data-dact="attrsave">' + ic("check", "sm") + '</button><button class="fhth-btn sm" data-dact="attrcancel">' + ic("x", "sm") + "</button></div></div>";
        }
        return rowsHtml || '<div class="fhth-empty">–</div>';
      }
      var rawDef = "";
      // list -r also prints setstate lines (reading values), the definition card shows only define and attr
      function cleanRaw(text) { return String(text || "").split("\n").filter(function (l) { return !/^setstate\s/.test(l); }).join("\n").trim(); }
      function rawHtml() {
        return esc(rawDef).replace(/^(defmod|define|attr|setstate|setreading)\s+(\S+)/gm, '<span class="kw">$1</span> <span class="nm">$2</span>')
          .replace(/^(<span class="kw">attr<\/span> <span class="nm">\S+<\/span>\s+\S+)\s+(.+)$/gm, '$1 <span class="st">$2</span>');
      }
      function secBody(tab) {
        if (tab === "values") return (Object.keys(dev.R).length < 9 ? "" : '<div class="fhth-tabtools">' + '<label class="fhth-input">' + ic("search", "sm") + '<input data-dact="rfilter" placeholder="' + esc(t("filterValues")) + '"></label>' + '<button class="fhth-btn sm" data-dact="refresh" title="' + esc(t("refresh")) + '" aria-label="' + esc(t("refresh")) + '">' + ic("refresh-cw", "sm") + '</button><button class="fhth-btn sm fhth-bytime' + (rsort === "changed" ? " on" : "") + '" data-dact="rsort" data-col="changed" title="' + esc(t("sortBy", { c: t("changed") })) + '" aria-label="' + esc(t("sortBy", { c: t("changed") })) + '">' + ic("clock", "sm") + '</button></div>') + '<div class="fhth-rtable">' + readingsTable("") + "</div>";
        if (tab === "attrs") return '<div class="fhth-tabtools"><span class="faint hint" style="font-size:12px">' + esc(t("attrHint")) + '</span><div class="sp"></div><button class="fhth-btn sm" data-dact="attradd">' + ic("plus", "sm") + " " + esc(t("addAttr")) + "</button></div>" + attrRows();
        if (tab === "internals") return '<table class="fhth-table fhth-readings"><tr><th>' + esc(t("internals")) + '</th><th class="v">' + esc(t("value")) + "</th></tr>" +
          Object.keys(dev.I).sort(byName).map(function (k) { return "<tr " + openAttrs("i:" + k) + '><td class="k" title="' + esc(k) + '">' + esc(k) + '</td><td class="v">' + esc(dev.I[k]) + "</td></tr>"; }).join("") + "</table>";
        if (tab === "def") return '<div class="fhth-tabtools"><span class="faint" style="font-size:12px">' + esc(t("likeCfg")) + '</span><div class="sp"></div><button class="fhth-btn sm" data-dact="copydef">' + ic("copy", "sm") + " " + esc(t("copy")) + '</button><button class="fhth-btn sm" data-dact="editdef">' + ic("pencil", "sm") + " " + esc(t("edit")) + '</button></div><pre class="fhth-code">' + rawHtml() + "</pre>";
        if (tab === "events") return devEvents.length ? devEvents.map(function (ev) { return '<div class="fhth-evt"><div class="tm">' + esc(ev.time) + '</div><div class="ev" style="grid-column:2 / -1"><b>' + esc(ev.reading) + ":</b> " + esc(ev.value) + "</div></div>"; }).join("") : '<div class="fhth-empty">' + esc(t("noEvents")) + "</div>";
        if (tab === "history") return historyLines && historyLines.length ? historyLines.slice(-200).reverse().map(function (l) { return '<div class="fhth-ln full" style="grid-template-columns:minmax(0,1fr)"><span class="x">' + esc(l) + "</span></div>"; }).join("") : '<div class="fhth-empty">' + esc(t("noHistory")) + "</div>";
        return "";
      }
      // like the groups of a room: a bar with a name, below it one line per value
      var SECS = [["values", "activity", "values"], ["attrs", "tag", "attributes"], ["events", "zap", "eventsTab"], ["history", "history", "history"], ["internals", "info", "internals"], ["def", "code", "definition"]];
      function secHtml(x) {
        var n = x[0] === "values" ? Object.keys(dev.R).length : x[0] === "attrs" ? Object.keys(dev.A).length : x[0] === "internals" ? Object.keys(dev.I).length : "";
        if (x[0] === "values" && !n) return "";
        if (x[0] === "history" && !(historyLines && historyLines.length)) return "";
        return '<button class="fhth-sech" data-dact="sec" data-sec="' + x[0] + '" aria-expanded="' + !!open[x[0]] + '">' + ic(x[1]) + "<h2>" + esc(t(x[2])) + '</h2><span class="sum">' + n + "</span>" + ic(open[x[0]] ? "chevron-up" : "chevron-down", "sm") + "</button>" +
          (open[x[0]] ? '<div class="fhth-secbody">' + secBody(x[0]) + "</div>" : "");
      }
      // header, page of the module (e.g. the plot of an SVG), control, then the
      // sections with "today" and "used in" beside them
      box.innerHTML = '<div class="fhth-card fhth-devhead"></div>' + (modContent ? '<div class="fhth-card fhth-modpage"></div>' : "") +
        '<div class="fhth-ctlslot"></div><div class="fhth-devcols"><div class="fhth-secs">' + SECS.map(function (x) { return '<section class="fhth-g" data-secbox="' + x[0] + '"></section>'; }).join("") + '</div><div class="fhth-devside"></div></div>';
      if (modContent) {
        var modCard = q(".fhth-modpage", box);
        if (Plots.is(dev)) {
          // the plot is drawn here, the plot editor of FHEMWEB stays below it
          qa(".SVGplot, .SVGlabel, [data-name$=svgZoomControl]", modContent).forEach(function (n) { if (!n.closest("form")) n.remove(); });
          modCard.innerHTML = Plots.bar() + Plots.card(dev, false);
          modCard.classList.add("plot");
        }
        modCard.appendChild(modContent);
        Plots.mount(modCard);
        // fhempy devices bring only hidden help and scripts: no empty card
        requestAnimationFrame(function () { if (modContent.getBoundingClientRect().height < 6) modCard.remove(); });
      }
      function drawHead() { redrawInto(q(".fhth-devhead", box), headHtml()); }
      // the command line keeps what was typed
      function drawControl() {
        var slot = q(".fhth-ctlslot", box), form = q(".fhth-cmdform", slot), typed = form && q(".val", form), keep = typed && slot.contains(document.activeElement) && document.activeElement.closest(".fhth-cmdform");
        if (keep) form.setAttribute("data-keep", "1");
        redrawInto(slot, controlHtml());
        if (keep) form.removeAttribute("data-keep");
      }
      function drawSide2() {
        var side = todayHtml() + usesHtml();
        q(".fhth-devside", box).innerHTML = side;
        q(".fhth-devcols", box).classList.toggle("single", !side);
      }
      function drawLeft() { drawControl(); drawSide2(); }
      function drawSec(id) { var at = q('[data-secbox="' + id + '"]', box); at.innerHTML = secHtml(SECS.filter(function (x) { return x[0] === id; })[0]); at.hidden = !at.firstChild; at.classList.toggle("closed", !open[id]); if (id === "values") Plots.mount(at); }
      function drawSecs() { SECS.forEach(function (x) { drawSec(x[0]); }); }
      function drawReadings() {
        var at = q(".fhth-rtable", box), f = q("[data-dact=rfilter]", box);
        if (!at) return;
        redrawInto(at, readingsTable(f ? f.value.toLowerCase() : ""));
        Plots.mount(at);
      }
      function drawAttrs() { drawSec("attrs"); }
      function drawRaw() { if (open.def) drawSec("def"); }
      function focusAttrInput() { var inp = q(".fhth-secbody .fhth-attrrow input", box); if (inp) inp.focus(); }
      drawHead(); drawLeft(); drawSecs();
      History.load().then(function () { if (S.visit === visit) drawReadings(); });
      var loadRaw = function () { cmd("list -r " + name).then(function (text) { rawDef = cleanRaw(text); drawRaw(); }, function () { return null; }); };
      loadRaw();
      usesOf(name).then(function (list) {
        if (S.visit !== visit) return;
        uses = list;
        fileLog = uses.filter(function (u) { return (u.Internals || {}).TYPE === "FileLog"; })[0];
        drawSide2();
        if (!fileLog) return;
        var d = new Date(), day = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
        cmd("get " + fileLog.Name + " - - " + day + " " + day + "_24:00:00 4:" + name + "\\x3a.*").then(function () { return cmd("get " + fileLog.Name + " - - " + day + " " + day + "_24:00:00"); }).then(function (text) {
          historyLines = String(text || "").split("\n").filter(function (l) { return l.indexOf(" " + name + " ") > 0; });
          drawSide2();
          drawSec("history");
        });
      }).catch(function () { return null; });
      S.listeners.push(function (names) {
        if (!names[name]) return;
        drawHead();
        drawControl();
        if (open.values) {
          drawReadings();
        }
      });
      S.eventListeners.push(function (ev) {
        if (ev.name !== name) return;
        devEvents.unshift(ev);
        if (open.events) drawSec("events");
      });
      box.addEventListener("input", function (e) {
        if (e.target.matches("[data-dact=rfilter]")) drawReadings();
      });
      bindRanges(box, function (r) { setCommand(dev, r.getAttribute("data-set") + " " + r.value); });
      box.addEventListener("change", function (e) {
        if (e.target.matches("[data-websel]") && e.target.value) setCommand(dev, e.target.getAttribute("data-websel") + " " + e.target.value);
        if (e.target.matches("[data-dact=pickset]")) {
          selected = e.target.value;
          var form = q(".fhth-cmdform", box), tmp = el("div", {}, cmdFormHtml());
          form.replaceWith(tmp.firstChild);
          var v = q(".fhth-cmdform .val", box); if (v) v.focus(); else q(".fhth-cmdform .cmd", box).focus();
        }
      });
      box.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && e.target.matches(".fhth-cmdform .val")) q("[data-dact=run]", box).click();
        if (e.key === "Enter" && e.target.matches(".fhth-attrrow input")) { var b = q("[data-dact=attrsave]", box); if (b) b.click(); }
        if (e.key === "Escape" && e.target.matches(".fhth-attrrow input")) { attrEdit = null; drawAttrs(); }
      });
      function reloadDev() {
        return loadDevices(name).then(function () { drawHead(); drawLeft(); drawSecs(); loadRaw(); }, function (e) { toast(whyText(e), true); });
      }
      S.onPageClick = function (e) {
        var a = e.target.closest("[data-dact]");
        if (!a || !e.own && !app.contains(a)) return;
        var act = a.getAttribute("data-dact");
        if (act === "toggle") { setCommand(dev, isOn(dev) ? "off" : "on"); }
        else if (act === "quick") {
          var qc = a.getAttribute("data-cmd"), qw = qc.split(" ")[0];
          if (qc.indexOf(" ") > 0 || !argNeeded(qw)) setCommand(dev, qc);
          else { selected = qw; cmdOpen = true; drawControl(); var v = q(".fhth-cmdform .val", box); if (v) v.focus(); }
        }
        else if (act === "open") {
          if (String(window.getSelection()).length) return; // copying a value
          var rk = a.getAttribute("data-k");
          opened[rk] = !opened[rk];
          a.classList.toggle("open", opened[rk]);
          if (rk.indexOf("r:") === 0) drawReadings();
        }
        else if (act === "rsort") {
          var col = a.getAttribute("data-col");
          if (rsort === col) rdir = -rdir; else { rsort = col; rdir = col === "changed" ? -1 : 1; }
          try { localStorage.setItem("fhthReadingSort", JSON.stringify({ c: rsort, d: rdir })); } catch (e2) { /* full */ }
          var bt = q(".fhth-bytime", box);
          if (bt) bt.classList.toggle("on", rsort === "changed");
          drawReadings();
        }
        else if (act === "run") { var val = q(".fhth-cmdform .val", box); setCommand(dev, selected + (val && val.value !== "" ? " " + val.value : "")); }
        else if (act === "allcmds") { cmdOpen = !cmdOpen; drawControl(); }
        else if (act === "sec") {
          var sn = a.getAttribute("data-sec");
          open[sn] = !open[sn];
          try { localStorage.setItem("fhthDevOpen", JSON.stringify(open)); } catch (e3) { /* full */ }
          drawSec(sn);
        }
        else if (act === "refresh") reloadDev();
        else if (act === "attredit") { attrEdit = a.getAttribute("data-attr"); drawAttrs(); focusAttrInput(); }
        else if (act === "attradd") { attrEdit = "+"; open.attrs = true; drawAttrs(); focusAttrInput(); }
        else if (act === "attrcancel") { attrEdit = null; drawAttrs(); }
        else if (act === "attrsave") {
          var row = a.closest(".fhth-attrrow");
          var attrName = a.getAttribute("data-attr") || (q("[data-dact=attrname]", row) || {}).value;
          var attrVal = (q("[data-dact=attrval]", row) || {}).value || "";
          if (!attrName) return;
          run("attr " + name + " " + attrName + " " + attrVal).then(function (out) { if (!isError(out)) { attrEdit = null; reloadDev(); } });
        } else if (act === "attrdel") {
          var an = a.getAttribute("data-attr");
          confirmBox("deleteattr " + name + " " + an + "?", t("delete"), true).then(function (ok) { if (ok) run("deleteattr " + name + " " + an).then(reloadDev); });
        } else if (act === "fav") {
          setModule("favorite", name).then(function () {
            var i = S.favorites.indexOf(name);
            if (i >= 0) S.favorites.splice(i, 1); else S.favorites.push(name);
            drawHead(); drawLeft();
            qa("[data-dact=fav]", app).forEach(function (b) { b.classList.toggle("on", fav()); });
          });
        }
        else if (act === "copydef") { copyText(rawDef); }
        else if (act === "editdef") editDefDialog(dev, rawDef, reloadDev);
        else if (act === "menu") deviceMenu(a, dev);
      };
      if (content) {
        content.classList.add("fhth-keep-hidden");
        app.appendChild(content);
      }
      return function (light) { drawHead(); drawControl(); if (!light && !attrEdit) drawSecs(); };
    }
  }
  function sliderLabel(s) {
    var de = { pct: "Helligkeit", brightness: "Helligkeit", dim: "Helligkeit", color_temp: "Farbtemperatur", ct: "Farbtemperatur",
      position: "Position", volume: "Lautstärke", "desired-temp": "Solltemperatur", level: "Stufe" };
    var en = { pct: "Brightness", brightness: "Brightness", dim: "Brightness", color_temp: "Colour temperature", ct: "Colour temperature",
      position: "Position", volume: "Volume", "desired-temp": "Target temperature", level: "Level" };
    return (LANG === "DE" ? de : en)[s] || s;
  }
  function copyFallback(text) {
    var ta = el("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }
  // FHEMWEB mostly runs on plain http, where the clipboard API is missing or refused
  function copyText(text) {
    var done = function (ok) { toast(ok ? t("copied") : t("copyFailed"), !ok); };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(copyFallback(text)); });
      return;
    }
    done(copyFallback(text));
  }

  /* ---------- dialogs ---------- */
  function overlay(inner, onClose) {
    var ov = el("div", { "class": "fhth-overlay" }, inner);
    (app || document.body).appendChild(ov);
    var close = function () { ov.remove(); document.removeEventListener("keydown", key, true); if (onClose) onClose(); };
    var key = function (e) { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); } };
    document.addEventListener("keydown", key, true);
    ov.fhthClose = close;
    ov.addEventListener("mousedown", function (e) { if (e.target === ov) close(); });
    return { el: ov, close: close };
  }
  function confirmBox(text, okLabel, danger) {
    return new Promise(function (resolve) {
      var done = false;
      var o = overlay('<div class="fhth-dialog"><div style="font-weight:600">' + esc(text) + '</div><div class="foot"><button class="fhth-btn" data-r="0">' + esc(t("cancel")) + '</button><button class="fhth-btn ' + (danger ? "danger" : "primary") + '" data-r="1">' + esc(okLabel || t("ok")) + "</button></div></div>", function () { if (!done) resolve(false); });
      o.el.addEventListener("click", function (e) { var b = e.target.closest("[data-r]"); if (b) { done = true; resolve(b.getAttribute("data-r") === "1"); o.close(); } });
      q("[data-r='1']", o.el).focus();
    });
  }
  function formDialog(title, fields, okLabel, onOk) {
    var o = overlay('<form class="fhth-dialog"><h2>' + esc(title) + "</h2>" + fields.map(function (f) {
      return "<div><label>" + esc(f.label) + "</label>" + (f.list ? '<input class="fhth-field" name="' + f.name + '" list="fhth-dl-' + f.name + '" value="' + esc(f.value || "") + '" placeholder="' + esc(f.placeholder || "") + '"><datalist id="fhth-dl-' + f.name + '">' + f.list.map(function (v) { return '<option value="' + esc(v) + '">'; }).join("") + "</datalist>"
        : f.textarea ? '<textarea class="fhth-field" name="' + f.name + '">' + esc(f.value || "") + "</textarea>" : '<input class="fhth-field" name="' + f.name + '" value="' + esc(f.value || "") + '" placeholder="' + esc(f.placeholder || "") + '">') + "</div>";
    }).join("") + '<div class="foot"><button type="button" class="fhth-btn" data-r="0">' + esc(t("cancel")) + '</button><button type="submit" class="fhth-btn primary">' + esc(okLabel || t("ok")) + "</button></div></form>");
    var form = q("form", o.el);
    q("[data-r='0']", form).addEventListener("click", o.close);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var values = {};
      fields.forEach(function (f) { values[f.name] = form.elements[f.name].value; });
      Promise.resolve(onOk(values)).then(function (keep) { if (!keep) o.close(); });
    });
    var first = q("input, textarea", form);
    if (first) { first.focus(); if (first.select) first.select(); }
    return o;
  }
  function renameDialog(dev) {
    formDialog(t("rename"), [{ name: "alias", label: t("aliasLbl"), value: dev.A.alias || dev.name }, { name: "name", label: t("fhemName"), value: dev.name }], t("ok"), function (v) {
      var steps = [];
      if (v.alias !== (dev.A.alias || dev.name)) steps.push("attr " + dev.name + " alias " + v.alias);
      var newName = v.name.trim();
      return steps.reduce(function (p, c) { return p.then(function () { return run(c, true); }); }, Promise.resolve()).then(function () {
        if (newName && newName !== dev.name) return run("rename " + dev.name + " " + newName).then(function (out) { if (!isError(out)) { again.next(detailUrl(newName)); } return isError(out); });
        again();
      });
    });
  }
  function copyDialog(dev) {
    formDialog(t("copy"), [{ name: "name", label: t("copyName"), value: dev.name + "_2" }], t("copy"), function (v) {
      return run("copy " + dev.name + " " + v.name.trim()).then(function (out) {
        if (isError(out)) return true;
        again.next(detailUrl(v.name.trim()));
      });
    });
  }
  function editDefDialog(dev, raw, after) {
    var defLine = (String(raw).match(/^(?:defmod|define)\s+\S+\s+\S+\s*(.*)$/m) || [])[1] || dev.I.DEF || "";
    formDialog(t("definition") + " · " + dev.name, [{ name: "def", label: "DEF (" + dev.type + ")", value: defLine, textarea: true }], t("ok"), function (v) {
      return run("modify " + dev.name + " " + v.def.replace(/\n/g, " ").trim()).then(function (out) { if (isError(out)) { return true; } after(); });
    });
  }
  function popMenu(anchor, items) {
    var old = q(".fhth-menu");
    if (old) old.remove();
    var menu = el("div", { "class": "fhth-menu" }, items.map(function (it, i) {
      return it.href ? '<a href="' + esc(it.href) + '"' + (it.target ? ' target="' + it.target + '"' : "") + ">" + ic(it.icon, "sm") + " " + esc(it.label) + "</a>"
        : '<button data-i="' + i + '" class="' + (it.danger ? "danger" : "") + '">' + ic(it.icon, "sm") + " " + esc(it.label) + "</button>";
    }).join(""));
    app.appendChild(menu);
    var r = anchor.getBoundingClientRect();
    menu.style.top = (r.bottom + window.scrollY + 6) + "px";
    menu.style.left = Math.max(8, Math.min(window.innerWidth - menu.offsetWidth - 8, r.right - menu.offsetWidth)) + "px";
    var close = function (e) { if (!menu.contains(e.target)) { menu.remove(); document.removeEventListener("mousedown", close); } };
    setTimeout(function () { document.addEventListener("mousedown", close); }, 0);
    menu.addEventListener("click", function (e) {
      var b = e.target.closest("[data-i]");
      if (!b) return;
      menu.remove();
      items[+b.getAttribute("data-i")].fn();
    });
  }
  function deviceMenu(anchor, dev) {
    popMenu(anchor, [
      { icon: "pencil", label: t("rename"), fn: function () { renameDialog(dev); } },
      { icon: "copy", label: t("copy"), fn: function () { copyDialog(dev); } },
      { icon: "refresh-cw", label: t("refresh"), fn: function () { S.onPageClick({ target: el("button", { "data-dact": "refresh" }), own: true }); } },
      { icon: "activity", label: t("eventMonitor"), href: fhemUrl("#fresh-log/" + encodeURIComponent(dev.name)) },
      { icon: "palette", label: t("selectIcon"), href: fhemUrl("?cmd=" + encodeURIComponent("style iconFor " + dev.name) + "&fresh_ui=off") },
      { icon: "circle-help", label: t("helpFor", { t: dev.type }), href: fhemUrl("/docs/commandref" + (LANG === "DE" ? "_DE" : "") + ".html#" + dev.type), target: "_blank" },
      { icon: "monitor", label: t("classic"), href: fhemUrl("?detail=" + encodeURIComponent(dev.name) + "&fresh_ui=off") },
      { icon: "trash-2", label: t("delete"), danger: true, fn: function () {
        confirmBox(t("confirmDelete", { d: dev.name }), t("delete"), true).then(function (ok) {
          if (!ok) return;
          run("delete " + dev.name, true).then(function (out) {
            if (isError(out)) { toast(out, true); return; }
            toast(t("deleted", { d: dev.name }));
            again.next(S.home ? roomUrl(S.home) : fhemUrl("#fresh-start"));
          });
        });
      } }
    ]);
  }
  function addDialog() {
    var disco = findType("fhempy", "autodiscovery");
    var o = overlay('<div class="fhth-dialog"><h2>' + ic("plus", "sm") + " " + esc(t("addDevice")) + "</h2>" +
      '<button class="fhth-option" data-o="found"><span class="ic">' + ic("scan-search") + "</span><span><b>" + esc(t("found")) + "</b><small>" + esc(disco ? t("foundHint") : t("noAutodiscovery")) + "</small></span></button>" +
      '<button class="fhth-option" data-o="integration"><span class="ic">' + ic("package-plus") + "</span><span><b>" + esc(t("integration")) + "</b><small>" + esc(t("integrationHint")) + "</small></span></button>" +
      '<button class="fhth-option" data-o="manual"><span class="ic">' + ic("terminal") + "</span><span><b>" + esc(t("manual")) + "</b><small>" + esc(t("manualHint")) + "</small></span></button>" +
      '<div class="foot"><button class="fhth-btn" data-o="close">' + esc(t("cancel")) + "</button></div></div>");
    o.el.addEventListener("click", function (e) {
      var b = e.target.closest("[data-o]");
      if (!b) return;
      var what = b.getAttribute("data-o");
      o.close();
      if (what === "found") {
        if (disco) go(detailUrl(disco.name));
        else openInstaller({ id: "autodiscovery" });
      } else if (what === "integration") openInstaller();
      else if (what === "manual") manualDefine();
    });
  }
  function openInstaller(opts) {
    var go = function () { if (typeof window.fhempyModules === "function") window.fhempyModules("", opts); };
    if (typeof window.fhempyModules === "function") { go(); return; }
    var s = document.createElement("script");
    s.src = root + "/fhempy/modules.js?v=" + encodeURIComponent(VERSION);
    s.onload = go;
    document.head.appendChild(s);
  }
  function manualDefine() {
    module("modules").then(function (mods) {
      formDialog(t("manual"), [{ name: "name", label: t("name"), placeholder: "WZ_Lampe" }, { name: "type", label: t("type"), list: mods || [], placeholder: "dummy" },
        { name: "def", label: t("def"), placeholder: "" }], t("create"), function (v) {
        var n = v.name.trim(), ty = v.type.trim();
        if (!n || !ty) return true;
        return run("define " + n + " " + ty + (v.def.trim() ? " " + v.def.trim() : "")).then(function (out) {
          if (isError(out)) return true;
          var next = function () { again.next(detailUrl(n)); };
          if (S.view === "room" && S.room) run("attr " + n + " room " + S.room, true).then(next); else next();
        });
      });
    });
  }

  /* ---------- command bar ---------- */
  var RECENT_KEY = "fhthRecent";
  var KIND_ICON = { action: "zap", device: "box", room: "house", page: "file-text", reading: "activity", command: "terminal", complete: "corner-down-left", help: "circle-help", attr: "settings" };
  var DEV_ICON = { light: "lightbulb", dimmer: "lightbulb", blind: "blinds", thermostat: "thermometer", temperature: "thermometer", humidity: "droplets",
    outlet: "plug", "switch": "plug", contact: "door-closed", window: "door-closed", motion: "radar", lock: "lock", speaker: "speaker", media: "speaker",
    fan: "fan", smoke: "flame", water: "droplets", presence: "user", sensor: "gauge" };
  function groupLabel(kind) {
    return { device: t("devicesGroup"), action: t("actions"), page: t("pagesHelp"), help: t("pagesHelp"), room: t("roomsGroup"),
      reading: t("readingsGroup"), command: t("commandGroup"), complete: t("suggestions"), attr: t("attributes"), recent: t("recent") }[kind] || kind;
  }
  function highlight(text, query) {
    var e = esc(text);
    var words = String(query || "").replace(/^>/, "").trim().split(/\s+/).filter(function (w) { return w.length > 1; });
    words.forEach(function (w) { e = e.replace(new RegExp("(" + regexEscape(esc(w)) + ")", "ig"), "<mark>$1</mark>"); });
    return e;
  }
  function openPalette(prefill) {
    if (q(".fhth-palette")) return;
    var o = overlay('<div class="fhth-palette"><div class="fhth-palin">' + ic("search", "lg") + '<input type="text" autocomplete="off" spellcheck="false" placeholder="' + esc(t("search")) + '"><span class="hint">' + esc(t("tipCmd")) + "</span></div>" +
      '<div class="fhth-pallist"></div><pre class="fhth-palout fhth-keep-hidden"></pre>' +
      '<div class="fhth-palfoot"><span><span class="fhth-kbd">↑</span><span class="fhth-kbd">↓</span>' + esc(t("keySelect")) + '</span><span><span class="fhth-kbd">↵</span>' + esc(t("keyOpen")) +
      '</span><span><span class="fhth-kbd">Tab</span>' + esc(t("keyTab")) + '</span><span><span class="fhth-kbd">&gt;</span>' + esc(t("keyCmd")) + '</span><span style="margin-left:auto"><span class="fhth-kbd">Esc</span>' + esc(t("keyClose")) + "</span></div></div>");
    var input = q("input", o.el), list = q(".fhth-pallist", o.el), out = q(".fhth-palout", o.el);
    var items = [], sel = 0, seq = 0;
    function recent() { try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]"); } catch (e) { return []; } }
    function remember(it) {
      if (it.kind === "complete") return;
      var r = recent().filter(function (x) { return !(x.title === it.title && x.kind === it.kind); });
      r.unshift({ kind: it.kind, title: it.title, sub: it.sub, go: it.go, device: it.device, icon: it.icon });
      try { localStorage.setItem(RECENT_KEY, JSON.stringify(r.slice(0, 8))); } catch (e) { /* full */ }
    }
    function draw(query) {
      if (!items.length) { list.innerHTML = '<div class="fhth-empty">' + esc(query ? t("none") : t("tips")) + "</div>"; return; }
      var groups = [], byKind = {};
      items.forEach(function (it, i) {
        var g = it.recent ? "recent" : (it.kind === "help" ? "page" : it.kind);
        if (!byKind[g]) { byKind[g] = []; groups.push(g); }
        byKind[g].push(i);
      });
      list.innerHTML = groups.map(function (g) {
        return '<div class="fhth-palgrp"><div class="gl">' + esc(groupLabel(g)) + "</div>" + byKind[g].map(function (i) {
          var it = items[i];
          var icon = it.kind === "device" || it.kind === "action" ? (DEV_ICON[it.icon] || KIND_ICON[it.kind]) : KIND_ICON[it.kind] || "box";
          var st = String(it.state || "");
          var toggle = it.kind === "device" && /^(on|off)$/i.test(st) ? '<span class="fhth-toggle' + (/^on$/i.test(st) ? " on" : "") + '" data-ptoggle="' + i + '"></span>' : st ? '<span class="fhth-pill">' + esc(st.slice(0, 20)) + "</span>" : "";
          var sub = it.kind === "action" || it.kind === "command" ? '<span class="mono">' + esc(it.sub || "") + "</span>" : esc(it.sub || "");
          return '<button class="fhth-palitem' + (i === sel ? " sel" : "") + '" data-i="' + i + '"><span class="ic">' + ic(icon) + '</span><span class="tx"><div class="t">' + highlight(it.title, query) +
            '</div><div class="d">' + sub + '</div></span><span class="r">' + toggle + (i === sel ? '<span class="fhth-kbd">↵</span>' : "") + "</span></button>";
        }).join("") + "</div>";
      }).join("");
      var s = q(".fhth-palitem.sel", list);
      if (s && s.scrollIntoView) s.scrollIntoView({ block: "nearest" });
    }
    var search = debounce(function () {
      var text = input.value;
      var query = text.charAt(0) === ">" ? text.slice(1).replace(/^\s+/, "") : text;
      if (!query.trim()) {
        items = recent().map(function (r) { r.recent = true; return r; });
        sel = 0; draw(""); return;
      }
      var mine = ++seq;
      module("query", { q: query }).then(function (res) {
        if (mine !== seq) return;
        items = (res && res.results) || [];
        if (text.charAt(0) === ">" && !items.some(function (x) { return x.kind === "command"; })) items.unshift({ kind: "command", title: query, sub: t("run"), go: { cmd: query } });
        sel = 0; draw(query);
      });
    }, 120);
    function choose(it) {
      if (!it) return;
      var go = it.go || {};
      if (go.fill !== undefined) { input.value = (input.value.charAt(0) === ">" ? ">" : "") + go.fill; input.focus(); search(); return; }
      remember(it);
      if (go.url) {
        var u = go.url;
        o.close();
        go(/^https?:/.test(u) ? u : u.charAt(0) === "?" || u.charAt(0) === "#" ? fhemUrl(u) : u.charAt(0) === "/" && u.indexOf(root) !== 0 ? root + u : u);
        return;
      }
      if (go.cmd) {
        var start = Date.now();
        cmd(go.cmd).then(function (res) {
          out.classList.remove("fhth-keep-hidden");
          res = String(res || "").trim();
          out.classList.toggle("ok", !res);
          out.textContent = res || t("done", { ms: Date.now() - start });
          search();
        }, function (e) { out.classList.remove("fhth-keep-hidden", "ok"); out.textContent = whyText(e); });
      }
    }
    input.addEventListener("input", search);
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(items.length - 1, sel + 1); draw(input.value); }
      else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(0, sel - 1); draw(input.value); }
      else if (e.key === "Enter") { e.preventDefault(); choose(items[sel]); }
      else if (e.key === "Tab") {
        e.preventDefault();
        var it = items[sel];
        if (it && it.go && it.go.fill !== undefined) choose(it);
        else if (it && it.device) { input.value = ">set " + it.device + " "; search(); }
      }
    });
    list.addEventListener("click", function (e) {
      var tg = e.target.closest("[data-ptoggle]");
      if (tg) {
        e.stopPropagation();
        var it = items[+tg.getAttribute("data-ptoggle")];
        var on = tg.classList.contains("on");
        tg.classList.toggle("on", !on);
        var pd = S.devices[it.device] || { name: it.device, alias: it.title, sets: {}, I: {}, R: {}, A: {}, kind: "switch" };
        doSet(pd, on ? "off" : "on").then(function (ok) { if (ok) it.state = on ? "off" : "on"; else tg.classList.toggle("on", on); });
        return;
      }
      var b = e.target.closest("[data-i]");
      if (b) choose(items[+b.getAttribute("data-i")]);
    });
    input.value = prefill || "";
    input.focus();
    search();
  }

  /* ---------- simple pages ---------- */
  function pageHead(title, sub, extra) {
    return '<div class="fhth-pagehead"><div><h1>' + esc(title) + "</h1>" + (sub ? '<div class="sub">' + sub + "</div>" : "") + '</div><div class="sp"></div>' + (extra || "") + "</div>";
  }
  function matrixHtml(rooms) {
    return rooms.map(function (r) {
      var f = roomFacts(r.name), n = devsOf(r.name).length, notes = [];
      if (f.open.length) notes.push(t("nOpen", { n: f.open.length }));
      if (f.trouble.length) notes.push(trouble(f.trouble[0]) + (f.trouble.length > 1 ? " (" + f.trouble.length + ")" : ""));
      return '<a class="fhth-row room' + (notes.length ? " warn" : "") + '" data-key="' + esc(r.name) + '" href="' + esc(roomUrl(r.name)) + '">' + ic(isTechnical(r.name) ? "layers" : roomIcon(r.name)) + '<span class="n">' + esc(r.label) + (notes.length ? "<small>" + esc(notes.join(" · ")) + "</small>" : "") + "</span>" +
        (f.temps.length || f.lights || f.hasPower ? '<span class="v">' + degText(f.temp) + '</span><span class="v l' + (f.lightsOn ? " on" : "") + '">' + (f.lights ? ic("lightbulb", "sm") + f.lightsOn : "") + '</span><span class="v w">' + (f.hasPower ? fmtNum(f.power, 0) + " W" : "") + "</span>"
          : '<span class="s">' + esc(t("devicesN", { n: n })) + "</span>") + ic("chevron-right", "sm go") + "</a>";
    }).join("");
  }
  function needsYou(devs) {
    var items = [];
    devs.forEach(function (d) {
      var bad = trouble(d), room = (d.room.split(",").filter(function (r) { return !isTechnical(r.trim()); })[0] || "").trim();
      if (d.kind === "contact" && isOpen(d)) items.push({ d: d, room: room, text: openSince(d) ? t("openSince", { t: openSince(d) }) : t("open"), rank: 0, age: ago((d.R.contact || d.R.window || d.R.state || {}).t) });
      if (bad) items.push({ d: d, room: room, text: bad, rank: bad === t("troubleDead") ? 1 : 2, age: 0 });
    });
    return items.sort(function (a, b) { return a.rank - b.rank || b.age - a.age || byName(a.d.alias, b.d.alias); });
  }
  function recentHtml() {
    var word = { on: t("isOn"), off: t("isOff"), open: t("open"), closed: t("closed") };
    return S.recent.filter(function (r) { return S.devices[r.n]; }).slice(0, 8).map(function (r) {
      var d = S.devices[r.n], at = new Date(r.t), age = (Date.now() - r.t) / 1000;
      var when = age < 60 ? t("justNow") : age < 43200 ? String(at.getHours()).padStart(2, "0") + ":" + String(at.getMinutes()).padStart(2, "0") : t("agoShort", { t: durText(age) });
      return '<a class="fhth-row" data-key="' + esc(r.n + r.t) + '" href="' + esc(detailUrl(r.n)) + '">' + ic(iconOf(d)) + '<span class="n">' + esc(d.alias + " " + (word[r.s] || trState(r.s))) + '</span><span class="s">' + esc(when + (r.me ? " · " + t("byYou") : "")) + "</span></a>";
    }).join("");
  }
  function favDevs() { return S.favorites.map(function (n) { return S.devices[n]; }).filter(Boolean); }
  function renderStart() {
    S.view = "start";
    var box = mount({ crumbs: crumbs({ icon: "house", items: [esc(t("overview"))] }), phoneTitle: t("home"), phoneExtra: Net.html() + '<span class="sp"></span>', tab: "start" });
    // never an empty room list: without one real room show all rooms and point to home_organizer
    var organizer = findType("fhempy", "home_organizer"), unfold = false;
    var hidden = function () { try { return localStorage.getItem("fhthRoomHintHidden") === "1"; } catch (e) { return false; } };
    var often = null;
    var draw = function () {
      var home = homeRooms(), hint = "";
      if (!often || !often.length) often = Used.top(12);
      if (!home.length && S.rooms.length) {
        home = S.rooms.slice();
        if (!hidden()) hint = '<div class="fhth-empty fhth-roomhint">' + ic("info", "sm") + " <span>" + esc(t(organizer ? "organizerHint" : "allRoomsHint")) + "</span>" +
          ' <button class="fhth-btn" data-st="organizer">' + esc(t(organizer ? "openOrganizer" : "installOrganizer")) + "</button>" +
          '<button class="fhth-iconbtn" data-st="hidehint" title="' + esc(t("hideHint")) + '" aria-label="' + esc(t("hideHint")) + '">' + ic("x", "sm") + "</button></div>";
      }
      var devs = homeDevs(home), f = factsOf(devs), need = needsYou(devs), favs = favDevs(), last = recentHtml(), most = often.filter(function (d) { return favs.indexOf(d) < 0; }).slice(0, 6);
      // warm rooms count, the garden does not
      var inside = home.filter(function (r) { return roomIcon(r.name) !== "trees"; }).map(function (r) { return roomFacts(r.name).temp; }).filter(function (x) { return !isNaN(x); });
      var chips = "", chip = function (icon, text, cls) { chips += '<span class="fhth-chip' + (cls || "") + '">' + ic(icon, "sm") + " <b>" + esc(text) + "</b></span>"; };
      if (inside.length) chip("thermometer", fmtNum1(inside.reduce(function (a, b) { return a + b; }, 0) / inside.length) + " °C");
      if (f.lights) chip("lightbulb", t("nOn", { n: f.lightsOn }), f.lightsOn ? " lit" : "");
      if (f.contacts) chip(f.open.length ? "door-open" : "door-closed", f.open.length ? t("nOpen", { n: f.open.length }) : t("allShut"), f.open.length ? " warn" : "");
      if (f.hasPower) chip("zap", fmtNum(f.power, 0) + " W");
      var shown = unfold ? need : need.slice(0, 6);
      var needHtml = need.length ? shown.map(function (x) {
        return '<a class="fhth-row warn" data-key="' + esc(x.d.name + x.rank) + '" href="' + esc(detailUrl(x.d.name)) + '">' + ic(x.rank ? "triangle-alert" : "door-open") + '<span class="n">' + esc(x.d.alias) + (x.room ? "<small>" + esc(x.room) + "</small>" : "") + '</span><span class="s">' + esc(x.text) + "</span></a>";
      }).join("") + (need.length > 6 ? '<button class="fhth-rest" data-st="unfold"><span>' + esc(unfold ? t("showLess") : t("nMore", { n: need.length - 6 })) + "</span>" + ic(unfold ? "chevron-up" : "chevron-down", "sm") + "</button>" : "")
        : '<div class="fhth-allok">' + ic(Net.ok() ? "check" : "clock") + "<span>" + esc(Net.ok() ? t("allFine") : t("allUnknown")) + "</span></div>";
      return '<div class="fhth-pagehead room"><h1>' + esc(t("home")) + "</h1>" + Net.html() + '</div><div class="fhth-chips house">' + chips + '</div><div class="fhth-startgrid"><div>' +
        (most.length ? groupHtml("zap", t("oftenUsed"), "", '<div class="fhth-favs fhth-rows">' + most.map(rowHtml).join("") + "</div>") : "") +
        groupHtml(need.length ? "triangle-alert" : "check", t("needsYou"), need.length || "", needHtml, "", need.length ? "att" : "") +
        groupHtml("layout-grid", t("rooms"), home.length, hint + matrixHtml(home)) + "</div><div>" +
        groupHtml("star", t("favorites"), favs.length || "", favs.length ? '<div class="fhth-favs fhth-rows">' + favs.map(rowHtml).join("") + "</div>" : '<div class="fhth-empty">' + esc(t("favHint")) + "</div>") +
        groupHtml("activity", t("recentTitle"), "", last || '<div class="fhth-empty">' + esc(t("recentNone")) + "</div>") + "</div></div>";
    };
    var redraw = function () { redrawInto(box, draw()); };
    box.innerHTML = draw();
    placeDsi(box);
    bindCards(box);
    S.listeners.push(redraw);
    S.redraw = redraw;
    S.timers.push(setInterval(redraw, 30000));
    box.addEventListener("click", function (e) {
      var b = e.target.closest("[data-st]"), what = b && b.getAttribute("data-st");
      if (what === "unfold") { unfold = !unfold; redraw(); }
      else if (what === "hidehint") { try { localStorage.setItem("fhthRoomHintHidden", "1"); } catch (x) { /* private mode */ } redraw(); }
      else if (what === "organizer") { if (organizer) go(detailUrl(organizer.name)); else openInstaller({ id: "home_organizer" }); }
    });
  }
  function renderFavorites() {
    S.view = "favorites";
    var box = mount({ crumbs: crumbs({ icon: "star", items: [esc(t("favorites"))] }), phoneTitle: t("favorites"), title: t("favorites"), tab: "start" });
    var draw = function () { var favs = favDevs(); return pageHead(t("favorites"), "") + '<div class="fhth-g fhth-rows single">' + (favs.length ? favs.map(rowHtml).join("") : '<div class="fhth-empty">' + esc(t("favHint")) + "</div>") + "</div>"; };
    box.innerHTML = draw();
    placeDsi(box);
    bindCards(box);
    S.redraw = function () { redrawInto(box, draw()); };
    S.listeners.push(S.redraw);
  }
  function renderRoomsPhone() {
    S.view = "rooms";
    var box = mount({ crumbs: crumbs({ icon: "layout-grid", items: [esc(t("rooms"))] }), phoneTitle: t("rooms"), title: t("rooms"), tab: "rooms", phoneExtra: Net.html() + '<span class="sp"></span>' });
    var draw = function () {
      var home = homeRooms(), tech = S.rooms.filter(function (r) { return isTechnical(r.name); });
      return pageHead(t("rooms"), "") + (home.length ? groupHtml("house", t("rooms"), home.length, matrixHtml(home)) : "") + (tech.length ? groupHtml("layers", t("moreRooms"), tech.length, matrixHtml(tech)) : "");
    };
    box.innerHTML = draw();
    S.redraw = function () { redrawInto(box, draw()); };
    S.listeners.push(S.redraw);
  }
  function renderMorePhone() {
    S.view = "more";
    var box = mount({ crumbs: crumbs({ icon: "settings", items: [esc(t("more"))] }), phoneTitle: t("more"), tab: "more" });
    var link = function (href, icon, label) { return '<a class="fhth-ctlrow" href="' + esc(href) + '" style="justify-content:flex-start;gap:12px">' + ic(icon) + '<span class="fhth-lbl">' + esc(label) + '</span><span class="sp"></span>' + ic("chevron-right", "sm") + "</a>"; };
    box.innerHTML = '<div class="fhth-card fhth-panel">' + link(fhemUrl("#fresh-favorites"), "star", t("favorites")) + link(fhemUrl("?room=all"), "layout-grid", t("allDevices")) +
      link(fhemUrl("#fresh-automations"), "workflow", t("automations")) + link(fhemUrl("#fresh-charts"), "chart-line", t("charts")) + link(fhemUrl("#fresh-settings"), "settings", t("settings")) +
      '<button class="fhth-ctlrow" data-act="add" style="width:100%;justify-content:flex-start;gap:12px">' + ic("plus") + '<span class="fhth-lbl">' + esc(t("addDevice")) + "</span></button>" +
      '<button class="fhth-ctlrow fhth-save fhth-keep-hidden" data-act="save" style="width:100%">' + ic("save") + " " + esc(t("save")) + "</button>" +
      link(location.pathname + "?fresh_ui=off", "monitor", t("classic")) + "</div>";
    watchSave();
  }
  function renderAll(content) {
    S.view = "all";
    var rows = content ? classicRows(content) : {};
    if (!content) (S.list || []).forEach(function (d) { rows[d.name] = null; });
    var box = mount({ crumbs: crumbs({ icon: "layout-grid", items: [esc(t("allDevices"))] }), phoneTitle: t("allDevices"), title: t("allDevices"), wide: true });
    var types = {};
    (S.list || []).forEach(function (d) { if (rows[d.name] !== undefined) types[d.type] = (types[d.type] || 0) + 1; });
    var topTypes = Object.keys(types).sort(function (a, b) { return types[b] - types[a]; }).slice(0, 8);
    var info = {};
    (S.list || []).forEach(function (d) { info[d.name] = d; });
    box.innerHTML = pageHead(t("allDevices"), esc(t("devicesN", { n: Object.keys(rows).filter(function (n) { return !S.list || info[n]; }).length }))) +
      '<div class="fhth-card"><div class="fhth-tabtools"><label class="fhth-input">' + ic("search", "sm") + '<input data-f="text" placeholder="' + esc(t("filterDevices")) + '"></label>' +
      '<button class="fhth-chip active" data-type="">' + esc(t("all")) + "</button>" + topTypes.map(function (ty) { return '<button class="fhth-chip" data-type="' + esc(ty) + '">' + esc(ty) + " <b>" + types[ty] + "</b></button>"; }).join("") + "</div>" +
      '<table class="fhth-table"><thead><tr><th>' + esc(t("name")) + "</th><th>" + esc(t("type").replace(/\s*\(.*\)/, "")) + "</th><th>" + esc(t("room")) + "</th><th>" + esc(t("state")) + "</th></tr></thead><tbody></tbody></table></div>";
    var tbody = q("tbody", box);
    var names = Object.keys(rows).filter(function (n) { return !S.list || info[n]; }); // no temporary connections
    names.sort(function (a, b) { return String((info[a] || {}).alias || a).localeCompare(String((info[b] || {}).alias || b), undefined, { sensitivity: "base" }); });
    names.forEach(function (n) {
      var d = info[n] || { alias: "", type: "", room: "" };
      var tr = el("tr", { "class": "link", "data-name": n, "data-type": d.type, "data-text": (n + " " + d.alias + " " + d.type + " " + d.room).toLowerCase() },
        '<td><div style="font-weight:600">' + esc(d.alias || n) + '</div><div class="mono faint" style="font-size:11.5px">' + esc(n) + "</div></td><td>" + esc(d.type) + "</td><td>" + esc(String(d.room).replace(/,/g, ", ")) + '</td><td class="st"></td>');
      var cell = rows[n] && rows[n].querySelector("td[informId]");
      if (!cell) q(".st", tr).textContent = d.I ? stateText(d).slice(0, 120) : "";
      else { var div = cell.firstElementChild || cell; q(".st", tr).appendChild(div); }
      tbody.appendChild(tr);
    });
    var type = "";
    var filter = function () {
      var text = q("[data-f=text]", box).value.toLowerCase();
      qa("tr[data-name]", tbody).forEach(function (tr) {
        tr.style.display = (!type || tr.getAttribute("data-type") === type) && (!text || tr.getAttribute("data-text").indexOf(text) >= 0) ? "" : "none";
      });
    };
    box.addEventListener("input", filter);
    box.addEventListener("click", function (e) {
      var c = e.target.closest("[data-type]");
      if (c && c.tagName === "BUTTON") { type = c.getAttribute("data-type"); qa("[data-type]", box).forEach(function (b) { if (b.tagName === "BUTTON") b.classList.toggle("active", b === c); }); filter(); return; }
      var tr = e.target.closest("tr[data-name]");
      if (tr && !e.target.closest("a")) go(detailUrl(tr.getAttribute("data-name")));
    });
    // without the cells of FHEMWEB the state is written here
    if (!content) S.listeners.push(function (names) {
      qa("tr[data-name]", tbody).forEach(function (tr) { var n = tr.getAttribute("data-name"); if (names[n] && S.devices[n]) setText(q(".st", tr), stateText(S.devices[n]).slice(0, 120)); });
    });
    if (!content) return;
    content.classList.add("fhth-keep-hidden");
    app.appendChild(content);
  }
  function renderAutomations() {
    S.view = "automations";
    var box = mount({ crumbs: crumbs({ icon: "workflow", items: [esc(t("automations"))] }), phoneTitle: t("automations") });
    box.innerHTML = pageHead(t("automations"), "") + '<div class="fhth-autos"></div>';
    var editor = findType("fhempy", "doif_editor");
    jsonlist("TYPE=" + Object.keys(AUTO_TYPES).join("|") + " TYPE STATE DEF alias room disable").then(function (res) {
      if (!res.length) { q(".fhth-autos", box).innerHTML = '<div class="fhth-card fhth-empty">' + esc(t("noAutomations")) + "</div>"; return; }
      q(".fhth-autos", box).innerHTML = '<div class="fhth-card">' + res.map(function (r) {
        var i = r.Internals || {}, a = r.Attributes || {};
        var off = a.disable === "1";
        return '<div class="fhth-attrrow" style="grid-template-columns:minmax(0,1fr) auto auto" data-name="' + esc(r.Name) + '"><a href="' + esc(fhemUrl("?detail=" + encodeURIComponent(r.Name))) + '" style="min-width:0"><div style="display:flex;gap:8px;align-items:center">' + ic("workflow", "sm") + "<b>" + esc(a.alias || r.Name) +
          '</b><span class="fhth-pill">' + esc(i.TYPE) + '</span><span class="fhth-pill ' + (off ? "" : "acc") + '">' + esc(String(i.STATE || "").slice(0, 30)) + '</span></div><div class="mono faint" style="margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(String(i.DEF || "").replace(/\s+/g, " ").slice(0, 160)) + "</div></a>" +
          (editor && i.TYPE === "DOIF" ? '<a class="fhth-btn sm" href="' + esc(fhemUrl("?detail=" + encodeURIComponent(editor.name))) + '">' + esc(t("openEditor")) + "</a>" : "<span></span>") +
          '<button class="fhth-toggle' + (off ? "" : " on") + '" data-auto="' + esc(r.Name) + '" title="' + esc(t("active")) + '"></button></div>';
      }).join("") + "</div>";
    });
    box.addEventListener("click", function (e) {
      var tg = e.target.closest("[data-auto]");
      if (!tg) return;
      var on = tg.classList.contains("on");
      tg.classList.toggle("on", !on);
      run("attr " + tg.getAttribute("data-auto") + " disable " + (on ? "1" : "0"), true);
    });
  }
  function renderCharts() {
    S.view = "charts";
    var box = mount({ crumbs: crumbs({ icon: "chart-line", items: [esc(t("charts"))] }), phoneTitle: t("charts"), wide: true });
    box.innerHTML = pageHead(t("charts"), "") + '<div class="fhth-charts"></div>';
    var list = (S.list || []).filter(Plots.is), at = q(".fhth-charts", box);
    if (!list.length) { at.innerHTML = '<div class="fhth-card fhth-empty">' + esc(t("noCharts")) + "</div>"; return; }
    at.innerHTML = Plots.bar() + '<div class="grid">' + list.map(function (d) { return '<div class="fhth-card">' + Plots.card(d, true) + "</div>"; }).join("") + "</div>";
    Plots.mount(at);
  }
  function logLevel(line) {
    var m = String(line).match(/^(\d{4}\.\d\d\.\d\d) (\d\d:\d\d:\d\d)(?:\.\d+)? (\d): (.*)$/);
    return m ? { time: m[2], level: +m[3], text: m[4] } : { time: "", level: 3, text: line };
  }
  function renderLog() {
    S.view = "log";
    var hashFilter = decodeURIComponent((location.hash.split("/")[1] || ""));
    var box = mount({ crumbs: crumbs({ icon: "settings", items: ["<span>" + esc(t("system")) + "</span>", esc(t("events"))] }), phoneTitle: t("events"), wide: true, tab: "log" });
    var lastRoom = localStorage.getItem("fhthLastRoom") || "";
    box.innerHTML = pageHead(t("events"), esc(t("logSub"))) +
      '<div class="fhth-logwrap"><div class="fhth-card" style="overflow:hidden"><div class="fhth-tabs"><button class="on" data-ltab="live">' + ic("activity", "sm") + " " + esc(t("liveEvents")) + '</button><button data-ltab="file">' + ic("file-text", "sm") + " " + esc(t("logfile")) +
      '</button><button data-ltab="warn">' + ic("triangle-alert", "sm") + " " + esc(t("warnings")) + ' <em class="fhth-warncount"></em></button></div>' +
      '<div class="fhth-tabtools"><label class="fhth-input">' + ic("list-filter", "sm") + '<input data-lf="text" value="' + esc(hashFilter) + '" placeholder="' + esc(t("filterEvents")) + '"></label>' +
      '<button class="fhth-chip active" data-lchip="all">' + esc(t("all")) + "</button>" + (lastRoom ? '<button class="fhth-chip" data-lchip="room">' + esc(lastRoom) + "</button>" : "") +
      '<button class="fhth-chip" data-lchip="changes">' + esc(t("onlyChanges")) + '</button><button class="fhth-btn sm" data-lpause>' + ic("pause", "sm") + " " + esc(t("pause")) + '</button></div><div class="fhth-evlist"></div></div>' +
      '<div><div class="fhth-card" style="overflow:hidden"><div class="fhth-cardhead"><h2>' + ic("terminal", "sm") + " " + esc(t("commandLine")) + '</h2><div class="sp"></div><span class="faint" style="font-size:12px">' + esc(t("tabCompletes")) + "</span></div>" +
      '<div class="fhth-console"></div><div class="fhth-cmdline"><span class="p">fhem&gt;</span><input type="text" autocomplete="off" spellcheck="false" placeholder="' + esc(t("enterCmd")) + '"><span class="fhth-kbd">Tab</span></div><div class="fhth-complete"></div></div>' +
      '<div class="fhth-card" style="margin-top:16px"><div class="fhth-cardhead"><h2>fhem.log</h2><div class="sp"></div><span class="fhth-chip">' + esc(t("level")) + ' <b class="fhth-verbose"></b></span></div><div class="fhth-minilog"></div></div></div></div>';
    var list = q(".fhth-evlist", box), ltab = "live", chip = "all", paused = false, logLines = [];
    var roomDevs = {};
    (S.list || []).forEach(function (d) { if (lastRoom && String(d.room).split(",").indexOf(lastRoom) >= 0) roomDevs[d.name] = 1; });
    var aliasOf = {};
    (S.list || []).forEach(function (d) { aliasOf[d.name] = d; });
    function filterRe() {
      var f = q("[data-lf=text]", box).value.trim();
      if (!f) return null;
      try { return new RegExp(f, "i"); } catch (e) { return new RegExp(regexEscape(f), "i"); }
    }
    function evHtml(ev, fresh) {
      var d = aliasOf[ev.name];
      var kindIcon = d ? (DEV_ICON[String(d.gdt).toLowerCase()] || (AUTO_TYPES[d.type] ? "workflow" : "box")) : "box";
      return '<a class="fhth-evt' + (fresh ? " new" : "") + '" href="' + esc(fhemUrl("?detail=" + encodeURIComponent(ev.name))) + '"><div class="tm">' + esc(ev.time) + '</div><div class="dv">' + ic(kindIcon, "sm") + "<span>" + esc(ev.name) +
        '</span></div><div class="ev">' + (ev.reading === "state" ? "<b>" + esc(ev.value) + "</b>" : "<b>" + esc(ev.reading) + ":</b> " + esc(ev.value)) + '</div><div class="faint go">' + ic("chevron-right", "sm") + "</div></a>";
    }
    function passes(ev) {
      var re = filterRe();
      if (re && !re.test(ev.name + " " + ev.reading + ": " + ev.value)) return false;
      if (chip === "room" && !roomDevs[ev.name]) return false;
      if (chip === "changes" && !ev.changed) return false;
      return true;
    }
    function lineHtml(l) {
      var p = logLevel(l);
      return '<div class="fhth-ln' + (ltab !== "live" ? " full" : "") + '"><span class="faint">' + esc(p.time) + '</span><span class="fhth-lvl l' + p.level + '">' + p.level + '</span><span class="x">' + esc(p.text) + "</span></div>";
    }
    function draw() {
      if (ltab === "live") {
        var evs = S.events.filter(passes).slice(0, 300);
        list.innerHTML = evs.length ? evs.map(function (ev) { return evHtml(ev, false); }).join("") : '<div class="fhth-empty">' + esc(t("noEvents")) + "</div>";
      } else {
        var re = filterRe();
        var lines = logLines.filter(function (l) { return (ltab !== "warn" || logLevel(l).level <= 2) && (!re || re.test(l)); }).slice().reverse();
        list.innerHTML = lines.length ? lines.map(lineHtml).join("") : '<div class="fhth-empty">–</div>';
      }
    }
    function loadLog() {
      module("log", { lines: 400 }).then(function (res) {
        logLines = (res && res.lines) || [];
        var warn = logLines.filter(function (l) { return logLevel(l).level <= 2; }).length;
        q(".fhth-warncount", box).textContent = warn || "";
        q(".fhth-minilog", box).innerHTML = logLines.slice(-3).reverse().map(function (l) {
          var p = logLevel(l);
          return '<div class="fhth-ln"><span class="faint">' + esc(p.time) + '</span><span class="fhth-lvl l' + p.level + '">' + p.level + '</span><span class="x">' + esc(p.text) + "</span></div>";
        }).join("") || '<div class="fhth-empty">–</div>';
        if (ltab !== "live") draw();
      });
    }
    S.eventListeners.push(function (ev) {
      if (paused || ltab !== "live" || !passes(ev)) return;
      var empty = q(".fhth-empty", list);
      if (empty) empty.remove();
      list.insertAdjacentHTML("afterbegin", evHtml(ev, true));
      var first = list.firstElementChild;
      setTimeout(function () { if (first) first.classList.remove("new"); }, 2500);
      while (list.children.length > 300) list.lastElementChild.remove();
    });
    draw();
    loadLog();
    cmd("{AttrVal('global','verbose',3)}").then(function (v) { q(".fhth-verbose", box).textContent = /^\d$/.test(String(v).trim()) ? String(v).trim() : "3"; });
    box.addEventListener("input", function (e) { if (e.target.matches("[data-lf]")) draw(); });
    box.addEventListener("click", function (e) {
      var tb = e.target.closest("[data-ltab]");
      if (tb) { ltab = tb.getAttribute("data-ltab"); qa("[data-ltab]", box).forEach(function (b) { b.classList.toggle("on", b === tb); }); if (ltab !== "live") { loadLog(); } draw(); return; }
      var c = e.target.closest("[data-lchip]");
      if (c) { chip = c.getAttribute("data-lchip"); qa("[data-lchip]", box).forEach(function (b) { b.classList.toggle("active", b === c); }); draw(); return; }
      var p = e.target.closest("[data-lpause]");
      if (p) { paused = !paused; p.innerHTML = ic(paused ? "play" : "pause", "sm") + " " + esc(paused ? t("resume") : t("pause")); if (!paused) draw(); }
      var u = e.target.closest("[data-fix]");
      if (u) { input.value = u.getAttribute("data-fix"); input.focus(); }
    });
    // command line
    var consoleBox = q(".fhth-console", box), input = q(".fhth-cmdline input", box), complete = q(".fhth-complete", box);
    var history = [];
    try { history = JSON.parse(sessionStorage.getItem("fhthHistory") || "[]"); } catch (e) { history = []; }
    var hpos = history.length, comps = [], csel = 0;
    function addOut(htmlText) { consoleBox.insertAdjacentHTML("beforeend", htmlText); consoleBox.scrollTop = consoleBox.scrollHeight; }
    function drawComps() {
      complete.innerHTML = comps.slice(0, 6).map(function (c, i) {
        return '<button class="fhth-palitem' + (i === csel ? " sel" : "") + '" data-c="' + i + '" style="padding:6px 10px !important"><span class="mono">' + esc(c.title) + '</span><span class="faint" style="font-size:12px;margin-left:auto">' + esc(c.sub || "") + "</span></button>";
      }).join("");
    }
    var suggest = debounce(function () {
      var text = input.value;
      if (!text.trim()) { comps = []; drawComps(); return; }
      module("query", { q: text }).then(function (res) {
        comps = ((res && res.results) || []).filter(function (r) { return r.kind === "complete"; });
        csel = 0; drawComps();
      });
    }, 150);
    function runLine() {
      var c = input.value.trim();
      if (!c) return;
      history.push(c);
      history = history.slice(-50);
      try { sessionStorage.setItem("fhthHistory", JSON.stringify(history)); } catch (e) { /* full */ }
      hpos = history.length;
      input.value = "";
      comps = []; drawComps();
      addOut('<div style="margin-top:8px"><span class="p">fhem&gt;</span> ' + esc(c) + "</div>");
      var start = Date.now();
      cmd(c).then(function (res) {
        res = String(res || "").replace(/\s+$/, "");
        if (!res) { addOut('<div class="ok">' + esc(t("done", { ms: Date.now() - start })) + "</div>"); return; }
        if (isError(res)) {
          var hint = "";
          var m = res.match(/choose one of\s+(.*)$/i) || res.match(/one of\s*:?\s*(.*)$/i);
          var bad = c.split(/\s+/)[2] || c.split(/\s+/)[1];
          if (m && bad) {
            var best = null, bestD = 99;
            m[1].split(/[\s,]+/).forEach(function (w) { w = w.split(":")[0]; var d = levenshtein(bad, w); if (d < bestD) { bestD = d; best = w; } });
            if (best && bestD <= 3) {
              var fixed = c.replace(bad, best);
              hint = " " + t("didYouMean", { w: '<u data-fix="' + esc(fixed) + '">' + esc(best) + "</u>" });
            }
          }
          addOut('<div class="er">✗ ' + esc(res.length > 600 ? res.slice(0, 600) + " …" : res) + hint + "</div>");
        } else addOut('<div class="o">' + esc(res) + "</div>");
      }, function (e) { addOut('<div class="er">✗ ' + esc(whyText(e)) + "</div>"); });
    }
    input.addEventListener("input", suggest);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); runLine(); }
      else if (e.key === "Tab") { e.preventDefault(); if (comps[csel]) { input.value = comps[csel].go.fill; suggest(); } }
      else if (e.key === "ArrowDown" && comps.length) { e.preventDefault(); csel = Math.min(comps.length - 1, csel + 1); drawComps(); }
      else if (e.key === "ArrowUp" && comps.length) { e.preventDefault(); csel = Math.max(0, csel - 1); drawComps(); }
      else if (e.key === "ArrowUp" && history.length) { e.preventDefault(); hpos = Math.max(0, hpos - 1); input.value = history[hpos] || ""; }
      else if (e.key === "ArrowDown" && history.length) { e.preventDefault(); hpos = Math.min(history.length, hpos + 1); input.value = history[hpos] || ""; }
    });
    complete.addEventListener("click", function (e) { var b = e.target.closest("[data-c]"); if (b) { input.value = comps[+b.getAttribute("data-c")].go.fill; input.focus(); suggest(); } });
  }
  function themePreview(kind) {
    var L = { a: "#fff", b: "#f3f4f7", c: "#e3e6ec", x: "#3462f0" }, D = { a: "#151920", b: "#0d0f13", c: "#2a313c", x: "#6d8dff" };
    var col = function (p) {
      return '<div class="a" style="background:' + p.a + '"><i style="background:' + p.x + ';width:70%"></i><i style="background:' + p.c + '"></i><i style="background:' + p.c + ';width:80%"></i></div><div class="b" style="background:' + p.b + '">' +
        '<i style="background:' + p.a + '"></i><i style="background:' + p.a + '"></i><i style="background:' + p.a + '"></i><i style="background:' + p.a + '"></i></div>';
    };
    if (kind !== "auto") return '<div class="pv">' + col(kind === "light" ? L : D) + "</div>";
    return '<div class="pv">' + col(L) + '<div class="half">' + col(D) + "</div></div>";
  }
  var ACCENT_COLORS = { blue: "#3462f0", violet: "#7c5cff", teal: "#0d9488", green: "#16a34a", orange: "#ea580c", pink: "#db2777" };
  function renderSettings() {
    S.view = "settings";
    var editing = S.web;
    var box = mount({ crumbs: crumbs({ icon: "settings", items: ["<span>" + esc(t("settings")) + "</span>", esc(t("surface"))] }), phoneTitle: t("surface"), tab: "more" });
    var webs = [], webAttrs = {};
    function instOf(n) { return Object.assign({}, DEFAULTS, CFG.instances[n] || {}); }
    function save(n, values) {
      CFG.instances[n] = Object.assign(instOf(n), values);
      if (n === S.web) { S.inst = CFG.instances[n]; applyLook(S.inst); try { localStorage.setItem(CACHE_KEY, JSON.stringify({ name: n })); } catch (e) { /* full */ } }
      return setModule("settings", Object.assign({ instance: n }, values));
    }
    function link(href, icon, label, active) { return href ? navLink(href, icon, label, active) : ""; }
    function draw() {
      var inst = instOf(editing);
      var a = webAttrs[editing] || {};
      var hidden = String(a.hiddenroom || "").split(",").filter(Boolean);
      var order = S.rooms.map(function (r) { return r.name; });
      var notif = findType("fhempy", "notifications"), bindings = findType("BindingsIo"), backup = findType("fhempy", "github_backup");
      box.innerHTML = pageHead(t("settings"), esc(t("surfaceFor", { w: "" })) + '<span class="mono">' + esc(editing) + "</span>",
        webs.length > 1 ? '<label class="fhth-input" style="flex:none;min-width:180px">' + ic("monitor", "sm") + '<select class="fhth-field" data-s="web" style="border:0!important;background:transparent!important;padding:7px 0!important">' + webs.map(function (w) { return '<option value="' + esc(w.name) + '"' + (w.name === editing ? " selected" : "") + ">" + esc(w.name) + (w.port ? " (Port " + esc(w.port) + ")" : "") + "</option>"; }).join("") + "</select></label>" : "") +
        '<div class="fhth-setwrap"><div class="fhth-subnav">' + navLink(fhemUrl("#fresh-settings"), "palette", t("surface"), true) +
        link(fhemUrl("?detail=" + encodeURIComponent(editing)), "lock", t("access")) + link(notif && fhemUrl("?detail=" + encodeURIComponent(notif.name)), "bell", t("notifications")) +
        link(bindings && fhemUrl("?detail=" + encodeURIComponent(bindings.name)), "house-plug", t("fhempyModules")) + link(fhemUrl("?cmd=" + encodeURIComponent("update check") + "&fresh_ui=off"), "download", t("updates")) +
        link(backup && fhemUrl("?detail=" + encodeURIComponent(backup.name)), "shield-check", t("backup")) + link(fhemUrl("?detail=global"), "cpu", t("system")) +
        '<button class="fhth-nav" data-s="keys" style="width:100%">' + ic("keyboard") + ' <span class="t">' + esc(t("shortcuts")) + "</span></button></div><div>" +
        '<div class="fhth-card fhth-setsec"><h2>' + esc(t("look")) + '</h2><div class="desc">' + esc(t("lookDesc")) + '</div><div class="fhth-themes">' +
        ["light", "dark", "auto"].map(function (k) { return '<button class="fhth-thm' + (inst.theme === k ? " on" : "") + '" data-theme="' + k + '">' + themePreview(k) + '<div class="cap">' + ic(k === "light" ? "sun" : k === "dark" ? "moon" : "sun-moon", "sm") + " " + esc(t(k)) + '<span class="fhth-radio' + (inst.theme === k ? " on" : "") + '"></span></div></button>'; }).join("") + "</div>" +
        '<div style="margin-top:16px"><div class="fhth-optrow"><div class="fhth-lbl">' + esc(t("accent")) + '</div><div class="fhth-swatches">' +
        Object.keys(ACCENT_COLORS).map(function (c) { return '<button class="fhth-sw' + (inst.accent === c ? " on" : "") + '" data-accent="' + c + '" title="' + c + '" style="background:' + ACCENT_COLORS[c] + '"></button>'; }).join("") + "</div></div>" +
        '<div class="fhth-optrow"><div class="fhth-lbl">' + esc(t("density")) + "<small>" + esc(t("densityHint")) + '</small></div><div class="fhth-segm"><button class="' + (inst.density === "comfortable" ? "on" : "") + '" data-density="comfortable">' + esc(t("comfortable")) + '</button><button class="' + (inst.density === "compact" ? "on" : "") + '" data-density="compact">' + esc(t("compact")) + "</button></div></div></div></div>" +
        '<div class="fhth-card fhth-setsec"><h2>' + esc(t("navigation")) + '</h2><div class="desc">' + esc(t("navDesc")) + '</div><div class="fhth-optrow"><div class="fhth-lbl">' + esc(t("startPage")) + '</div><label class="fhth-input" style="flex:none;min-width:200px">' + ic("house", "sm") +
        '<select class="fhth-field" data-s="start" style="border:0!important;background:transparent!important;padding:7px 0!important"><option value="">' + esc(t("overview")) + "</option>" + order.map(function (r) { return '<option value="' + esc(r) + '"' + (a.defaultRoom === r ? " selected" : "") + ">" + esc(r) + "</option>"; }).join("") + "</select></label></div>" +
        '<div class="fhth-roomlist" style="margin-top:6px">' + order.concat(hidden.filter(function (h) { return order.indexOf(h) < 0; })).map(function (r) {
          var hid = hidden.indexOf(r) >= 0;
          return '<div class="rr' + (hid ? " hidden-room" : "") + '" draggable="true" data-room="' + esc(r) + '"><span class="g">' + ic("grip-vertical", "sm") + "</span>" + ic(roomIcon(r), "sm") + " " + esc(r) + '<span class="faint" style="margin-left:auto;font-size:12px">' + (hid ? esc(t("hidden")) : esc(t("devicesN", { n: roomCount(r) || 0 }))) + '</span><button class="faint" data-hide="' + esc(r) + '">' + ic(hid ? "eye-off" : "eye", "sm") + "</button></div>";
        }).join("") + "</div></div>" +
        '<div class="fhth-card fhth-setsec"><h2>' + esc(t("theme")) + '</h2><div class="fhth-optrow"><div class="fhth-lbl">' + esc(t("themeOn")) + "<small>" + esc(t("themeOnHint")) + '</small></div><button class="fhth-toggle' + (inst.enabled ? " on" : "") + '" data-s="enabled"></button></div>' +
        '<div class="fhth-info">' + ic("info", "sm") + "<div>" + esc(t("themeInfo", { d: DEV })) + "</div></div></div>" +
        "</div></div>";
    }
    function saveOrder() {
      var names = qa(".fhth-roomlist .rr", box).map(function (r) { return r.getAttribute("data-room"); });
      run("attr " + editing + " sortRooms " + names.map(function (n) { return n.replace(/ /g, "#"); }).join(" "), true);
    }
    jsonlist("TYPE=FHEMWEB TEMPORARY DEF sortRooms hiddenroom defaultRoom").then(function (res) {
      res.filter(function (r) { return !(r.Internals || {}).TEMPORARY; }).forEach(function (r) {
        webs.push({ name: r.Name, port: String((r.Internals || {}).DEF || "").split(" ")[0] });
        webAttrs[r.Name] = r.Attributes || {};
      });
      draw();
    });
    draw();
    box.addEventListener("click", function (e) {
      var b;
      if ((b = e.target.closest("[data-theme]"))) { save(editing, { theme: b.getAttribute("data-theme") }); draw(); }
      else if ((b = e.target.closest("[data-accent]"))) { save(editing, { accent: b.getAttribute("data-accent") }); draw(); }
      else if ((b = e.target.closest("[data-density]"))) { save(editing, { density: b.getAttribute("data-density") }); draw(); }
      else if ((b = e.target.closest("[data-s=enabled]"))) {
        var off = b.classList.contains("on");
        save(editing, { enabled: !off }).then(function () { if (editing === S.web && off) location.href = fhemUrl(""); else draw(); });
      } else if ((b = e.target.closest("[data-hide]"))) {
        var r = b.getAttribute("data-hide");
        var a = webAttrs[editing] = webAttrs[editing] || {};
        var hidden = String(a.hiddenroom || "").split(",").filter(Boolean);
        var i = hidden.indexOf(r);
        if (i >= 0) hidden.splice(i, 1); else hidden.push(r);
        a.hiddenroom = hidden.join(",");
        run(hidden.length ? "attr " + editing + " hiddenroom " + a.hiddenroom : "deleteattr " + editing + " hiddenroom", true).then(draw);
      } else if ((b = e.target.closest("[data-s=keys]"))) {
        var rows = t("shortcutsList").map(function (k) { return '<div class="fhth-optrow"><div class="fhth-lbl">' + esc(k[1]) + '</div><span class="fhth-kbd" style="margin:0">' + esc(k[0]) + "</span></div>"; }).join("");
        var o = overlay('<div class="fhth-dialog"><h2>' + ic("keyboard", "sm") + " " + esc(t("shortcuts")) + "</h2><div>" + rows + '</div><div class="foot"><button class="fhth-btn primary" data-close>' + esc(t("ok")) + "</button></div></div>");
        q("[data-close]", o.el).addEventListener("click", o.close);
      }
    });
    box.addEventListener("change", function (e) {
      if (e.target.matches("[data-s=web]")) { editing = e.target.value; draw(); }
      if (e.target.matches("[data-s=start]")) {
        var v = e.target.value;
        (webAttrs[editing] = webAttrs[editing] || {}).defaultRoom = v;
        run(v ? "attr " + editing + " defaultRoom " + v : "deleteattr " + editing + " defaultRoom", true).then(function () { toast(t("saveDone")); });
      }
    });
    var dragging = null;
    box.addEventListener("dragstart", function (e) { var r = e.target.closest(".rr"); if (r) { dragging = r; r.classList.add("drag"); e.dataTransfer.effectAllowed = "move"; try { e.dataTransfer.setData("text/plain", r.getAttribute("data-room")); } catch (x) { /* IE */ } } });
    box.addEventListener("dragover", function (e) {
      var r = e.target.closest(".rr");
      if (!dragging || !r || r === dragging) return;
      e.preventDefault();
      var rect = r.getBoundingClientRect();
      r.parentNode.insertBefore(dragging, e.clientY > rect.top + rect.height / 2 ? r.nextSibling : r);
    });
    box.addEventListener("dragend", function () { if (dragging) { dragging.classList.remove("drag"); dragging = null; saveOrder(); } });
    // touch: drag with the grip
    box.addEventListener("touchstart", function (e) { var g = e.target.closest(".rr .g"); if (g) { dragging = g.closest(".rr"); dragging.classList.add("drag"); } }, { passive: true });
    box.addEventListener("touchmove", function (e) {
      if (!dragging) return;
      e.preventDefault();
      var touch = e.touches[0];
      var over = document.elementFromPoint(touch.clientX, touch.clientY);
      var r = over && over.closest(".rr");
      if (r && r !== dragging) { var rect = r.getBoundingClientRect(); r.parentNode.insertBefore(dragging, touch.clientY > rect.top + rect.height / 2 ? r.nextSibling : r); }
    }, { passive: false });
    box.addEventListener("touchend", function () { if (dragging) { dragging.classList.remove("drag"); dragging = null; saveOrder(); } });
  }
  function renderClassic(content) {
    S.view = "classic";
    var title = document.title || "FHEM";
    var c = S.cmd ? String(S.cmd) : "";
    var box = mount({ crumbs: crumbs({ icon: "terminal", items: [esc(c || title)] }), phoneTitle: c || title, classic: true, wide: true });
    var card = el("div", { "class": "fhth-card fhth-classic" });
    box.appendChild(card);
    card.appendChild(content);
    content.classList.remove("fhth-keep-hidden");
    content.style.display = "block";
  }

  /* ---------- save with a look at the changes first ---------- */
  function saveDialog() {
    var o = overlay('<div class="fhth-dialog fhth-savedlg"><h2>' + ic("save", "sm") + " " + esc(t("saveTitle")) + '</h2><div class="fhth-savebody"><div class="fhth-empty">' + esc(t("saveLoading")) +
      '</div></div><div class="foot"><button class="fhth-btn" data-r="0">' + esc(t("cancel")) + '</button><button class="fhth-btn primary" data-r="1">' + ic("save", "sm") + " " + esc(t("saveNow")) + "</button></div></div>");
    var body = q(".fhth-savebody", o.el);
    o.el.addEventListener("click", function (e) {
      var b = e.target.closest("[data-r]");
      if (!b) return;
      o.close();
      if (b.getAttribute("data-r") === "1") run("save", true).then(function (out) { toast(out && isError(out) ? out : t("saveDone"), isError(out)); deviceList(true); });
    });
    module("savepreview").then(function (res) {
      if (!res || res.error) { body.innerHTML = '<div class="fhth-empty">' + esc((res && res.error) || t("error")) + "</div>"; return; }
      var file = res.file || "fhem.cfg";
      var html = "";
      if (res.changes && res.changes.length)
        html += '<div class="fhth-savesec"><h3>' + esc(t("saveLast")) + '</h3><pre class="fhth-code">' + res.changes.map(esc).join("\n") + "</pre></div>";
      if (res.configdb) html += '<div class="fhth-info">' + ic("info", "sm") + "<div>" + esc(t("saveDb")) + "</div></div>";
      else if (res.diff && res.diff.length) {
        html += '<div class="fhth-savesec"><h3>' + esc(t("saveDiff", { f: file })) + '</h3><pre class="fhth-code fhth-diff">' + res.diff.map(function (l) {
          var c = l.charAt(0) === "+" ? "add" : l.charAt(0) === "-" ? "del" : l.indexOf("@@") === 0 ? "hunk" : "";
          var tag = c === "add" ? '<em>' + esc(t("added")) + "</em>" : c === "del" ? '<em>' + esc(t("removed")) + "</em>" : "";
          return '<span class="' + c + '">' + (c === "hunk" ? "⋯" : esc(l)) + tag + "</span>";
        }).join("") + (res.more ? "<span>" + esc(t("moreLines", { n: res.more })) + "</span>" : "") + "</pre></div>";
      } else if (res.changes && res.changes.length) html += '<div class="fhth-info">' + ic("info", "sm") + "<div>" + esc(t("saveDiffNone", { f: file })) + "</div></div>";
      if (!html) html = '<div class="fhth-empty">' + esc(t("saveNoChanges")) + "</div>";
      else html = '<div class="desc">' + esc(t("saveIntro", { f: file })) + "</div>" + html;
      body.innerHTML = html;
    });
  }

  /* ---------- global keys and actions ---------- */
  var gPressed = 0;
  function onKey(e) {
    var tag = (e.target.tagName || "").toLowerCase();
    var typing = tag === "input" || tag === "textarea" || tag === "select" || e.target.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K")) {
      e.preventDefault(); e.stopImmediatePropagation(); openPalette(); return;
    }
    if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "/") { e.preventDefault(); e.stopImmediatePropagation(); openPalette(); return; }
    if (e.key === ">") { e.preventDefault(); e.stopImmediatePropagation(); openPalette(">"); return; }
    if (e.key === "g") { gPressed = Date.now(); return; }
    if (Date.now() - gPressed < 1200) {
      if (e.key === "r") go(fhemUrl("#fresh-rooms"));
      if (e.key === "l") go(fhemUrl("#fresh-log"));
      if (e.key === "s") go(fhemUrl("#fresh-start"));
      gPressed = 0;
    }
  }
  function onClick(e) {
    var a = e.target.closest("[data-act]");
    if (!a || !app || !app.contains(a) || a.closest("[data-dev]")) return;
    var act = a.getAttribute("data-act");
    if (act === "palette") openPalette();
    else if (act === "roommenu") popMenu(a, [
      { icon: viewMode() === "rows" ? "layout-grid" : "menu", label: t(viewMode() === "rows" ? "viewCards" : "viewRows"), fn: function () { setViewMode(viewMode() === "rows" ? "cards" : "rows"); show(0); } },
      { icon: "pencil", label: t("arrange"), fn: function () { if (S.arrange) S.arrange(); } }
    ]);
    else if (act === "add") addDialog();
    else if (act === "save") saveDialog();
    else if (act === "morerooms") { var m = q(".fhth-more-rooms", app); if (m) m.classList.toggle("open"); }
    else if (act === "cycletheme") {
      var order = ["auto", "light", "dark"];
      var next = order[(order.indexOf(S.inst.theme) + 1) % 3];
      S.inst.theme = next;
      CFG.instances[S.web] = Object.assign({}, S.inst);
      applyLook(S.inst);
      toast(t("look") + ": " + t(next));
      setModule("settings", { instance: S.web, theme: next });
    }
  }

  /* ---------- routing ---------- */
  function route(content) {
    S.visit++;
    S.listeners = [];
    S.eventListeners = [];
    S.timers.forEach(clearInterval);
    S.timers = [];
    S.redraw = S.onPageClick = S.arrange = S.drag = null;
    routeTo(content);
    listen(S.view === "log" ? ".*" : homeFilter());
    Net.draw();
  }
  function routeTo(content) {
    var hash = location.hash.replace(/^#/, "");
    var page = hash.indexOf("fresh-") === 0 ? hash.slice(6).split("/")[0] : "";
    var pages = { start: renderStart, favorites: renderFavorites, rooms: renderRoomsPhone, more: renderMorePhone, log: renderLog, settings: renderSettings, automations: renderAutomations, charts: renderCharts };
    if (pages[page]) { pages[page](); return; }
    if (S.cmd) { renderClassic(content); return; }
    if (S.detail) { S.view = "device"; renderDevice(content); return; }
    if (S.room === "all") { renderAll(content); return; }
    if (S.room) { S.view = "room"; S.home = S.room; try { localStorage.setItem("fhthLastRoom", S.room); } catch (e) { /* full */ } renderRoom(content); return; }
    if (!content || !content.textContent.trim() || q(".roomoverview", content) === null) { renderStart(); return; }
    renderClassic(content);
  }
  /* phone: swipe to the next room */
  function bindSwipe() {
    var x = 0, y = 0, from = null;
    document.addEventListener("touchstart", function (e) {
      from = null;
      if (S.view !== "room" || e.touches.length !== 1 || !e.target.closest || !e.target.closest(".fhth-content") || e.target.closest("input, .embed, .fhth-scenes, .arranging")) return;
      from = e.target; x = e.touches[0].clientX; y = e.touches[0].clientY;
    }, { passive: true });
    document.addEventListener("touchend", function (e) {
      if (!from || !e.changedTouches.length) return;
      var dx = e.changedTouches[0].clientX - x, dy = e.changedTouches[0].clientY - y, list = homeRooms().map(function (r) { return r.name; }), i = list.indexOf(S.room);
      from = null;
      if (i < 0 || Math.abs(dx) < 80 || Math.abs(dy) > Math.abs(dx) / 2) return;
      var next = list[i + (dx < 0 ? 1 : -1)];
      if (next) go(roomUrl(next));
    }, { passive: true });
  }

  function start() {
    var body = document.body;
    S.web = body.getAttribute("data-webName") || "";
    S.csrf = body.getAttribute("fwcsrf") || "";
    S.inst = Object.assign({}, DEFAULTS, CFG.instances[S.web] || {});
    try { localStorage.setItem(CACHE_KEY, JSON.stringify({ name: S.web })); } catch (e) { /* full */ }
    var content = q("#content");
    if (!S.inst.enabled || !content && !q("#menu")) {
      html.classList.remove("fhth", "fhth-boot", "fhth-dark");
      cssLink.remove();
      return;
    }
    applyLook(S.inst);
    if (darkQuery && darkQuery.addEventListener) darkQuery.addEventListener("change", function () { applyLook(S.inst); });
    if (phoneQuery.addEventListener) phoneQuery.addEventListener("change", function () { if (app) adoptTools(); });
    S.room = urlParams.get("room") || (content && content.getAttribute("room")) || "";
    S.detail = urlParams.get("detail") || "";
    S.cmd = urlParams.get("cmd") || "";
    // a command in the url (e.g. after a set link) shows the room/device it came from
    if (S.cmd && /^(set|setreading|attr|deleteattr|setstate)\s/.test(S.cmd) && (S.room || S.detail)) S.cmd = "";
    if (S.cmd && content && q(".roomoverview", content)) S.cmd = "";
    if (typeof FW_widgets === "object") FW_widgets.fhth = { updateLine: onLine };
    classicData();
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("click", onClick);
    document.addEventListener("click", function (e) { if (S.onPageClick) S.onPageClick(e); });
    // command links of devStateIcon run in the background instead of reloading the page
    document.addEventListener("click", function (e) {
      var a = e.target.closest(".fhth-dsi a[href]");
      if (!a) return;
      var params = new URL(a.getAttribute("href"), location.href).searchParams, command = "";
      params.forEach(function (v, k) { if (!command && /^cmd(\.|$)/.test(k)) command = v; });
      if (!command) return;
      e.preventDefault();
      e.stopPropagation();
      run(command, true);
    }, true);
    document.addEventListener("click", onLink);
    window.addEventListener("popstate", onBack);
    window.addEventListener("pagehide", House.store);
    if (history.scrollRestoration) history.scrollRestoration = "manual";
    bindSwipe();
    // the f18 colour sheet (links, svg fill with !important) would override the theme
    var muteF18 = function () { qa("style#f18_css").forEach(function (st) { st.media = "not all"; }); };
    muteF18();
    if (window.MutationObserver) new MutationObserver(muteF18).observe(document.head, { childList: true });
    // f18 makes every link 20px high on touch screens
    var unTouch = function () { if (body.classList.contains("touch")) body.classList.remove("touch"); };
    unTouch();
    if (window.MutationObserver) new MutationObserver(unTouch).observe(body, { attributes: true, attributeFilter: ["class"] });
    var shown = false;
    var first = function () {
      if (shown) return;
      shown = true;
      try { route(content); } catch (e) { if (window.console) console.error("fresh_ui", e); }
      if (history.state && history.state.fhthY) window.scrollTo(0, history.state.fhthY);
      html.classList.add("fhth-ready");
      clearTimeout(bootTimer);
      html.classList.remove("fhth-boot");
    };
    Net.start();
    // the picture of the last visit at once, the values of FHEM a moment later
    if (House.restore()) first();
    House.load(first).then(first, first);
    S.houseListeners.push(function (changed) {
      if (!shown) return;
      if (S.view !== "log") listen(homeFilter());
      if (!changed) return;
      drawSide();
      if (S.redraw) S.redraw();
      else if (S.view === "room" && !q(".arranging", app) && !S.drag && !app.querySelector("#content") && canShow(new URL(location.href))) show(window.scrollY);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
