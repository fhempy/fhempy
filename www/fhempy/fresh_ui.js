/* Fresh UI (fhempy module fresh_ui).
   FHEMWEB loads this script on every page as extension (FWEXT). It draws a
   new layout around the page FHEMWEB delivered: sidebar, rooms as cards,
   device pages with tabs, command bar (Ctrl+K), event monitor and settings.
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
  var CSS_HASH = "c6bc5a9227";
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
  var phoneQuery = window.matchMedia ? window.matchMedia("(max-width: 760px)") : { matches: false };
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
      addDevice: "Gerät hinzufügen", save: "Änderungen speichern", copied: "Kopiert", copyFailed: "Kopieren nicht möglich, bitte markieren und Strg+C drücken", moreRooms: "Weitere", connected: "fhempy verbunden",
      updated: "zuletzt aktualisiert {n}", arrange: "Anordnen", lightsOn: "Lichter an", window: "Fenster",
      open: "offen", closed: "zu", allOff: "Alles aus", on: "Ein", off: "Aus", heating: "Heizt", target: "Soll",
      sections: { light: "Licht", "switch": "Schalter & Steckdosen", blind: "Beschattung", thermostat: "Klima",
        sensor: "Sensoren", contact: "Fenster & Türen", media: "Medien", automation: "Automationen",
        embed: "Diagramme & Ansichten", scene: "Szenen", generic: "Weitere Geräte", lock: "Schlösser",
        presence: "Anwesenheit", motion: "Bewegung", fan: "Lüfter" },
      openPct: "{n} % offen", playing: "Spielt", paused: "Pausiert", embedNote: "{t} aus FHEM, unverändert eingebettet",
      control: "Steuerung", allCmds: "Alle Befehle", allCmdsHint: "Klick füllt die Befehlszeile", run: "Ausführen",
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
      noCharts: "Keine Diagramme (SVG) gefunden.", connectedPill: "verbunden", disconnectedPill: "getrennt",
      shortcutsList: [["Strg K", "Befehlsleiste öffnen"], ["/", "Befehlsleiste öffnen"], [">", "FHEM-Befehl in der Befehlsleiste"],
        ["Tab", "Befehl vervollständigen"], ["Esc", "schließen"], ["g dann r", "Räume"], ["g dann l", "Ereignisse & Log"]],
      classicBack: "Fresh UI", moreMenu: "Mehr", deviceCount: "{n} Geräte · {m} Räume",
      greetingMorning: "Guten Morgen", greetingDay: "Hallo", greetingEvening: "Guten Abend", saveDone: "Gespeichert.",
      error: "Fehler", copyName: "Name der Kopie", hidden: "ausgeblendet",
      justNow: "gerade eben", agoS: "vor {n} s", agoM: "vor {n} Min.", agoH: "vor {n} Std.", agoD1: "vor 1 Tag", agoD: "vor {n} Tagen",
      arrangeHint: "Geräte und Bereiche mit der Maus oder dem Finger an ihren Platz ziehen. Ein Gerät in einen anderen Bereich ziehen setzt seine Gruppe.",
      arrangeDone: "Fertig", arrangeSaved: "Anordnung gespeichert.", arrangeNothing: "Nichts verändert.", newSection: "Neuer Bereich",
      newSectionName: "Name des Bereichs", dropHere: "Gerät hierher ziehen", moveUp: "Nach oben", moveDown: "Nach unten",
      quickCmds: "Schnellbefehle", stateIcons: "Status-Befehle", command: "Befehl", sortBy: "Sortieren nach {c}",
      saveTitle: "Änderungen speichern?", saveIntro: "Diese Änderungen sind noch nicht in {f} gespeichert:", saveNow: "Jetzt speichern",
      saveNoChanges: "Es gibt keine ungespeicherten Änderungen.", saveLast: "Letzte Befehle", saveDiff: "Unterschied zu {f}",
      saveDiffNone: "Die Datei {f} enthält schon alles, gespeichert wird nur der Zustand (Readings).", saveLoading: "Änderungen werden geladen …",
      saveDb: "Die Konfiguration liegt in configDB, ein Vergleich mit der Datei ist nicht möglich.", added: "neu", removed: "entfernt", moreLines: "… und {n} weitere Zeilen"
    },
    EN: {
      home: "Home", devices: "devices", device: "Device", search: "Search, command …", start: "Start", overview: "Overview",
      favorites: "Favorites", rooms: "Rooms", system: "System", allDevices: "All devices", automations: "Automations",
      events: "Events & log", charts: "Charts", settings: "Settings", more: "More", log: "Log",
      addDevice: "Add device", save: "Save changes", copied: "Copied", copyFailed: "Copying is not possible, please select the text and press Ctrl+C", moreRooms: "More", connected: "fhempy connected",
      updated: "updated {n}", arrange: "Arrange", lightsOn: "lights on", window: "Windows",
      open: "open", closed: "closed", allOff: "All off", on: "On", off: "Off", heating: "Heating", target: "Target",
      sections: { light: "Lights", "switch": "Switches & plugs", blind: "Blinds", thermostat: "Climate",
        sensor: "Sensors", contact: "Windows & doors", media: "Media", automation: "Automations",
        embed: "Charts & views", scene: "Scenes", generic: "More devices", lock: "Locks",
        presence: "Presence", motion: "Motion", fan: "Fans" },
      openPct: "{n} % open", playing: "Playing", paused: "Paused", embedNote: "{t} from FHEM, embedded as is",
      control: "Control", allCmds: "All commands", allCmdsHint: "A click fills the command line", run: "Run",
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
      noCharts: "No charts (SVG) found.", connectedPill: "connected", disconnectedPill: "disconnected",
      shortcutsList: [["Ctrl K", "Open the command bar"], ["/", "Open the command bar"], [">", "FHEM command in the command bar"],
        ["Tab", "Complete a command"], ["Esc", "Close"], ["g then r", "Rooms"], ["g then l", "Events & log"]],
      classicBack: "Fresh UI", moreMenu: "More", deviceCount: "{n} devices · {m} rooms",
      greetingMorning: "Good morning", greetingDay: "Hello", greetingEvening: "Good evening", saveDone: "Saved.",
      error: "Error", copyName: "Name of the copy", hidden: "hidden",
      justNow: "just now", agoS: "{n} s ago", agoM: "{n} min ago", agoH: "{n} h ago", agoD1: "1 day ago", agoD: "{n} days ago",
      arrangeHint: "Drag devices and sections to their place with the mouse or your finger. Dragging a device into another section sets its group.",
      arrangeDone: "Done", arrangeSaved: "Arrangement saved.", arrangeNothing: "Nothing changed.", newSection: "New section",
      newSectionName: "Name of the section", dropHere: "Drag a device here", moveUp: "Move up", moveDown: "Move down",
      quickCmds: "Quick commands", stateIcons: "State commands", command: "Command", sortBy: "Sort by {c}",
      saveTitle: "Save changes?", saveIntro: "These changes are not saved in {f} yet:", saveNow: "Save now",
      saveNoChanges: "There are no unsaved changes.", saveLast: "Last commands", saveDiff: "Difference to {f}",
      saveDiffNone: "The file {f} already holds everything, only the state (readings) is saved.", saveLoading: "Loading changes …",
      saveDb: "The configuration is kept in configDB, it can't be compared with a file.", added: "new", removed: "removed", moreLines: "… and {n} more lines"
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
  function timeOf(ts) {
    if (!ts) return "";
    var today = new Date().toISOString().slice(0, 10);
    var local = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    var day = String(ts).slice(0, 10);
    return day === today || day === local ? String(ts).slice(11, 19) : String(ts).slice(0, 16);
  }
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
  function toast(text, isErr) {
    var old = q(".fhth-toast");
    if (old) old.remove();
    var box = el("div", { "class": "fhth-toast" + (isErr ? " err" : "") });
    box.textContent = text;
    (q("#fhth") || document.body).appendChild(box);
    setTimeout(function () { box.remove(); }, isErr ? 6000 : 2600);
  }

  /* ---------- FHEMWEB access ---------- */
  var S = {
    web: "", inst: Object.assign({}, DEFAULTS), csrf: "", rooms: [], technical: [], extraLinks: [],
    devices: {}, listeners: [], list: null, view: "", room: "", detail: "", favorites: CFG.favorites.slice(),
    events: [], eventListeners: [], lastValues: {}, started: Date.now()
  };
  function fhemUrl(query) { return root + (query || ""); }
  function cmd(command) {
    var url = root + "?XHR=1&cmd=" + encodeURIComponent(command) + (S.csrf ? "&fwcsrf=" + encodeURIComponent(S.csrf) : "");
    return fetch(url, { method: "POST", credentials: "same-origin", headers: { "cache-control": "no-cache" } })
      .then(function (r) { return r.text(); });
  }
  function isError(text) {
    return /^(Unknown|Please define|Usage|.*not found|.*error|.*not a valid|.*Bad|.*no device|.*Undefined|.*choose one of|.*must)/i.test(String(text || "").trim());
  }
  function run(command, quiet) {
    return cmd(command).then(function (out) {
      out = String(out || "").trim();
      if (out && !quiet) toast(out.length > 400 ? out.slice(0, 400) + " …" : out, isError(out));
      return out;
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
  /* device list for sidebar counts, rooms of devices and the device table:
     only a few attributes of all devices, kept for a minute in the tab */
  function deviceList(force) {
    if (S.list && !force) return Promise.resolve(S.list);
    var key = "fhthList:" + location.port;
    if (!force) {
      try {
        var cached = JSON.parse(sessionStorage.getItem(key) || "null");
        if (cached && Date.now() - cached.time < 60000) { S.list = cached.list; return Promise.resolve(S.list); }
      } catch (e) { /* none */ }
    }
    return jsonlist(".* room alias group genericDeviceType TYPE STATE FHEMPYTYPE TEMPORARY").then(function (res) {
      var list = res.filter(function (d) { return !(d.Internals || {}).TEMPORARY; }).map(function (d) {
        var a = d.Attributes || {}, i = d.Internals || {};
        return { name: d.Name, room: a.room || "", alias: a.alias || "", group: a.group || "", gdt: a.genericDeviceType || "",
          type: i.TYPE || "", fhempy: i.FHEMPYTYPE || "", state: i.STATE || "" };
      });
      S.list = list;
      try { sessionStorage.setItem(key, JSON.stringify({ time: Date.now(), list: list })); } catch (e) { /* full */ }
      return list;
    });
  }
  function findType(type, fhempyType) {
    return (S.list || []).filter(function (d) { return d.type === type && (!fhempyType || d.fhempy === fhempyType); })[0];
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
    dev.type = dev.I.TYPE || "";
    dev.alias = dev.A.alias || dev.name;
    dev.kind = kindOf(dev);
    return dev;
  }
  function rv(dev, names) {
    for (var i = 0; i < names.length; i++) if (dev.R[names[i]] && dev.R[names[i]].v !== "") return dev.R[names[i]].v;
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
    var s = stateOf(dev).toLowerCase();
    if (/^(on|an|ein|true|yes|play|playing|dim|open|opened|home|present|active|1)\b/.test(s)) return true;
    if (/^(off|aus|false|no|stop|stopped|pause|paused|closed|absent|0)\b/.test(s)) return false;
    var d = dimSet(dev);
    if (d && !isNaN(num(rv(dev, [d])))) return num(rv(dev, [d])) > 0;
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
    if (!d || d.length < 3 || typeof d[0] !== "string" || d[0].indexOf("#FHEMWEB") === 0) return;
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
      } else dev.I.STATE = d[1];
      S.listeners.forEach(function (fn) { fn(name, reading); });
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
  function setLongpollFilter(filter) {
    document.body.setAttribute("longpollfilter", encodeURIComponent(filter));
    if (typeof FW_longpoll === "function") {
      try {
        // the old websocket would report its close as "Connection lost"
        // before FHEMWEB opened its channel the attribute is enough (it reads it on start)
        var old = window.FW_pollConn;
        if (old) {
          if ("onclose" in old) { old.onclose = null; old.onerror = null; old.onmessage = null; }
          FW_longpoll();
        }
      } catch (e) { /* none */ }
    }
  }
  function loadDevices(spec) {
    return jsonlist(spec).then(function (res) {
      var list = res.map(makeDevice);
      list.forEach(function (d) { S.devices[d.name] = d; });
      return list;
    });
  }
  function setCommand(dev, args) {
    return run("set " + dev.name + " " + args);
  }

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
  function roomCount(room) {
    if (!S.list) return "";
    var n = 0;
    S.list.forEach(function (d) { if (String(d.room).split(",").indexOf(room) >= 0) n++; });
    return n || "";
  }

  function navLink(href, icon, label, active, count, extra) {
    return '<a class="fhth-nav' + (active ? " active" : "") + '" href="' + esc(href) + '"' + (extra || "") + ">" + ic(icon) +
      ' <span class="t">' + esc(label) + "</span>" + (count !== undefined && count !== "" ? '<span class="cnt">' + esc(count) + "</span>" : "") + "</a>";
  }
  function sidebar() {
    var home = S.rooms.filter(function (r) { return !isTechnical(r.name); });
    var tech = S.rooms.filter(function (r) { return isTechnical(r.name); });
    var total = S.list ? S.list.length : "";
    var roomActive = function (r) { return S.view === "room" && S.room === r.name; };
    var anyTechActive = tech.some(roomActive);
    return '<aside class="fhth-side">' +
      '<a class="fhth-brand" href="' + esc(fhemUrl("#fresh-start")) + '"><div class="fhth-logo">F</div><div><b>FHEM</b><small>' + esc(t("home")) +
      (total ? " · " + total + " " + esc(t("devices")) : "") + "</small></div></a>" +
      '<button class="fhth-searchbtn" data-act="palette">' + ic("search", "sm") + " " + esc(t("search")) + ' <span class="fhth-kbd">' + (/Mac/.test(navigator.platform) ? "⌘ K" : "Strg K".replace("Strg", LANG === "DE" ? "Strg" : "Ctrl")) + "</span></button>" +
      navLink(fhemUrl("#fresh-start"), "house", t("start"), S.view === "start") +
      navLink(fhemUrl("#fresh-favorites"), "star", t("favorites"), S.view === "favorites", S.favorites.length || "") +
      '<div class="fhth-navlabel">' + esc(t("rooms")) + "</div>" +
      home.map(function (r) { return navLink(fhemUrl(r.href.replace(/^[^?]*/, "")), roomIcon(r.name), r.label, roomActive(r), roomCount(r.name)); }).join("") +
      (tech.length ? '<button class="fhth-nav" data-act="morerooms">' + ic(anyTechActive ? "chevron-down" : "chevron-right") + ' <span class="t">' + esc(t("moreRooms")) + '</span><span class="cnt">' + tech.length + "</span></button>" +
        '<div class="fhth-more-rooms' + (anyTechActive ? " open" : "") + '">' +
        tech.map(function (r) { return navLink(fhemUrl(r.href.replace(/^[^?]*/, "")), "layers", r.label, roomActive(r), roomCount(r.name)); }).join("") + "</div>" : "") +
      '<div class="fhth-navlabel">' + esc(t("system")) + "</div>" +
      navLink(fhemUrl("?room=all"), "layout-grid", t("allDevices"), S.view === "all", total) +
      navLink(fhemUrl("#fresh-automations"), "workflow", t("automations"), S.view === "automations", automationCount()) +
      navLink(fhemUrl("#fresh-log"), "activity", t("events"), S.view === "log") +
      navLink(fhemUrl("#fresh-charts"), "chart-line", t("charts"), S.view === "charts") +
      navLink(fhemUrl("#fresh-settings"), "settings", t("settings"), S.view === "settings") +
      '<div class="grow"></div>' +
      '<button class="fhth-save fhth-keep-hidden" data-act="save">' + ic("save", "sm") + " " + esc(t("save")) + "</button>" +
      '<div class="fhth-status"><span class="fhth-dot"></span> FHEM · ' + esc(t("connected")) + "</div>" +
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
    return '<div class="fhth-phtop"><div class="ttl">' + esc(title) + '</div><div class="sp"></div>' + (extra || "") +
      '<div class="fhth-tools-slot"></div></div>';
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
    releaseTools();
    app.innerHTML = '<div class="fhth-app">' + sidebar() + '<div class="fhth-main">' + topbar(opts.crumbs) +
      phoneTop(opts.phoneTitle || "", opts.phoneExtra) + (opts.beforeContent || "") +
      '<div class="fhth-content' + (opts.wide ? " wide" : "") + (opts.classic ? " classic-wrap" : "") + '"></div></div></div>' + tabbar(phoneTab);
    adoptTools();
    watchSave();
    return q(".fhth-content", app);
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
  /* the page is drawn anew: give the buttons back first, else they are lost with the old page */
  function releaseTools() {
    var bar = q("#fhempyTools");
    if (bar) qa(".fhth-tools-slot > button", app).forEach(function (b) { bar.appendChild(b); });
  }
  var saveObserver = null;
  function watchSave() {
    var check = q("#saveCheck");
    var btn = q(".fhth-save", app);
    if (!check || !btn) return;
    var update = function () { btn.classList.toggle("fhth-keep-hidden", check.style.visibility === "hidden" || getComputedStyle(check).visibility === "hidden"); };
    update();
    if (saveObserver) saveObserver.disconnect();
    saveObserver = new MutationObserver(update);
    saveObserver.observe(check, { attributes: true, attributeFilter: ["style", "class"] });
  }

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
      if (node && node.parentNode !== slot) slot.appendChild(node);
    });
  }
  function keepDsi(dev, cell) {
    if (!dev.A.devStateIcon || !cell || !cell.getAttribute("informId")) return;
    var box = el("div", { "class": "fhth-dsicell" });
    box.appendChild(cell);
    DSI[dev.name] = box;
  }

  /* ---------- device cards ---------- */
  function cardHtml(dev) {
    var k = dev.kind, on = isOn(dev), cls = "fhth-card fhth-dev", state = stateText(dev), body = "", right = "";
    var name = esc(dev.alias);
    if (k === "light" || k === "switch") {
      if (on) cls += " on";
      var d = dimSet(dev);
      var val = d ? num(rv(dev, [d])) : NaN;
      state = on ? t("on") + (!isNaN(val) ? " · " + fmtNum(val, 0) + " %" : "") : t("off");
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
      var webCmd = String(dev.A.webCmd || "").split(":").filter(Boolean).slice(0, 3);
      if (webCmd.length) body = '<div class="cmds">' + webCmd.map(function (c) { return '<button class="fhth-mini-btn" data-act="cmd" data-cmd="' + esc(c) + '">' + esc(c) + "</button>"; }).join("") + "</div>";
    }
    body += dsiHtml(dev);
    if (!body) cls += " flat";
    return '<div class="' + cls + '" data-dev="' + esc(dev.name) + '"><div class="row"><div class="ic">' + ic(iconOf(dev)) + '</div><div class="txt"><div class="name">' + name +
      '</div><div class="state">' + esc(state) + "</div></div>" + (right ? (right.indexOf("fhth-toggle") >= 0 ? right : '<div class="right">' + right + "</div>") : "") + "</div>" + body + "</div>";
  }
  function embedCard(dev, node) {
    var card = el("div", { "class": "fhth-card fhth-dev embed", "data-dev": dev.name });
    card.innerHTML = '<div class="row"><h2>' + esc(dev.alias) + '</h2><div class="sp"></div><a class="fhth-btn sm ghost" href="' + esc(fhemUrl("?detail=" + encodeURIComponent(dev.name))) + '">' + ic("chevron-right", "sm") + "</a></div>" +
      '<div class="embedbox"></div><div class="fhth-embednote">' + ic("layers", "sm") + " " + esc(t("embedNote", { t: dev.type })) + "</div>";
    if (node) q(".embedbox", card).appendChild(node);
    return card;
  }
  /* clicks on cards: controls act, the rest opens the device */
  function bindCards(container, getDev) {
    container.addEventListener("click", function (e) {
      var card = e.target.closest("[data-dev]");
      if (!card || !container.contains(card)) return;
      var dev = getDev(card.getAttribute("data-dev"));
      if (!dev) return;
      var actEl = e.target.closest("[data-act]");
      if (card.classList.contains("embed")) return;
      // devStateIcon links of FHEMWEB run their command themselves
      if (e.target.closest(".fhth-dsi") && !actEl) return;
      if (actEl && card.contains(actEl)) {
        e.preventDefault();
        e.stopPropagation();
        var act = actEl.getAttribute("data-act");
        if (act === "toggle") {
          var on = isOn(dev);
          actEl.classList.toggle("on", !on);
          actEl.classList.add("busy");
          setCommand(dev, on ? "off" : "on").then(function () { actEl.classList.remove("busy"); });
        } else if (act === "cmd") {
          var c = actEl.getAttribute("data-cmd");
          if (c) setCommand(dev, c);
        } else if (act === "temp") {
          var setName = actEl.getAttribute("data-set");
          var rg = range(dev.sets[setName], { min: 5, step: 0.5, max: 30 });
          var cur = num(rv(dev, [setName]));
          if (isNaN(cur)) cur = 20;
          var next = Math.min(rg.max, Math.max(rg.min, cur + parseFloat(actEl.getAttribute("data-step")) * (rg.step || 0.5)));
          dev.R[setName] = { v: String(next), t: "" };
          rerenderCard(container, dev);
          setCommand(dev, setName + " " + next);
        } else if (act === "open") {
          location.href = fhemUrl("?detail=" + encodeURIComponent(dev.name));
        }
        return;
      }
      if (e.target.closest("input")) return;
      location.href = fhemUrl("?detail=" + encodeURIComponent(dev.name));
    });
    container.addEventListener("input", function (e) {
      if (!e.target.matches(".fhth-range")) return;
      var r = e.target;
      r.style.setProperty("--p", ((r.value - r.min) / (r.max - r.min) * 100) + "%");
    });
    container.addEventListener("change", function (e) {
      if (!e.target.matches(".fhth-range[data-act=dim]")) return;
      var card = e.target.closest("[data-dev]");
      var dev = card && getDev(card.getAttribute("data-dev"));
      if (dev) setCommand(dev, e.target.getAttribute("data-set") + " " + e.target.value);
    });
  }
  function rerenderCard(container, dev) {
    qa('[data-dev="' + (window.CSS && CSS.escape ? CSS.escape(dev.name) : dev.name) + '"]', container).forEach(function (card) {
      if (card.classList.contains("embed")) return;
      if (card.contains(document.activeElement) && document.activeElement.matches("input")) return;
      var tmp = el("div", {}, cardHtml(dev));
      var fresh = tmp.firstChild;
      card.replaceWith(fresh);
      placeDsi(fresh);
    });
  }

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
    if (dev.kind === "embed") return true;
    if (!tr) return false;
    var cell = tr.querySelector("td[informId]") || tr.cells[1];
    if (!cell) return false;
    return !!cell.querySelector("table, embed, iframe, canvas, object, .fhemWidget input[type=text], select") && dev.kind === "generic";
  }
  function summaryChips(devs) {
    var temps = [], hums = [], lights = 0, open = 0, contacts = 0, power = 0, hasPower = false;
    devs.forEach(function (d) {
      var tv = num(rv(d, d.kind === "thermostat" ? ["measured-temp", "temperature"] : ["temperature"]));
      if (!isNaN(tv) && (d.kind === "thermostat" || d.kind === "sensor")) temps.push(tv);
      var hv = num(rv(d, ["humidity"]));
      if (!isNaN(hv)) hums.push(hv);
      if (d.kind === "light" && isOn(d)) lights++;
      if (d.kind === "contact") { contacts++; if (isOpen(d)) open++; }
      var pw = num(rv(d, ["power"]));
      if (!isNaN(pw) && d.kind !== "generic" || (!isNaN(pw) && d.R.power)) { power += pw; hasPower = true; }
    });
    var avg = function (a) { return a.reduce(function (x, y) { return x + y; }, 0) / a.length; };
    var chips = [];
    if (temps.length) chips.push('<span class="fhth-chip">' + ic("thermometer", "sm") + " <b>" + fmtNum(avg(temps), 1) + " °C</b></span>");
    if (hums.length) chips.push('<span class="fhth-chip">' + ic("droplets", "sm") + " <b>" + fmtNum(avg(hums), 0) + " %</b></span>");
    if (devs.some(function (d) { return d.kind === "light"; })) chips.push('<span class="fhth-chip">' + ic("lightbulb", "sm") + " <b>" + lights + "</b> " + esc(t("lightsOn")) + "</span>");
    if (contacts) chips.push('<span class="fhth-chip' + (open ? " warn" : "") + '">' + ic(open ? "door-open" : "door-closed", "sm") + " " + esc(t("window")) + " <b>" + esc(open ? (open > 1 ? open + " " : "") + t("open") : t("closed")) + "</b></span>");
    if (hasPower) chips.push('<span class="fhth-chip">' + ic("zap", "sm") + " <b>" + fmtNum(power, 0) + " W</b></span>");
    return chips.join("");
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
    var onDevs = devs.filter(function (d) { return (d.kind === "light" || d.kind === "switch") && isOn(d); });
    if (onDevs.length >= 2 || (items.length && onDevs.length)) {
      items.push('<button class="fhth-scene" data-alloff="' + esc(onDevs.map(function (d) { return d.name; }).join(",")) + '"><span class="ic">' + ic("power") + "</span>" + esc(t("allOff")) + "</button>");
    }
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
  function renderRoom(content) {
    var room = S.room;
    var label = (S.rooms.filter(function (r) { return r.name === room; })[0] || {}).label || room;
    var rows = classicRows(content);
    var groupOrder = qa(".devType", content).map(function (d) { return linkText(d); });
    var pageEnd = pageEndParts(content);
    var names = Object.keys(rows).concat(pageEnd.order.filter(function (n) { return !rows[n]; }));
    var box = mount({ crumbs: crumbs({ icon: "house", items: ['<span>' + esc(t("rooms")) + "</span>", esc(label)] }), phoneTitle: label,
      beforeContent: '<div class="fhth-roomscroll">' + S.rooms.filter(function (r) { return !isTechnical(r.name); }).map(function (r) {
        return '<a class="fhth-chip' + (r.name === room ? " active" : "") + '" href="' + esc(fhemUrl("?room=" + encodeURIComponent(r.name))) + '">' + ic(roomIcon(r.name), "sm") + " " + esc(r.label) + "</a>";
      }).join("") + "</div>" });
    var loaded = Date.now();
    box.innerHTML = '<div class="fhth-pagehead room"><div><h1>' + esc(label) + '</h1><div class="sub">' + esc(t("devicesN", { n: names.length })) +
      ' · <span class="fhth-upd">' + esc(t("updated", { n: sinceText(0) })) + '</span></div></div><div class="sp"></div>' +
      '<div class="fhth-headtools"><button class="fhth-btn sm" data-ract="arrange">' + ic("pencil", "sm") + " " + esc(t("arrange")) + "</button></div></div>" +
      '<div class="fhth-chips summary"></div><div class="fhth-scenes-slot"></div><div class="fhth-sections"></div>';
    if (!names.length) {
      q(".fhth-sections", box).innerHTML = '<div class="fhth-card fhth-classic"></div>';
      q(".fhth-classic", box).appendChild(content);
      return;
    }
    loadDevices(names.join(",")).then(function (devs) {
      var byName = {};
      devs.forEach(function (d) { byName[d.name] = d; });
      devs = names.map(function (n) { return byName[n]; }).filter(Boolean);
      devs.forEach(function (d) { if (pageEnd.parts[d.name] || needsEmbed(d, rows[d.name])) d.kind = "embed"; });
      devs.forEach(function (d) { if (d.kind !== "embed" && rows[d.name]) keepDsi(d, rows[d.name].querySelector("td[informId]")); });
      var draw = function () {
        q(".fhth-chips.summary", box).innerHTML = summaryChips(devs);
        q(".fhth-scenes-slot", box).innerHTML = scenesRow(devs);
      };
      draw();
      var secBox = q(".fhth-sections", box);
      sectionsOf(devs, groupOrder).forEach(function (s) {
        var sec = el("div", { "class": "fhth-section", "data-key": s.key, "data-title": s.title, "data-auto": s.auto ? "1" : "" }, '<div class="fhth-sechead"><span class="fhth-grip">' + ic("grip-vertical", "sm") + "</span>" + ic(s.icon, "sm") + "<h2>" + esc(s.title) + '</h2><span class="n">' + s.devs.length + '</span></div><div class="fhth-grid"></div>');
        var grid = q(".fhth-grid", sec);
        s.devs.forEach(function (d) {
          if (pageEnd.parts[d.name]) {
            grid.appendChild(embedCard(d, pageEnd.parts[d.name]));
            if (pageEnd.zoom) { pageEnd.zoom.classList.add("fhth-zoom"); q(".fhth-sechead", sec).appendChild(pageEnd.zoom); pageEnd.zoom = null; }
          } else if (d.kind === "embed") {
            var tr = rows[d.name];
            var cell = tr && (tr.querySelector("td[informId]") || tr.cells[1]);
            var node = el("div");
            // plots and other page modules fill the whole row (one cell with colspan)
            var tds = tr ? qa(":scope > td", tr) : [];
            (tds.length === 1 ? tds : tds.slice(1)).forEach(function (td) { while (td.firstChild) node.appendChild(td.firstChild); });
            grid.appendChild(embedCard(d, cell ? node : null));
          } else grid.insertAdjacentHTML("beforeend", cardHtml(d));
        });
        secBox.appendChild(sec);
      });
      placeDsi(secBox);
      bindCards(secBox, function (n) { return byName[n]; });
      S.listeners.push(function (name) {
        if (!byName[name]) return;
        loaded = Date.now();
        rerenderCard(secBox, byName[name]);
        draw();
      });
      setInterval(function () { var u = q(".fhth-upd", box); if (u) u.textContent = t("updated", { n: sinceText((Date.now() - loaded) / 1000) }); }, 1000);
      arrangeRoom(box, secBox, room, byName);
      box.addEventListener("click", function (e) {
        if (box.classList.contains("arranging")) return;
        var sc = e.target.closest("[data-scene]");
        if (sc) run("set " + sc.getAttribute("data-scene") + " scene " + sc.getAttribute("data-value"));
        var off = e.target.closest("[data-alloff]");
        if (off) run("set " + off.getAttribute("data-alloff") + " off");
      });
      // keep the classic content (widgets of embedded devices, informIds)
      content.classList.add("fhth-keep-hidden");
      app.appendChild(content);
    });
  }

  /* ---------- arrange a room ----------
     Drag cards inside and between sections and drag whole sections, all in
     Fresh UI. Stored the FHEM way, so the classic view shows the same order:
     sortby of the devices, group when a card moves to another section and the
     FHEMWEB attribute column (Room:group1,group2,...) for the section order. */
  function columnEsc(v) { return String(v).replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/ /g, "%20"); }
  function fhemArg(v) { return String(v).replace(/;/g, ";;"); }
  function arrangeRoom(box, secBox, room, byName) {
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
        : '<button class="fhth-btn sm" data-ract="arrange">' + ic("pencil", "sm") + " " + esc(t("arrange")) + "</button>";
    };
    var setMode = function (on) {
      box.classList.toggle("arranging", on);
      qa(".fhth-grid", secBox).forEach(function (g) { g.setAttribute("data-drop", t("dropHere")); });
      if (on) before = snapshot();
      drawTools();
    };
    var addSection = function (title) {
      var sec = el("div", { "class": "fhth-section", "data-key": "g:" + title, "data-title": title, "data-auto": "" },
        '<div class="fhth-sechead"><span class="fhth-grip">' + ic("grip-vertical", "sm") + "</span>" + ic("box", "sm") + "<h2>" + esc(title) + '</h2><span class="n">0</span></div><div class="fhth-grid" data-drop="' + esc(t("dropHere")) + '"></div>');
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
          deviceList(true);
          setTimeout(function () { location.reload(); }, 600);
        });
      });
    };
    tools.addEventListener("click", function (e) {
      var b = e.target.closest("[data-ract]");
      if (!b) return;
      var act = b.getAttribute("data-ract");
      if (act === "arrange") setMode(true);
      else if (act === "cancel") location.reload();
      else if (act === "done") save();
      else if (act === "newsec") formDialog(t("newSection"), [{ name: "title", label: t("newSectionName"), value: "" }], t("ok"), function (v) {
        var title = String(v.title || "").trim();
        if (title) addSection(title);
      });
    });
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
      qa(".fhth-section", secBox).forEach(function (sec) { var n = q(".fhth-sechead .n", sec); if (n) n.textContent = qa(".fhth-grid > [data-dev]", sec).length; });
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
    var ok = /^(connected|online|ok|alive|present|true|1|on|available|opened)$/i.test(v);
    return '<span class="fhth-pill ' + (ok ? "ok" : "err") + '">' + ic(ok ? "wifi" : "wifi-off", "sm") + " " + esc(ok ? t("connectedPill") : t("disconnectedPill")) + "</span>";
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
  function renderDevice(content) {
    var name = S.detail;
    var modContent = detailModuleContent(content);
    var dsiCell = q("#ddtable td[informId]", content);
    Promise.all([loadDevices(name), usesOf(name)]).then(function (res) {
      var dev = res[0][0];
      if (!dev) { renderClassic(content); return; }
      var uses = res[1];
      keepDsi(dev, dsiCell);
      var rooms = String(dev.A.room || "").split(",").filter(Boolean);
      var mainRoom = rooms.filter(function (r) { return !isTechnical(r); })[0] || rooms[0];
      if (mainRoom) S.room = mainRoom;
      var box = mount({ crumbs: crumbs({ icon: "house", items: ["<span>" + esc(t("rooms")) + "</span>"].concat(mainRoom ? [crumbRoom(mainRoom)] : []).concat([esc(dev.alias)]) }),
        phoneTitle: "", phoneExtra: '<a class="fhth-iconbtn" href="' + esc(mainRoom ? fhemUrl("?room=" + encodeURIComponent(mainRoom)) : fhemUrl("#fresh-start")) + '" style="order:-1">' + ic("chevron-left", "sm") + '</a><button class="fhth-iconbtn" data-dact="fav">' + ic("star") + '</button><button class="fhth-iconbtn" data-dact="menu">' + ic("ellipsis") + "</button>" });
      var fav = function () { return S.favorites.indexOf(name) >= 0; };
      var tab = "values", attrEdit = null, devEvents = [];
      function headHtml() {
        var on = isOn(dev);
        var cls = (dev.kind === "light" || dev.kind === "switch" || dev.kind === "media") && on ? " on" : dev.kind === "thermostat" ? " heat" : dev.kind === "contact" && !isOpen(dev) ? " okc" : "";
        var st = stateText(dev);
        var d = dimSet(dev);
        if ((dev.kind === "light" || dev.kind === "switch")) st = on ? t("on") + (d && !isNaN(num(rv(dev, [d]))) ? " · " + fmtNum(num(rv(dev, [d])), 0) + " %" : "") : t("off");
        return '<div class="fhth-bigic' + cls + '">' + ic(iconOf(dev), "xl") + '</div><div style="min-width:0"><h1>' + esc(dev.alias) + '</h1><div class="meta"><span class="fhth-pill state ' + (on ? "on" : "") + '">' + esc(st.slice(0, 40)) +
          '</span><span class="mono muted">' + esc(dev.name) + '</span><span class="fhth-pill">' + esc(dev.type) + "</span>" +
          rooms.map(function (r) { return '<a class="fhth-pill" href="' + esc(fhemUrl("?room=" + encodeURIComponent(r))) + '">' + ic(roomIcon(r), "sm") + " " + esc(r) + "</a>"; }).join("") +
          connectivity(dev) + "</div></div>" +
          '<div class="actions"><button class="fhth-btn sm' + (fav() ? " on" : "") + '" data-dact="fav">' + ic("star", "sm") + " " + esc(t("favorite")) + '</button><button class="fhth-btn sm" data-dact="rename">' + ic("pencil", "sm") + " " + esc(t("rename")) +
          '</button><button class="fhth-btn sm" data-dact="copy">' + ic("copy", "sm") + " " + esc(t("copy")) + '</button><button class="fhth-btn sm" data-dact="menu">' + ic("ellipsis", "sm") + "</button></div>";
      }
      var setNames = Object.keys(dev.sets);
      var selected = dimSet(dev) || setNames.filter(function (s) { return dev.sets[s] !== "noArg"; })[0] || setNames[0];
      // one compact card above the tabs: switch, sliders, the quick commands of
      // webCmd and one command line with all set commands in a list
      function controlHtml() {
        if (!setNames.length) return "";
        var items = "";
        if (dev.sets.on !== undefined && dev.sets.off !== undefined)
          items += '<div class="fhth-ctl"><div class="fhth-lbl">' + esc(t("on")) + " / " + esc(t("off")) + '<small>set on · off</small></div><button class="fhth-toggle' + (isOn(dev) ? " on" : "") + '" data-dact="toggle"></button></div>';
        var sliders = setNames.filter(function (s) { return /^(slider|knob)/.test(dev.sets[s]) || (/colorpicker,CT/.test(dev.sets[s])); }).slice(0, 4);
        sliders.forEach(function (s) {
          var ct = /colorpicker,CT/.test(dev.sets[s]);
          var rg = ct ? (function () { var m = dev.sets[s].match(/CT,(\d+),(\d+),(\d+)/); return m ? { min: +m[1], step: +m[2], max: +m[3] } : { min: 153, step: 1, max: 500 }; })() : range(dev.sets[s]);
          var val = num(rv(dev, [s]));
          var shown = isNaN(val) ? "–" : (ct && val > 0 && val < 1000 ? fmtNum(Math.round(1e6 / val / 100) * 100, 0) + " K" : fmtNum(val, 1) + (/pct|brightness|dim|position|volume|level/.test(s) ? " %" : /temp/.test(s) ? " °C" : ""));
          var p = isNaN(val) ? 0 : (val - rg.min) / (rg.max - rg.min) * 100;
          items += '<div class="fhth-ctl stack"><div class="fhth-ctlhead"><div class="fhth-lbl">' + esc(sliderLabel(s)) + "</div><b>" + esc(shown) + '</b></div><input type="range" class="fhth-range' + (ct ? " ct" : /temp/.test(s) ? " acc" : "") +
            '" data-dact="slide" data-set="' + esc(s) + '" min="' + rg.min + '" max="' + rg.max + '" step="' + rg.step + '" value="' + (isNaN(val) ? rg.min : val) + '" style="--p:' + p + '%"></div>';
        });
        var quick = String(dev.A.webCmd || "").split(":").map(function (c) { return c.trim(); }).filter(function (c) {
          var w = c.split(" ")[0];
          return c && dev.sets[w] !== undefined && sliders.indexOf(w) < 0 && !(dev.sets.on !== undefined && dev.sets.off !== undefined && (w === "on" || w === "off"));
        });
        var quickHtml = quick.length ? '<div class="fhth-quick"><span class="fhth-lbl">' + esc(t("quickCmds")) + "</span>" + quick.map(function (c) {
          return '<button class="fhth-btn sm" data-dact="quick" data-cmd="' + esc(c) + '">' + esc(c) + "</button>";
        }).join("") + "</div>" : "";
        var dsi = dsiHtml(dev);
        if (dsi) quickHtml = '<div class="fhth-quick"><span class="fhth-lbl">' + esc(t("stateIcons")) + "</span>" + dsi + "</div>" + quickHtml;
        return '<div class="fhth-card fhth-panel fhth-control"><h2>' + ic("sliders-horizontal", "sm") + " " + esc(t("control")) + "</h2>" +
          (items ? '<div class="fhth-ctlgrid">' + items + "</div>" : "") + quickHtml + cmdFormHtml() + "</div>";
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
        return '<div class="fhth-card fhth-panel fhth-uses"><h2>' + ic("workflow", "sm") + " " + esc(t("usedIn")) + "</h2>" + items.join("") + "</div>";
      }
      var fileLog = uses.filter(function (u) { return (u.Internals || {}).TYPE === "FileLog"; })[0];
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
        return '<div class="fhth-card fhth-panel"><h2>' + ic("history", "sm") + " " + esc(t("today")) + "</h2>" +
          (bars.length ? '<div class="fhth-hist">' + bars.join("") + '</div><div style="display:flex;justify-content:space-between;font-size:11px;color:var(--faint);margin-top:6px"><span>00:00</span><span>12:00</span><span>24:00</span></div>' +
            '<div style="margin-top:12px;font-size:13px" class="muted">' + esc(t("onFor", { t: fmtNum(onHours, 1) + " h" })) + " · " + stateLines.length + " " + esc(t("eventsTab")) + "</div>"
            : '<div class="muted" style="font-size:13px">' + stateLines.length + " " + esc(t("eventsTab")) + " · " + esc(stateLines[stateLines.length - 1].ev) + "</div>") + "</div>";
      }
      // sortable by name, value or time of the last change (newest first)
      var rsort = "name", rdir = 1;
      try { var saved = JSON.parse(localStorage.getItem("fhthReadingSort") || "null"); if (saved && /^(name|value|changed)$/.test(saved.c)) { rsort = saved.c; rdir = saved.d === -1 ? -1 : 1; } } catch (e) { /* defaults */ }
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
        return '<table class="fhth-table fhth-readings"><colgroup><col class="ck"><col><col class="ct"></colgroup><tr>' + head("name", t("reading")) + head("value", t("value")) + head("changed", t("changed"), "t") + "</tr>" +
          keys.map(function (k) {
            return '<tr class="' + (ago(dev.R[k].t) < 60 ? "fresh" : "") + '"><td class="k" title="' + esc(k) + '">' + esc(k) + '</td><td class="v">' + esc(dev.R[k].v) +
              '</td><td class="t" title="' + esc(dev.R[k].t || "") + " · " + esc(sinceText(ago(dev.R[k].t))) + '">' + esc(timeOf(dev.R[k].t)) + "</td></tr>";
          }).join("") + "</table>";
      }
      function attrRows() {
        var help = ATTR_HELP[LANG];
        var rowsHtml = Object.keys(dev.A).sort(byName).map(function (a) {
          if (attrEdit === a) return '<div class="fhth-attrrow"><div class="k" title="' + esc(a) + '">' + esc(a) + '</div><input class="fhth-field" data-dact="attrval" value="' + esc(dev.A[a]) + '"><div class="tools"><button class="fhth-btn sm primary" data-dact="attrsave" data-attr="' + esc(a) + '">' + ic("check", "sm") + '</button><button class="fhth-btn sm" data-dact="attrcancel">' + ic("x", "sm") + "</button></div></div>";
          return '<div class="fhth-attrrow"><div class="k" title="' + esc(a) + '">' + esc(a) + '</div><div><span class="fhth-attrval">' + esc(dev.A[a]) + "</span>" + (help[a] ? ' <span class="help">· ' + esc(help[a]) + "</span>" : "") +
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
      function tabContent() {
        if (tab === "values") return '<div class="fhth-tabtools"><label class="fhth-input">' + ic("search", "sm") + '<input data-dact="rfilter" placeholder="' + esc(t("filterValues")) + '"></label><button class="fhth-btn sm" data-dact="refresh">' + ic("refresh-cw", "sm") + '</button><a class="fhth-btn sm ghost" target="_blank" href="' + esc(fhemUrl("/docs/commandref" + (LANG === "DE" ? "_DE" : "") + ".html#" + dev.type)) + '">' + ic("circle-help", "sm") + " " + esc(t("helpFor", { t: dev.type })) + '</a></div><div class="fhth-rtable">' + readingsTable("") + "</div>";
        if (tab === "attrs") return '<div class="fhth-tabtools"><span class="faint" style="font-size:12px">' + esc(t("attrHint")) + '</span><div class="sp"></div><button class="fhth-btn sm" data-dact="attradd">' + ic("plus", "sm") + " " + esc(t("addAttr")) + "</button></div>" + attrRows();
        if (tab === "internals") return '<table class="fhth-table fhth-readings"><colgroup><col class="ck"><col></colgroup><tr><th>' + esc(t("internals")) + "</th><th>" + esc(t("value")) + "</th></tr>" +
          Object.keys(dev.I).sort(byName).map(function (k) { return '<tr><td class="k" title="' + esc(k) + '">' + esc(k) + '</td><td class="v">' + esc(dev.I[k]) + "</td></tr>"; }).join("") + "</table>";
        if (tab === "def") return '<div class="fhth-tabtools"><span class="faint" style="font-size:12px">' + esc(t("likeCfg")) + '</span><div class="sp"></div><button class="fhth-btn sm" data-dact="copydef">' + ic("copy", "sm") + " " + esc(t("copy")) + '</button><button class="fhth-btn sm" data-dact="editdef">' + ic("pencil", "sm") + " " + esc(t("edit")) + '</button></div><pre class="fhth-code">' + rawHtml() + "</pre>";
        if (tab === "events") return devEvents.length ? devEvents.map(function (ev) { return '<div class="fhth-evt"><div class="tm">' + esc(ev.time) + '</div><div class="ev" style="grid-column:2 / -1"><b>' + esc(ev.reading) + ":</b> " + esc(ev.value) + "</div></div>"; }).join("") : '<div class="fhth-empty">' + esc(t("noEvents")) + "</div>";
        if (tab === "history") return historyLines && historyLines.length ? historyLines.slice(-200).reverse().map(function (l) { return '<div class="fhth-ln full" style="grid-template-columns:minmax(0,1fr)"><span class="x">' + esc(l) + "</span></div>"; }).join("") : '<div class="fhth-empty">' + esc(t("noHistory")) + "</div>";
        return "";
      }
      function tabsHtml() {
        var tabs = [["values", t("values"), Object.keys(dev.R).length], ["attrs", t("attributes"), Object.keys(dev.A).length], ["internals", t("internals")],
          ["def", ic("code", "sm") + " " + esc(t("definition"))], ["events", t("eventsTab")], ["history", t("history")]];
        return '<div class="fhth-tabs">' + tabs.map(function (x) { return '<button class="' + (tab === x[0] ? "on" : "") + '" data-dact="tab" data-tab="' + x[0] + '">' + (x[0] === "def" ? x[1] : esc(x[1])) + (x[2] !== undefined ? " <em>" + x[2] + "</em>" : "") + "</button>"; }).join("") + "</div>";
      }
      // header, page of the module (e.g. the plot of an SVG), control, then the
      // tabs with "today" and "used in" beside them; attributes and the raw
      // definition live in their tabs only
      box.innerHTML = '<div class="fhth-card fhth-devhead"></div>' + (modContent ? '<div class="fhth-card fhth-modpage"></div>' : "") +
        '<div class="fhth-ctlslot"></div><div class="fhth-devcols"><div class="fhth-card fhth-tabcard" style="overflow:hidden"></div><div class="fhth-devside"></div></div>';
      if (modContent) {
        var modCard = q(".fhth-modpage", box);
        modCard.appendChild(modContent);
        // fhempy devices bring only hidden help and scripts: no empty card
        requestAnimationFrame(function () { if (modContent.getBoundingClientRect().height < 6) modCard.remove(); });
      }
      function drawHead() { q(".fhth-devhead", box).innerHTML = headHtml(); }
      function drawControl() { var slot = q(".fhth-ctlslot", box); slot.innerHTML = controlHtml(); placeDsi(slot); }
      function drawSide() {
        var side = todayHtml() + usesHtml();
        q(".fhth-devside", box).innerHTML = side;
        q(".fhth-devcols", box).classList.toggle("single", !side);
      }
      function drawLeft() { drawControl(); drawSide(); }
      function drawTabs() { q(".fhth-tabcard", box).innerHTML = tabsHtml() + '<div class="fhth-tabbody">' + tabContent() + "</div>"; }
      function drawAttrs() { if (tab === "attrs") drawTabs(); }
      function drawRaw() { if (tab === "def") drawTabs(); }
      function focusAttrInput() { var inp = q(".fhth-tabbody .fhth-attrrow input", box); if (inp) inp.focus(); }
      drawHead(); drawLeft(); drawTabs();
      cmd("list -r " + name).then(function (text) { rawDef = cleanRaw(text); drawRaw(); });
      if (fileLog) {
        var d = new Date(), day = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
        cmd("get " + fileLog.Name + " - - " + day + " " + day + "_24:00:00 4:" + name + "\\x3a.*").then(function () { return cmd("get " + fileLog.Name + " - - " + day + " " + day + "_24:00:00"); }).then(function (text) {
          historyLines = String(text || "").split("\n").filter(function (l) { return l.indexOf(" " + name + " ") > 0; });
          drawSide();
          if (tab === "history") drawTabs();
        });
      }
      S.listeners.push(function (n, reading) {
        if (n !== name) return;
        drawHead();
        if (!q(".fhth-ctlslot", box).contains(document.activeElement)) drawControl();
        if (tab === "values") {
          var f = q("[data-dact=rfilter]", box);
          q(".fhth-rtable", box).innerHTML = readingsTable(f ? f.value.toLowerCase() : "");
        }
      });
      S.eventListeners.push(function (ev) {
        if (ev.name !== name) return;
        devEvents.unshift(ev);
        if (tab === "events") drawTabs();
      });
      box.addEventListener("input", function (e) {
        if (e.target.matches("[data-dact=rfilter]")) q(".fhth-rtable", box).innerHTML = readingsTable(e.target.value.toLowerCase());
        if (e.target.matches(".fhth-range")) e.target.style.setProperty("--p", ((e.target.value - e.target.min) / (e.target.max - e.target.min) * 100) + "%");
      });
      box.addEventListener("change", function (e) {
        if (e.target.matches("[data-dact=slide]")) setCommand(dev, e.target.getAttribute("data-set") + " " + e.target.value);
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
        return loadDevices(name).then(function (l) { if (l[0]) { Object.assign(dev, l[0]); } setNames = Object.keys(dev.sets); drawHead(); drawLeft(); drawTabs(); cmd("list -r " + name).then(function (text) { rawDef = cleanRaw(text); drawRaw(); }); });
      }
      app.addEventListener("click", function (e) {
        var a = e.target.closest("[data-dact]");
        if (!a || !app.contains(a)) return;
        var act = a.getAttribute("data-dact");
        if (act === "toggle") { setCommand(dev, isOn(dev) ? "off" : "on"); a.classList.toggle("on"); }
        else if (act === "quick") {
          var qc = a.getAttribute("data-cmd"), qw = qc.split(" ")[0];
          if (qc.indexOf(" ") > 0 || !argNeeded(qw)) setCommand(dev, qc);
          else { selected = qw; drawControl(); var v = q(".fhth-cmdform .val", box); if (v) v.focus(); }
        }
        else if (act === "rsort") {
          var col = a.getAttribute("data-col");
          if (rsort === col) rdir = -rdir; else { rsort = col; rdir = col === "changed" ? -1 : 1; }
          try { localStorage.setItem("fhthReadingSort", JSON.stringify({ c: rsort, d: rdir })); } catch (e2) { /* full */ }
          var rf = q("[data-dact=rfilter]", box);
          q(".fhth-rtable", box).innerHTML = readingsTable(rf ? rf.value.toLowerCase() : "");
        }
        else if (act === "run") { var val = q(".fhth-cmdform .val", box); setCommand(dev, selected + (val && val.value !== "" ? " " + val.value : "")); }
        else if (act === "tab") { tab = a.getAttribute("data-tab"); drawTabs(); }
        else if (act === "refresh") reloadDev();
        else if (act === "attredit") { attrEdit = a.getAttribute("data-attr"); drawAttrs(); focusAttrInput(); }
        else if (act === "attradd") { attrEdit = "+"; tab = "attrs"; drawTabs(); focusAttrInput(); }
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
        } else if (act === "rename") renameDialog(dev);
        else if (act === "copy") copyDialog(dev);
        else if (act === "copydef") { copyText(rawDef); }
        else if (act === "editdef") editDefDialog(dev, rawDef, reloadDev);
        else if (act === "menu") deviceMenu(a, dev);
      });
      content.classList.add("fhth-keep-hidden");
      app.appendChild(content);
    });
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
        if (newName && newName !== dev.name) return run("rename " + dev.name + " " + newName).then(function (out) { if (!isError(out)) { location.href = fhemUrl("?detail=" + encodeURIComponent(newName)); } return isError(out); });
        location.reload();
      });
    });
  }
  function copyDialog(dev) {
    formDialog(t("copy"), [{ name: "name", label: t("copyName"), value: dev.name + "_2" }], t("copy"), function (v) {
      return run("copy " + dev.name + " " + v.name.trim()).then(function (out) {
        if (isError(out)) return true;
        location.href = fhemUrl("?detail=" + encodeURIComponent(v.name.trim()));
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
            location.href = S.room ? fhemUrl("?room=" + encodeURIComponent(S.room)) : fhemUrl("#fresh-start");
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
        if (disco) location.href = fhemUrl("?detail=" + encodeURIComponent(disco.name));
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
          var next = function () { location.href = fhemUrl("?detail=" + encodeURIComponent(n)); };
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
        location.href = /^https?:/.test(u) ? u : u.charAt(0) === "?" ? fhemUrl(u) : u.charAt(0) === "/" && u.indexOf(root) !== 0 ? root + u : u;
        o.close();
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
        });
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
        cmd("set " + it.device + " " + (on ? "off" : "on")).then(function () { it.state = on ? "off" : "on"; });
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
  function devicesGrid(devs) {
    return '<div class="fhth-grid">' + devs.map(cardHtml).join("") + "</div>";
  }
  function renderFavoritesInto(box, devs) {
    var grid = q(".fhth-favs", box);
    if (!devs.length) { grid.innerHTML = '<div class="fhth-card fhth-empty">' + ic("star", "sm") + " " + esc(t("favHint")) + "</div>"; return; }
    var byName = {};
    devs.forEach(function (d) { byName[d.name] = d; if (d.kind === "embed") d.kind = "generic"; });
    grid.innerHTML = devicesGrid(devs);
    bindCards(grid, function (n) { return byName[n]; });
    S.listeners.push(function (n) { if (byName[n]) rerenderCard(grid, byName[n]); });
    setLongpollFilter(devs.map(function (d) { return d.name; }).join(","));
  }
  function loadFavorites() {
    var favs = S.favorites.filter(function (f) { return (S.list || []).some(function (d) { return d.name === f; }); });
    return favs.length ? loadDevices(favs.join(",")).then(function (devs) {
      var byName = {};
      devs.forEach(function (d) { byName[d.name] = d; });
      return favs.map(function (f) { return byName[f]; }).filter(Boolean);
    }) : Promise.resolve([]);
  }
  function renderStart() {
    S.view = "start";
    var box = mount({ crumbs: crumbs({ icon: "house", items: [esc(t("overview"))] }), phoneTitle: "", tab: "start" });
    var h = new Date().getHours();
    var greet = h < 11 ? t("greetingMorning") : h < 18 ? t("greetingDay") : t("greetingEvening");
    var home = S.rooms.filter(function (r) { return !isTechnical(r.name); });
    // never an empty room list: without one real room show all rooms and point to home_organizer
    var hint = "";
    var organizer = findType("fhempy", "home_organizer");
    var hintHidden = false;
    try { hintHidden = localStorage.getItem("fhthRoomHintHidden") === "1"; } catch (e) { /* private mode */ }
    if (!home.length && S.rooms.length) {
      home = S.rooms.slice();
      if (!hintHidden) hint = '<div class="fhth-card fhth-empty fhth-roomhint">' + ic("info", "sm") + " <span>" + esc(t(organizer ? "organizerHint" : "allRoomsHint")) + "</span>" +
        ' <button class="fhth-btn" data-act="organizer">' + esc(t(organizer ? "openOrganizer" : "installOrganizer")) + "</button>" +
        '<button class="fhth-iconbtn" data-act="hidehint" title="' + esc(t("hideHint")) + '" aria-label="' + esc(t("hideHint")) + '">' + ic("x", "sm") + "</button></div>";
    }
    box.innerHTML = pageHead(greet, esc(t("deviceCount", { n: (S.list || []).length, m: home.length }))) +
      '<div class="fhth-section"><div class="fhth-sechead">' + ic("star", "sm") + "<h2>" + esc(t("favorites")) + '</h2></div><div class="fhth-favs"></div></div>' +
      '<div class="fhth-section"><div class="fhth-sechead">' + ic("layout-grid", "sm") + "<h2>" + esc(t("rooms")) + '</h2><span class="n">' + home.length + "</span></div>" + hint + '<div class="fhth-grid">' +
      home.map(function (r) {
        return '<a class="fhth-card fhth-dev flat" href="' + esc(fhemUrl("?room=" + encodeURIComponent(r.name))) + '"><div class="row"><div class="ic">' + ic(roomIcon(r.name)) + '</div><div class="txt"><div class="name">' + esc(r.label) +
          '</div><div class="state">' + esc(t("devicesN", { n: roomCount(r.name) || 0 })) + '</div></div><div class="right faint">' + ic("chevron-right", "sm") + "</div></div></a>";
      }).join("") + "</div></div>";
    var xb = q('[data-act="hidehint"]', box);
    if (xb) xb.addEventListener("click", function () {
      try { localStorage.setItem("fhthRoomHintHidden", "1"); } catch (e) { /* private mode */ }
      var el = q(".fhth-roomhint", box);
      if (el) el.remove();
    });
    var hb = q('[data-act="organizer"]', box);
    if (hb) hb.addEventListener("click", function () {
      if (organizer) location.href = fhemUrl("?detail=" + encodeURIComponent(organizer.name));
      else openInstaller({ id: "home_organizer" });
    });
    loadFavorites().then(function (devs) { renderFavoritesInto(box, devs); });
  }
  function renderFavorites() {
    S.view = "favorites";
    var box = mount({ crumbs: crumbs({ icon: "star", items: [esc(t("favorites"))] }), phoneTitle: t("favorites"), tab: "start" });
    box.innerHTML = pageHead(t("favorites"), "") + '<div class="fhth-favs"></div>';
    loadFavorites().then(function (devs) { renderFavoritesInto(box, devs); });
  }
  function renderRoomsPhone() {
    S.view = "rooms";
    var box = mount({ crumbs: crumbs({ icon: "layout-grid", items: [esc(t("rooms"))] }), phoneTitle: t("rooms"), tab: "rooms" });
    box.innerHTML = '<div class="fhth-grid">' + S.rooms.map(function (r) {
      return '<a class="fhth-card fhth-dev flat" href="' + esc(fhemUrl("?room=" + encodeURIComponent(r.name))) + '"><div class="row"><div class="ic">' + ic(isTechnical(r.name) ? "layers" : roomIcon(r.name)) + '</div><div class="txt"><div class="name">' + esc(r.label) +
        '</div><div class="state">' + esc(t("devicesN", { n: roomCount(r.name) || 0 })) + "</div></div></div></a>";
    }).join("") + "</div>";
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
    var rows = classicRows(content);
    var box = mount({ crumbs: crumbs({ icon: "layout-grid", items: [esc(t("allDevices"))] }), phoneTitle: t("allDevices"), wide: true });
    var types = {};
    (S.list || []).forEach(function (d) { if (rows[d.name]) types[d.type] = (types[d.type] || 0) + 1; });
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
      var cell = rows[n].querySelector("td[informId]");
      if (cell) { var div = cell.firstElementChild || cell; q(".st", tr).appendChild(div); }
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
      if (tr && !e.target.closest("a")) location.href = fhemUrl("?detail=" + encodeURIComponent(tr.getAttribute("data-name")));
    });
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
    jsonlist("TYPE=SVG LOGDEVICE GPLOTFILE LOGFILE alias room").then(function (res) {
      if (!res.length) { q(".fhth-charts", box).innerHTML = '<div class="fhth-card fhth-empty">' + esc(t("noCharts")) + "</div>"; return; }
      q(".fhth-charts", box).innerHTML = '<div class="fhth-grid" style="grid-template-columns:repeat(auto-fill,minmax(420px,1fr))">' + res.map(function (r) {
        var i = r.Internals || {};
        var src = fhemUrl("/SVG_showLog?dev=" + encodeURIComponent(r.Name) + "&logdev=" + encodeURIComponent(i.LOGDEVICE || "") + "&gplotfile=" + encodeURIComponent(i.GPLOTFILE || "") + "&logfile=" + encodeURIComponent(i.LOGFILE || "CURRENT") + "&pos=");
        return '<a class="fhth-card fhth-panel fhth-plot" href="' + esc(fhemUrl("?detail=" + encodeURIComponent(r.Name))) + '"><h2>' + ic("chart-line", "sm") + " " + esc((r.Attributes || {}).alias || r.Name) + '</h2><img loading="lazy" alt="" src="' + esc(src) + '"></a>';
      }).join("") + "</div>";
    });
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
    setLongpollFilter(".*");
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
      });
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
      if (e.key === "r") location.href = fhemUrl("#fresh-rooms");
      if (e.key === "l") location.href = fhemUrl("#fresh-log");
      if (e.key === "s") location.href = fhemUrl("#fresh-start");
      gPressed = 0;
    }
  }
  function onClick(e) {
    var a = e.target.closest("[data-act]");
    if (!a || !app || !app.contains(a) || a.closest("[data-dev]")) return;
    var act = a.getAttribute("data-act");
    if (act === "palette") openPalette();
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
    S.listeners = [];
    S.eventListeners = S.eventListeners.filter(function () { return false; });
    var hash = location.hash.replace(/^#/, "");
    var page = hash.indexOf("fresh-") === 0 ? hash.slice(6).split("/")[0] : "";
    var pages = { start: renderStart, favorites: renderFavorites, rooms: renderRoomsPhone, more: renderMorePhone, log: renderLog, settings: renderSettings, automations: renderAutomations, charts: renderCharts };
    if (pages[page]) { pages[page](); return; }
    if (S.cmd) { renderClassic(content); return; }
    if (S.detail) { S.view = "device"; renderDevice(content); return; }
    if (S.room === "all") { renderAll(content); return; }
    if (S.room) { S.view = "room"; try { localStorage.setItem("fhthLastRoom", S.room); } catch (e) { /* full */ } renderRoom(content); return; }
    if (!content || !content.textContent.trim() || q(".roomoverview", content) === null) { renderStart(); return; }
    renderClassic(content);
  }

  function start() {
    var body = document.body;
    S.web = body.getAttribute("data-webName") || "";
    S.csrf = body.getAttribute("fwcsrf") || "";
    S.inst = Object.assign({}, DEFAULTS, CFG.instances[S.web] || {});
    try { localStorage.setItem(CACHE_KEY, JSON.stringify({ name: S.web })); } catch (e) { /* full */ }
    var content = q("#content");
    var smallscreen = /smallscreen|touchpad/.test(String(body.getAttribute("data-availableJs") || "")) && false;
    if (!S.inst.enabled || smallscreen || !content && !q("#menu")) {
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
    var tech = "";
    if (typeof FW_widgets === "object") FW_widgets.fhth = { updateLine: onLine };
    classicData();
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("click", onClick);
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
    window.addEventListener("hashchange", function () {
      if (/^#fresh-/.test(location.hash) || !location.hash) { route(content); window.scrollTo(0, 0); }
    });
    // the f18 colour sheet (links, svg fill with !important) would override the theme
    var muteF18 = function () { qa("style#f18_css").forEach(function (st) { st.media = "not all"; }); };
    muteF18();
    if (window.MutationObserver) new MutationObserver(muteF18).observe(document.head, { childList: true });
    var ready = function () {
      html.classList.add("fhth-ready");
      clearTimeout(bootTimer);
      html.classList.remove("fhth-boot");
    };
    var go = function () {
      try { route(content); } catch (e) { if (window.console) console.error("fresh_ui", e); }
      ready();
    };
    var listReady = deviceList(false).then(function () {
      var organizer = findType("fhempy", "home_organizer");
      if (!organizer) return null;
      return cmd("{ReadingsVal('" + organizer.name + "','technical_rooms','')}").then(function (v) { tech = String(v || ""); S.technical = tech.toLowerCase().split(",").map(function (s) { return s.trim(); }).filter(Boolean); });
    }).catch(function () { return null; });
    // draw at once with what is known, the device list only adds counts
    var timer = setTimeout(go, 350);
    listReady.then(function () { clearTimeout(timer); if (!html.classList.contains("fhth-ready")) go(); else { var side = q(".fhth-side", app); if (side) { var tmp = el("div", {}, sidebar()); side.replaceWith(tmp.firstChild); watchSave(); } } });
    setInterval(function () { deviceList(true); }, 120000);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
