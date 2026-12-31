/*
 * fhempy module installer for FHEMWEB.
 * Opened by the "Install modules" button of the local fhempy device
 * (devStateIcon of BindingsIo): fhempyModules()
 *
 * Every module of the catalog (modules.json, built from the manifest.json files
 * by manifest2modules.py) has a tile. "Set up" defines the device
 * right away, modules needing more parameters ask for them first.
 * fhempyModules("", {id: "miio", prefill: {"1": "192.168.1.5"}}) opens the
 * module directly with prefilled parameters (used by autodiscovery).
 * "New & updated" lists the modules added or changed most recently with their
 * release notes (modules_news.json, built from CHANGELOG.md by manifest2modules.py).
 * "Home Assistant" lists the integrations module ha_integration can run
 * (ha_catalog.json, also from manifest2modules.py).
 * fhempyModules("", {ha: "wled"}) opens one of them, "" their list (used by
 * the "Add integration to my Home Assistant" buttons, 10_BindingsIo.pm).
 * {ha: "owner/name"} opens an integration from GitHub, like its link pasted into
 * the search or the field in "Home Assistant".
 * German or English like attr global language.
 */
(function () {
  "use strict";

  var base = (typeof FW_root !== "undefined" ? FW_root : "/fhem") + "/fhempy/";
  var docs = "https://github.com/fhempy/fhempy/tree/master/FHEM/bindings/python/fhempy/lib/";

  var T = {
    EN: {
      title: "Install fhempy modules", loading: "Loading modules...",
      loadError: "The module list could not be loaded: ", all: "All", news: "New & updated", ha: "Home Assistant",
      haHint: "{n} integrations of Home Assistant which can run directly in FHEM, without Home Assistant.",
      haTested: "Tested with fhempy", haRibbon: "Tested", haUntested: "Not tested with fhempy yet",
      haDesc: "Runs the integration of Home Assistant directly in FHEM, its setup opens afterwards. Not an official product of Home Assistant.",
      haUntestedDesc: "Nobody has tested this integration with fhempy yet. You can delete the device at any time.",
      haBlocked: "Only possible in Home Assistant", haOther: "This button belongs to a function only Home Assistant has.",
      haWhy: {
        login: "The login needs a service only Home Assistant has.",
        web: "The manufacturer sends the data to a public address of Home Assistant.",
        bluetooth: "Needs a Bluetooth connection to the device, which is not possible yet.",
        part: "Needs a part of Home Assistant fhempy doesn't have.",
        nothing: "Offers nothing FHEM can show or switch.",
        helper: "Only calculates with values in Home Assistant."
      },
      my: "Use “Add integration to my Home Assistant” buttons of web pages",
      myText: "Many web pages have this button. It can open this installer.",
      myOn: "Switch on", myOff: "Switch off", myCopy: "Copy", myCopied: "Copied",
      myStep: "Once per browser: enter this address on {l} as “Home Assistant URL”.",
      myUsed: "The attribute redirectTo of FHEMWEB is already in use, so this is not possible here.",
      gh: "Integration from GitHub", ghHint: "Paste the GitHub link of an integration made for HACS:", ghNext: "Next",
      ghPlaceholder: "https://github.com/owner/name", ghOpen: "Set up the integration from this GitHub link",
      ghBad: "This is no link to a repository on GitHub, e.g. https://github.com/owner/name",
      ghLoading: "Looking at {r} on GitHub...", ghOffline: "GitHub can't be reached at the moment.",
      ghLimit: "GitHub doesn't answer more requests at the moment, please try again in an hour.",
      ghNotFound: "This repository doesn't exist on GitHub or it is private.",
      ghNone: "This repository has no integration. Dashboard cards, themes and add-ons only work in Home Assistant.",
      ghYaml: "This integration has no setup dialog, it is configured in files of Home Assistant.",
      ghDesc: "Made for Home Assistant (HACS), it runs directly in FHEM. Its setup opens afterwards.",
      ghBuiltIn: "fhempy also offers an integration with this name without GitHub, look in “Home Assistant”.",
      ghWarnTitle: "Code of a third party",
      ghWarn: "This integration comes from {o} on GitHub. Neither fhempy nor Home Assistant has checked it. It runs on your computer with the rights of fhempy and can reach your network. Only set it up if you trust {o}.",
      ghTrust: "Trust and set up",
      popular: "Popular", home: "Smart home", energy: "Energy & solar", cars: "Cars", bt: "Bluetooth",
      media: "Media", presence: "Presence & discovery", tools: "Information & tools",
      search: "Search {n} modules, e.g. tuya, weather, car...", devices: "{n} devices",
      notFound: "No module found for “{s}”.", allOnGithub: "All modules on GitHub",
      isNew: "New", updated: "Updated", newSince: "Part of fhempy since version {v}", inUse: "in use",
      newsHint: "Most recently added and updated modules, newest first. The notes are the release notes of the module.",
      newsEmpty: "No release notes available for this fhempy version.",
      release: "Version {v}", lastChange: "Last change in version {v}",
      back: "← All modules", docs: "Documentation", module: "module",
      setupAlready: "Set up already: ", howConnect: "How do you want to connect?",
      devName: "Device name in FHEM", optional: "optional", setup: "Set up", backBtn: "Back",
      close: "Close", badName: "The device name may only contain letters, digits, . and _",
      exists: "A device named {n} exists already, please choose another name.",
      fillIn: "Please fill in: ", settingUp: "Setting up...", isSetUp: "{t} is set up",
      created: "The device <b>{n}</b> was created", firstStart: ". The first start installs everything it needs, this can take a few minutes.",
      whatCan: "What can {t} do?", open: "Open {n}", another: "Set up another module",
      runsOn: "Runs on", thisFhem: "this FHEM server", offline: "not connected",
      runsOnHelp: "The module is installed and runs on the selected computer, e.g. a peer close to your Bluetooth devices.",
      createdOn: "The device <b>{n}</b> was created and runs on <b>{p}</b>"
    },
    DE: {
      title: "fhempy-Module installieren", loading: "Module werden geladen...",
      loadError: "Die Modulliste konnte nicht geladen werden: ", all: "Alle", news: "Neu & aktualisiert", ha: "Home Assistant",
      haHint: "{n} Integrationen von Home Assistant, die direkt in FHEM laufen können, ohne Home Assistant.",
      haTested: "Mit fhempy getestet", haRibbon: "Getestet", haUntested: "Noch nicht mit fhempy getestet",
      haDesc: "Die Integration von Home Assistant läuft direkt in FHEM, danach öffnet sich ihre Einrichtung. Kein offizielles Angebot von Home Assistant.",
      haUntestedDesc: "Diese Integration hat noch niemand mit fhempy getestet. Du kannst das Gerät jederzeit wieder löschen.",
      haBlocked: "Nur in Home Assistant möglich", haOther: "Dieser Button gehört zu einer Funktion, die es nur in Home Assistant gibt.",
      haWhy: {
        login: "Die Anmeldung läuft über einen Dienst, den nur Home Assistant hat.",
        web: "Der Hersteller schickt die Daten an eine öffentliche Adresse von Home Assistant.",
        bluetooth: "Braucht eine Bluetooth-Verbindung zum Gerät, das geht noch nicht.",
        part: "Braucht einen Teil von Home Assistant, den fhempy nicht hat.",
        nothing: "Liefert nichts, was FHEM anzeigen oder schalten kann.",
        helper: "Rechnet nur mit Werten in Home Assistant."
      },
      my: "Buttons „Add integration to my Home Assistant“ von Webseiten nutzen",
      myText: "Viele Webseiten haben diesen Button. Er kann diesen Installer öffnen.",
      myOn: "Einschalten", myOff: "Ausschalten", myCopy: "Kopieren", myCopied: "Kopiert",
      myStep: "Einmal je Browser: Trage auf {l} diese Adresse als „Home Assistant URL“ ein.",
      myUsed: "Das Attribut redirectTo von FHEMWEB ist schon anders belegt, deshalb geht das hier nicht.",
      gh: "Integration von GitHub", ghHint: "Füge den GitHub-Link einer Integration für HACS ein:", ghNext: "Weiter",
      ghPlaceholder: "https://github.com/besitzer/name", ghOpen: "Die Integration von diesem GitHub-Link einrichten",
      ghBad: "Das ist kein Link zu einem Repository auf GitHub, z.B. https://github.com/besitzer/name",
      ghLoading: "{r} wird auf GitHub angesehen...", ghOffline: "GitHub ist gerade nicht erreichbar.",
      ghLimit: "GitHub beantwortet gerade keine weiteren Anfragen, bitte versuche es in einer Stunde noch einmal.",
      ghNotFound: "Dieses Repository gibt es auf GitHub nicht, oder es ist privat.",
      ghNone: "In diesem Repository ist keine Integration. Dashboard-Karten, Themes und Add-ons funktionieren nur in Home Assistant.",
      ghYaml: "Diese Integration hat keinen Einrichtungsdialog, sie wird in Dateien von Home Assistant eingestellt.",
      ghDesc: "Für Home Assistant (HACS) gemacht, läuft direkt in FHEM. Danach öffnet sich ihre Einrichtung.",
      ghBuiltIn: "Eine Integration mit diesem Namen bietet fhempy auch ohne GitHub an, schau unter „Home Assistant“.",
      ghWarnTitle: "Fremder Code",
      ghWarn: "Diese Integration kommt von {o} auf GitHub. Weder fhempy noch Home Assistant haben sie geprüft. Sie läuft auf deinem Rechner mit den Rechten von fhempy und erreicht dein Netzwerk. Richte sie nur ein, wenn du {o} vertraust.",
      ghTrust: "Vertrauen und einrichten",
      popular: "Beliebt", home: "Smart Home", energy: "Energie & Solar", cars: "Autos", bt: "Bluetooth",
      media: "Medien", presence: "Anwesenheit & Suche", tools: "Informationen & Werkzeuge",
      search: "{n} Module durchsuchen, z.B. tuya, Wetter, Auto...", devices: "{n} Geräte",
      notFound: "Kein Modul für „{s}“ gefunden.", allOnGithub: "Alle Module auf GitHub",
      isNew: "Neu", updated: "Aktualisiert", newSince: "Dabei seit Version {v}", inUse: "in Verwendung",
      newsHint: "Die zuletzt neu hinzugefügten und aktualisierten Module, das Neueste zuerst. Die Hinweise stammen aus den Release Notes des Moduls (englisch).",
      newsEmpty: "Für diese fhempy-Version gibt es keine Release Notes.",
      release: "Version {v}", lastChange: "Zuletzt geändert in Version {v}",
      back: "← Alle Module", docs: "Dokumentation", module: "Modul",
      setupAlready: "Schon eingerichtet: ", howConnect: "Wie soll die Verbindung hergestellt werden?",
      devName: "Gerätename in FHEM", optional: "optional", setup: "Einrichten", backBtn: "Zurück",
      close: "Schließen", badName: "Der Gerätename darf nur Buchstaben, Ziffern, . und _ enthalten",
      exists: "Ein Gerät namens {n} gibt es schon, bitte einen anderen Namen wählen.",
      fillIn: "Bitte ausfüllen: ", settingUp: "Wird eingerichtet...", isSetUp: "{t} ist eingerichtet",
      created: "Das Gerät <b>{n}</b> wurde angelegt", firstStart: ". Der erste Start installiert alles Nötige, das kann ein paar Minuten dauern.",
      whatCan: "Was kann {t}?", open: "{n} öffnen", another: "Weiteres Modul einrichten",
      runsOn: "Läuft auf", thisFhem: "dieser FHEM-Server", offline: "nicht verbunden",
      runsOnHelp: "Das Modul wird auf dem gewählten Rechner installiert und läuft dort, z.B. auf einem Peer in der Nähe deiner Bluetooth-Geräte.",
      createdOn: "Das Gerät <b>{n}</b> wurde angelegt und läuft auf <b>{p}</b>"
    }
  };
  var lang = /^de/i.test(navigator.language || "") ? "DE" : "EN";

  /* text in the language of FHEM, {x} is replaced by vars.x */
  function t(key, vars) {
    var text = (T[lang] && T[lang][key]) || T.EN[key];
    return text.replace(/\{(\w+)\}/g, function (m, k) { return vars && vars[k] !== undefined ? vars[k] : m; });
  }

  var categories = [
    { id: "popular", icon: "⭐" },
    { id: "home", icon: "🏠" },
    { id: "energy", icon: "☀️" },
    { id: "cars", icon: "🚗" },
    { id: "bt", icon: "📶" },
    { id: "media", icon: "🎵" },
    { id: "presence", icon: "🔍" },
    { id: "tools", icon: "🧰" }
  ];
  var byCat = {};
  categories.forEach(function (c) { byCat[c.id] = c; });
  var popular = ["autodiscovery", "matter", "matter_bridge", "zigbee2mqtt", "mcp_server", "remote_access",
                 "tuya_smartlife", "googlecast", "esphome", "openmeteo_weather"];

  /*
   * The catalog is built from the "installer" section of the manifest.json of
   * every module by manifest2modules.py.
   * id: fhempy module, name: suggested device name, single: only one device needed,
   * params: define arguments, modes: alternative argument sets (args are fixed values)
   * peer: false if the module only makes sense on the fhempy of the FHEM server
   */
  var modules = [];
  var byId = {};
  /* modules_news.json: [{id, version, date, new, added: {version, date}, changes: [...]}] */
  var news = [];
  var newsById = {};
  /* ha_catalog.json: [[integration, title, 1 if tested, reason if it can't run]] */
  var haList = [];
  /* modules new within this many days get a "New" label on their tile */
  var NEW_DAYS = 60;

  /* device name -> fhempy module of the defined fhempy devices */
  var defined = {};
  var allNames = {};
  /* fhempy servers (BindingsIo devices): [{name, local, open, alias}] */
  var servers = [];
  var view = { cat: "all", search: "" };

  function esc(t) { return $("<div>").text(t === undefined ? "" : String(t)).html(); }

  function css() {
    if ($("#fhempyModulesCss").length) return;
    $("head").append('<style id="fhempyModulesCss">' +
      "#fhempyModules{max-height:calc(100vh - 170px)!important;overflow-y:auto;font-family:var(--font,'Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif);line-height:1.35}" +
      "#fhempyModules .fmTop{display:flex;align-items:center;gap:12px;margin-bottom:10px}" +
      "#fhempyModules .fmSearch{flex:1;padding:8px 12px;border-radius:18px;border:1px solid rgba(128,128,128,0.45);font-size:var(--fs-m,14px);background:transparent;color:inherit}" +
      "#fhempyModules .fmChips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}" +
      "#fhempyModules .fmChip{padding:4px 11px;border-radius:14px;border:1px solid rgba(128,128,128,0.4);cursor:pointer;font-size:var(--fs-m,13px);user-select:none;white-space:nowrap}" +
      "#fhempyModules .fmChip.fmActive{background:#4B8BBE;border-color:#4B8BBE;color:#fff}" +
      "#fhempyModules .fmList{max-height:calc(100vh - 330px);overflow-y:auto;padding:2px 4px 4px 2px}" +
      "#fhempyModules .fmCat{font-weight:600;margin:14px 0 8px;font-size:var(--fs-m,15px)}" +
      "#fhempyModules .fmCat:first-child{margin-top:2px}" +
      "#fhempyModules .fmGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:10px}" +
      "#fhempyModules .fmTile{border:1px solid rgba(128,128,128,0.35);border-radius:12px;padding:10px;cursor:pointer;display:flex;gap:10px;align-items:flex-start;transition:transform .15s,box-shadow .15s}" +
      "#fhempyModules .fmTile:hover{transform:translateY(-2px);box-shadow:0 4px 12px rgba(0,0,0,0.15)}" +
      "#fhempyModules .fmLogo{position:relative;flex:none;width:44px;height:44px;border-radius:10px;background:#fff;display:inline-flex;align-items:center;justify-content:center;box-shadow:0 0 0 1px rgba(128,128,128,0.25);font-size:var(--fs-xl,24px)}" +
      "#fhempyModules .fmLogo img{width:34px;height:34px;object-fit:contain}" +
      "#fhempyModules .fmLogo.fmBig{width:64px;height:64px;border-radius:14px;font-size:36px}" +
      "#fhempyModules .fmLogo.fmBig img{width:50px;height:50px}" +
      "#fhempyModules .fmBadge{position:absolute;right:-6px;bottom:-5px;background:#4B8BBE;color:#fff;border-radius:50%;width:18px;height:18px;font-size:var(--fs-s,11px);line-height:18px;text-align:center;border:2px solid #fff}" +
      /* ribbon around the upper left corner of a logo, its ends are folded behind it */
      "#fhempyModules .fmRibbon{position:absolute;left:-5px;top:-5px;width:46px;height:46px;overflow:hidden;pointer-events:none}" +
      "#fhempyModules .fmRibbon:before,#fhempyModules .fmRibbon:after{content:'';position:absolute;width:5px;height:5px;background:#1f6b2c}" +
      "#fhempyModules .fmRibbon:before{right:4px;top:0}#fhempyModules .fmRibbon:after{left:0;bottom:4px}" +
      "#fhempyModules .fmRibbon b{position:absolute;z-index:1;left:-23px;top:10px;width:76px;transform:rotate(-45deg);background:#2e7d3c;color:#fff;font-size:8px;font-weight:700;line-height:12px;text-align:center;white-space:nowrap}" +
      "#fhempyModules .fmBig .fmRibbon{transform:scale(1.4);transform-origin:5px 5px}" +
      "#fhempyModules .fmTitle{font-weight:600}" +
      "#fhempyModules .fmDesc{font-size:var(--fs-s,12px);opacity:0.75;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}" +
      "#fhempyModules .fmDone{font-size:var(--fs-s,12px);color:#3fa34d;font-weight:600;margin-top:3px}" +
      "#fhempyModules .fmBtn{display:inline-block;padding:3px 14px;border-radius:12px;background:#4B8BBE;color:#fff;font-size:var(--fs-m,13px);cursor:pointer;border:none}" +
      "#fhempyModules .fmBtn.fmBig{padding:7px 22px;font-size:var(--fs-m,15px);font-weight:600}" +
      "#fhempyModules .fmBtn[disabled]{opacity:0.6;cursor:default}" +
      "#fhempyModules .fmField{margin:10px 0}" +
      "#fhempyModules .fmField label{display:block;font-weight:600;margin-bottom:3px}" +
      "#fhempyModules .fmField input[type=text],#fhempyModules .fmField input[type=password],#fhempyModules .fmField select{width:100%;margin:0;box-sizing:border-box;padding:7px 10px;border-radius:8px;border:1px solid rgba(128,128,128,0.45);font-size:var(--fs-m,14px);background:transparent;color:inherit}" +
      "#fhempyModules .fmField select option{color:#000}" +
      "#fhempyModules .fmHelp{font-size:var(--fs-s,12px);opacity:0.7;margin-top:2px}" +
      "#fhempyModules .fmMode{display:block;margin:4px 0;cursor:pointer}" +
      "#fhempyModules .fmMode input{margin:0 6px 0 0;vertical-align:-1px}" +
      "#fhempyModules .fmError{color:#d64545;margin-top:8px;white-space:pre-wrap}" +
      "#fhempyModules .fmOk{color:#3fa34d;font-weight:600;font-size:var(--fs-l,16px);margin:10px 0}" +
      "#fhempyModules .fmEmpty{opacity:0.7;margin:20px 0;text-align:center}" +
      "#fhempyModules .fmPill{display:inline-block;margin-left:6px;padding:0 7px;border-radius:9px;font-size:var(--fs-s,11px);font-weight:600;line-height:17px;vertical-align:1px;white-space:nowrap}" +
      "#fhempyModules .fmPill.fmNew{background:#3fa34d;color:#fff}" +
      "#fhempyModules .fmPill.fmUpd{background:rgba(75,139,190,0.18);color:#4B8BBE;box-shadow:inset 0 0 0 1px rgba(75,139,190,0.45)}" +
      "#fhempyModules .fmHint{font-size:var(--fs-s,12px);opacity:0.7;margin:0 0 6px}" +
      "#fhempyModules .fmRel{display:flex;align-items:baseline;gap:8px;font-weight:600;margin:16px 0 8px;font-size:var(--fs-m,14px)}" +
      "#fhempyModules .fmRel:first-child{margin-top:2px}" +
      "#fhempyModules .fmRel span{font-weight:normal;font-size:var(--fs-s,12px);opacity:0.65}" +
      "#fhempyModules .fmNews{display:flex;flex-direction:column;gap:8px}" +
      "#fhempyModules .fmNews .fmTile{align-items:flex-start}" +
      "#fhempyModules .fmChanges{margin:4px 0 0;padding-left:17px;font-size:var(--fs-s,12px);opacity:0.85}" +
      "#fhempyModules .fmChanges li{margin:1px 0}" +
      "@media (max-width:600px){#fhempyModules .fmChips{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px;scrollbar-width:none}#fhempyModules .fmHint{display:none}}" +
      "#fhempyModules .fmTile.fmOff{cursor:default;opacity:0.7;transform:none;box-shadow:none}#fhempyModules .fmOff .fmDesc{-webkit-line-clamp:4}" +
      "#fhempyModules .fmMy{font-size:var(--fs-m,13px);margin:0 0 10px}#fhempyModules .fmMy summary{cursor:pointer;opacity:0.8}#fhempyModules .fmMy>div{margin:8px 0 0 14px}#fhempyModules .fmMy p{margin:0 0 8px}#fhempyModules .fmMy .fmBtn{margin-left:8px}" +
      "#fhempyModules .fmGh{margin:0 0 12px;padding:10px 12px;border-radius:12px;border:1px solid rgba(128,128,128,0.35)}#fhempyModules .fmGh label{display:block;font-size:var(--fs-m,13px);margin-bottom:6px}#fhempyModules .fmGh>div{display:flex;gap:8px;align-items:center}" +
      "#fhempyModules .fmGh input{flex:1;min-width:0;margin:0;box-sizing:border-box;padding:7px 10px;border-radius:8px;border:1px solid rgba(128,128,128,0.45);font-size:var(--fs-m,14px);background:transparent;color:inherit}" +
      "#fhempyModules .fmWarn{margin:12px 0;padding:10px 12px;border-radius:12px;border:1px solid #d99a2b;background:rgba(217,154,43,0.14);font-size:var(--fs-m,13px)}" +
      "#fhempyModules .fmMeta{font-size:var(--fs-s,12px);opacity:0.65;margin-top:2px}" +
      "@keyframes fmSpin{to{transform:rotate(360deg)}}" +
      "#fhempyModules .fmSpin{display:inline-block;width:12px;height:12px;border-radius:50%;border:2px solid #fff;border-top-color:transparent;animation:fmSpin 1s linear infinite;vertical-align:-2px;margin-right:6px}" +
      "</style>");
  }

  /* Logos of the integrations come from Home Assistant's own collection, only
     while they are visible. Without internet or a logo the symbol stays. */
  function haLogo(domain) {
    return '<img src="https://brands.home-assistant.io/' + domain + '/icon.png" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.replaceWith(\'🧩\')">';
  }

  /* new integrations bring their logo along */
  function ghLogo(m) {
    return '<img src="' + esc(m.icon) + '" data-ha="' + m.ha + '" alt="" referrerpolicy="no-referrer" onerror="this.onerror=function(){this.replaceWith(\'🧩\')};this.src=\'https://brands.home-assistant.io/\'+this.dataset.ha+\'/icon.png\'">';
  }

  function logo(m, big) {
    var inner = m.repo && m.ha ? ghLogo(m) : m.ha ? haLogo(m.ha) : m.logo ? '<img src="' + base + m.logo + '" alt="">' : (m.icon || "🧩");
    var badge = m.badge ? '<span class="fmBadge">' + m.badge + "</span>" : "";
    var ribbon = m.tested ? '<span class="fmRibbon" role="img" aria-label="' + esc(t("haTested")) + '"><b>' + esc(t("haRibbon")) + "</b></span>" : "";
    return '<span class="fmLogo' + (big ? " fmBig" : "") + '"' + (m.tested ? ' title="' + esc(t("haTested")) + '"' : "") + ">" + inner + badge + ribbon + "</span>";
  }

  function devicesOf(id) {
    var r = [];
    for (var n in defined) if (defined[n] == id) r.push(n);
    return r.sort();
  }

  function matches(m) {
    var s = view.search.toLowerCase();
    if (!s) return true;
    /* the titles are English, the category is found in the language of the user */
    var cat = t(byCat[m.category] ? m.category : "tools");
    return (m.id + " " + m.title + " " + m.description + " " + cat).toLowerCase().indexOf(s) >= 0;
  }

  function parseDate(d) {
    var p = String(d || "").split("-");
    return p.length == 3 ? new Date(+p[0], +p[1] - 1, +p[2]) : null;
  }

  function fmtDate(d) {
    var date = parseDate(d);
    if (!date) return esc(d);
    try {
      return date.toLocaleDateString(lang == "DE" ? "de-DE" : "en-GB", { day: "numeric", month: "long", year: "numeric" });
    } catch (e) {
      return esc(d);
    }
  }

  /* the module was added within the last NEW_DAYS days */
  function isRecentNew(id) {
    var n = newsById[id];
    var date = n && n.added && parseDate(n.added.date);
    return !!date && (new Date() - date) / 86400000 <= NEW_DAYS;
  }

  function doneLine(devs) {
    return devs.length ? '<div class="fmDone">✓ ' +
      (devs.length == 1 ? esc(devs[0]) : esc(t("devices", { n: devs.length }))) + "</div>" : "";
  }

  function tile(m) {
    var pill = isRecentNew(m.id) ? '<span class="fmPill fmNew">' + esc(t("isNew")) + "</span>" : "";
    return '<div class="fmTile" data-id="' + m.id + '">' + logo(m) +
      '<div style="min-width:0"><div class="fmTitle">' + esc(m.title) + pill + "</div>" +
      '<div class="fmDesc">' + esc(m.description) + "</div>" + doneLine(devicesOf(m.id)) + "</div></div>";
  }

  /* row of the "New & updated" view: new modules with their description,
     updated ones with the release notes of their latest version */
  function newsTile(n) {
    var m = byId[n.id];
    var pill = n["new"] ? '<span class="fmPill fmNew">' + esc(t("isNew")) + "</span>"
      : '<span class="fmPill fmUpd">' + esc(t("updated")) + "</span>";
    var changes = (n.changes || []).map(function (c) { return "<li>" + esc(c) + "</li>"; }).join("");
    var desc = n["new"] ? '<div class="fmDesc">' + esc(m.description) + "</div>" : "";
    var meta = !n["new"] && n.added ? '<div class="fmMeta">' + esc(t("newSince", { v: n.added.version })) + "</div>" : "";
    return '<div class="fmTile" data-id="' + m.id + '">' + logo(m) +
      '<div style="min-width:0;flex:1"><div class="fmTitle">' + esc(m.title) + pill + "</div>" + desc +
      (changes ? '<ul class="fmChanges">' + changes + "</ul>" : "") + meta + doneLine(devicesOf(m.id)) + "</div></div>";
  }

  /* newest release first, one heading per release */
  function renderNews() {
    var list = news.filter(function (n) { return byId[n.id] && matches(byId[n.id]); });
    var html = "";
    var version = null;
    list.forEach(function (n) {
      if (n.version !== version) {
        if (version !== null) html += "</div>";
        version = n.version;
        html += '<div class="fmRel">' + esc(t("release", { v: n.version })) +
          " <span>" + fmtDate(n.date) + '</span></div><div class="fmNews">';
      }
      html += newsTile(n);
    });
    if (version !== null) html += "</div>";
    if (!list.length) {
      html = '<div class="fmEmpty">' + (view.search ? esc(t("notFound", { s: view.search })) : esc(t("newsEmpty"))) + "</div>";
    } else if (!view.search) {
      html = '<div class="fmHint">' + esc(t("newsHint")) + "</div>" + html;
    }
    $("#fhempyModules .fmList").html(html).scrollTop(0);
  }

  function haMatches(i) {
    var text = (i[0] + " " + i[1]).toLowerCase();
    return view.search.toLowerCase().split(/\s+/).every(function (word) { return text.indexOf(word) >= 0; });
  }

  function haTiles(list) {
    return '<div class="fmGrid">' + list.map(function (i) {
      /* the ribbon on the logo tells that an integration is tested */
      var text = i[3] ? T[lang].haWhy[i[3]] : i[2] ? "" : t("haUntested");
      return '<div class="fmTile' + (i[3] ? " fmOff" : "") + '" data-ha="' + i[0] + '">' + logo({ ha: i[0], tested: i[2] && !i[3] }) + '<div style="min-width:0' + (text ? "" : ";align-self:center") + '"><div class="fmTitle">' +
        esc(i[1]) + "</div>" + (text ? '<div class="fmDesc">' + esc(text) + "</div>" : "") + doneLine(devicesOf(haId(i[0]))) + "</div></div>";
    }).join("") + "</div>";
  }

  function haSection() {
    /* tested ones first, the list is sorted by title */
    var list = haList.filter(function (i) { return !i[3] && haMatches(i); }).sort(function (a, b) { return b[2] - a[2]; });
    return list.length ? '<div class="fmCat">🧩 ' + esc(t("ha")) + "</div>" + haTiles(list) : "";
  }

  /* why an integration is missing only helps who looks for it */
  function haBlocked() {
    var list = view.search ? haList.filter(function (i) { return i[3] && haMatches(i); }) : [];
    return list.length ? '<div class="fmCat">' + esc(t("haBlocked")) + "</div>" + haTiles(list) : "";
  }

  /* integrations are modules with a name after a slash, see loadDefined */
  function haId(domain) { return "ha_integration/" + domain; }

  function haName(title, domain) {
    return title.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^A-Za-z0-9]+/g, "_").replace(/^_/, "").replace(/_$/, "") || domain;
  }

  /* integration like an entry of modules.json. It runs only once, its page has the setup dialog */
  function haModule(domain) {
    var i = haList.filter(function (x) { return x[0] == domain; })[0];
    if (!i || i[3]) return null;
    return {
      id: haId(domain), title: i[1], description: t("haDesc") + (i[2] ? "" : " " + t("haUntestedDesc")), ha: domain, tested: i[2], peer: false, once: true,
      name: haName(i[1], domain),
      docs: "https://www.home-assistant.io/integrations/" + domain + "/"
    };
  }

  /* "Add integration to my Home Assistant" buttons: my.home-assistant.io
     forwards to FHEMWEB, whose attribute redirectTo leads to BindingsIo_haButton */
  var MY_URL = "https://my.home-assistant.io/redirect/_change/?redirect=config_flow_start%2F%3Fdomain%3Dwled";

  function loadMy() {
    var cmd = '{join(",", map { $_.":".AttrVal($_,"redirectTo","") } devspec2array("TYPE=FHEMWEB:FILTER=TEMPORARY!=1"))}';
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function (r) {
      var names = { "": [], fhempy_ha: [] };
      (r || "").trim().split(",").forEach(function (x) {
        var i = x.indexOf(":");
        (names[x.slice(i + 1)] || []).push(x.slice(0, i));
      });
      var on = names.fhempy_ha.length;
      var btn = function (key) { return '<button type="button" class="fmBtn" data-my="' + key + '">' + esc(t(key)) + "</button>"; };
      var html = on ? "<p>" + esc(t("myStep")).replace("{l}", '<a href="' + MY_URL + '" target="_blank" rel="noopener">my.home-assistant.io</a>') +
        "</p><p><code>" + esc(location.origin) + "</code>" + btn("myCopy") + btn("myOff") + "</p>"
        : names[""].length ? "<p>" + esc(t("myText")) + btn("myOn") + "</p>" : "<p>" + esc(t("myUsed")) + "</p>";
      $("#fhempyModules .fmMy>div").html(html).find("[data-my]").click(function () {
        var what = $(this).data("my");
        if (what == "myCopy") {
          /* the clipboard API only exists with https */
          var field = $("<textarea>").val(location.origin).insertAfter(this).trigger("select");
          document.execCommand("copy");
          field.remove();
          $(this).text(t("myCopied"));
          return;
        }
        var change = (on ? names.fhempy_ha : names[""]).map(function (n) {
          return on ? "deleteattr " + n + " redirectTo" : "attr " + n + " redirectTo fhempy_ha";
        }).join(";");
        FW_cmd(FW_root + "?cmd=" + encodeURIComponent(change) + "&XHR=1", loadMy);
      });
    });
  }

  /* owner/name of a link to GitHub or of a HACS button, "" for everything else */
  function ghRepo(text) {
    text = text.trim();
    var my = /^https?:\/\/my\.home-assistant\.io\/redirect\/(?:hacs|marketplace)_repository\/?\?(.*)$/i.exec(text);
    if (my) {
      var query = new URLSearchParams(my[1]);
      text = "github.com/" + query.get("owner") + "/" + query.get("repository");
    }
    var link = /^(?:https?:\/\/)?(?:www\.)?github\.com\/([a-z0-9-]+)\/([\w.-]+)(?:[/?#].*)?$/i.exec(text);
    var name = link ? link[2].replace(/\.git$/i, "") : "";
    return name && !/^\.*$/.test(name) ? link[1] + "/" + name : "";
  }

  /* rejects with the key of a text */
  function ghGet(url) {
    return fetch(url, { referrerPolicy: "no-referrer" }).then(function (r) {
      if (r.status === 404) return null;
      if (r.status === 403 || r.status === 429) return Promise.reject("ghLimit");
      return r.ok ? r.json() : Promise.reject("ghOffline");
    }, function () { return Promise.reject("ghOffline"); });
  }

  /* The browser only looks which integration it is, fhempy checks if it can run */
  function ghLook(repo) {
    var api = "https://api.github.com/repos/" + repo, raw = "https://raw.githubusercontent.com/" + repo + "/HEAD/";
    var manifest = function (folder) {
      return ghGet(raw + folder + "manifest.json").then(function (m) {
        return m && /^[a-z0-9_]+$/.test(m.domain) ? { manifest: m, icon: raw + folder + "brand/icon.png" } : null;
      });
    };
    return ghGet(api + "/contents/custom_components").then(function (list) {
      if (list === null) {
        /* the repository itself may be the integration */
        return manifest("").then(function (found) {
          return found || ghGet(api).then(function (r) { return Promise.reject(r === null ? "ghNotFound" : "ghNone"); });
        });
      }
      var folders = (Array.isArray(list) ? list : []).filter(function (f) { return f.type === "dir"; });
      return folders.reduce(function (before, f) {
        return before.then(function (found) { return found || manifest("custom_components/" + encodeURIComponent(f.name) + "/"); });
      }, Promise.resolve(null));
    }).then(function (found) {
      if (!found) return Promise.reject("ghNone");
      if (!found.manifest.config_flow) return Promise.reject("ghYaml");
      return found;
    });
  }

  function ghModule(repo, found) {
    var domain = found.manifest.domain, title = String(found.manifest.name || domain);
    var builtIn = haList.some(function (i) { return i[0] === domain && !i[3]; });
    return {
      id: haId(domain), title: title, description: t("ghDesc") + (builtIn ? " " + t("ghBuiltIn") : ""), ha: domain, repo: repo, icon: found.icon,
      peer: false, once: true, args: [repo], name: haName(title, domain), docs: "https://github.com/" + repo
    };
  }

  function renderGithub(repo) {
    var div = $("#fhempyModules");
    div.html('<div><a href="#" class="fmBack">' + esc(t("back")) + '</a></div><div class="fmEmpty">' + esc(t("ghLoading", { r: repo })) + "</div>");
    div.find(".fmBack").click(function (e) { e.preventDefault(); renderMain(); });
    var state = div.find(".fmEmpty");
    /* the user may have left the view meanwhile */
    var here = function () { return state.closest("body").length > 0; };
    buttons([{ text: t("backBtn"), click: renderMain }]);
    ghLook(repo).then(function (found) {
      if (here()) renderDetail(ghModule(repo, found));
    }).catch(function (key) {
      if (here()) state.attr("class", "fmError").text(T.EN[key] ? t(key) : t("ghOffline"));
    });
  }

  function ghForm() {
    return '<form class="fmGh"><label for="fmGhLink"><b>' + esc(t("gh")) + "</b><br>" + esc(t("ghHint")) + '</label><div><input id="fmGhLink" type="text" inputmode="url" autocomplete="off" placeholder="' +
      esc(t("ghPlaceholder")) + '"><button type="submit" class="fmBtn">' + esc(t("ghNext")) + '</button></div><div class="fmError"></div></form>';
  }

  function ghSubmit(e) {
    e.preventDefault();
    var link = $("#fmGhLink").val(), repo = ghRepo(link) || ghRepo("github.com/" + link.trim());
    if (repo) renderGithub(repo);
    else $("#fhempyModules .fmGh .fmError").text(t("ghBad"));
  }

  function renderList() {
    var repo = ghRepo(view.search);
    if (repo) {
      $("#fhempyModules .fmList").html('<div class="fmGrid"><div class="fmTile" data-gh="' + esc(repo) + '">' + logo({}) + '<div style="min-width:0"><div class="fmTitle" style="overflow-wrap:anywhere">' +
        esc(repo) + '</div><div class="fmDesc">' + esc(t("ghOpen")) + "</div></div></div></div>");
      return;
    }
    if (view.cat == "news") {
      renderNews();
      return;
    }
    if (view.cat == "ha") {
      var count = haList.filter(function (i) { return !i[3]; }).length;
      $("#fhempyModules .fmList").html((view.note ? '<div class="fmError">' + esc(view.note) + "</div>" : "") +
        '<div class="fmHint">' + esc(t("haHint", { n: count })) + "</div>" +
        (view.search ? "" : ghForm() + '<details class="fmMy"><summary>' + esc(t("my")) + "</summary><div></div></details>") +
        (haSection() + haBlocked() || '<div class="fmEmpty">' + esc(t("notFound", { s: view.search })) + "</div>")).scrollTop(0);
      $("#fhempyModules .fmGh").on("submit", ghSubmit);
      $("#fhempyModules .fmMy").on("toggle", function () { if (this.open) loadMy(); });
      return;
    }
    var html = "";
    var shown = 0;
    function section(cat, list) {
      list = list.filter(matches);
      if (!list.length) return;
      shown += list.length;
      html += '<div class="fmCat">' + cat.icon + " " + esc(t(cat.id)) + '</div><div class="fmGrid">' +
        list.map(tile).join("") + "</div>";
    }
    categories.forEach(function (c) {
      if (view.cat != "all" && view.cat != c.id) return;
      /* while searching, every module shows up once in its own category */
      if (c.id == "popular") {
        if (!view.search) section(c, popular.map(function (id) { return byId[id]; }).filter(Boolean));
        return;
      }
      section(c, modules.filter(function (m) { return (byCat[m.category] ? m.category : "tools") == c.id; }));
    });
    /* hundreds of them, without a search they have their own view */
    var ha = view.cat == "all" && view.search ? haSection() : "";
    html += ha;
    if (!shown && !ha) html = '<div class="fmEmpty">' + esc(t("notFound", { s: view.search })) +
      ' <a href="https://github.com/fhempy/fhempy#-modules" target="_blank">' + esc(t("allOnGithub")) + "</a></div>";
    $("#fhempyModules .fmList").html(html).scrollTop(0);
  }

  function renderMain() {
    var chips = '<span class="fmChip" data-cat="all">' + esc(t("all")) + "</span>" +
      (news.length ? '<span class="fmChip" data-cat="news">🆕 ' + esc(t("news")) + "</span>" : "") +
      categories.map(function (c) {
        return '<span class="fmChip" data-cat="' + c.id + '">' + c.icon + " " + esc(t(c.id)) + "</span>";
      }).join("") +
      (haList.length ? '<span class="fmChip" data-cat="ha">🧩 ' + esc(t("ha")) + "</span>" : "");
    $("#fhempyModules").html(
      '<div class="fmTop"><input class="fmSearch" type="search" placeholder="🔍 ' +
      esc(t("search", { n: modules.length })) + '" value="' + esc(view.search) + '"></div>' +
      '<div class="fmChips">' + chips + '</div><div class="fmList"></div>');
    $("#fhempyModules .fmChip[data-cat='" + view.cat + "']").addClass("fmActive");
    renderList();
    $("#fhempyModules .fmSearch").on("input", function () {
      view.search = $(this).val().trim();
      view.note = "";
      renderList();
    }).focus();
    $("#fhempyModules .fmChip").click(function () {
      view.cat = $(this).data("cat");
      $("#fhempyModules .fmChip").removeClass("fmActive");
      $(this).addClass("fmActive");
      renderList();
    });
    $("#fhempyModules .fmList").on("click", ".fmTile", function () {
      if ($(this).is("[data-gh]")) {
        renderGithub($(this).attr("data-gh"));
        return;
      }
      var m = $(this).is("[data-ha]") ? haModule($(this).attr("data-ha")) : byId[$(this).data("id")];
      if (m) renderDetail(m);
    });
    buttons([{ text: t("close"), click: close }]);
  }

  function freeName(name) {
    var n = name, i = 2;
    while (allNames[n]) n = name + "_" + i++;
    return n;
  }

  function field(prm, i) {
    var id = "fmParam" + i;
    var label = esc(prm.label) + (prm.optional ? ' <span style="font-weight:normal;opacity:0.6">(' + esc(t("optional")) + ")</span>" : "");
    var input;
    if (prm.options) {
      input = '<select id="' + id + '">' + (prm.optional ? '<option value=""></option>' : "") +
        prm.options.map(function (o) { return "<option>" + esc(o) + "</option>"; }).join("") + "</select>";
    } else {
      input = '<input id="' + id + '" type="' + (prm.secret ? "password" : "text") + '" placeholder="' +
        esc(prm.placeholder) + '" autocomplete="off">';
    }
    return '<div class="fmField"><label for="' + id + '">' + label + "</label>" + input +
      (prm.help ? '<div class="fmHelp">' + esc(prm.help) + "</div>" : "") + "</div>";
  }

  function modeOf(m) {
    if (!m.modes) return { args: m.args || [], params: m.params || [] };
    return m.modes[+$("input[name=fmMode]:checked").val() || 0];
  }

  function renderParams(m) {
    var mode = modeOf(m);
    $("#fhempyModules .fmParams").html(mode.params.map(field).join(""));
    center();
  }

  /* "Runs on": only with peers, the fhempy of this FHEM server is preselected */
  function runsOn(m) {
    var local = servers.filter(function (s) { return s.local; })[0];
    var peers = servers.filter(function (s) { return !s.local; });
    if (m.peer === false || !local || !peers.length) return "";
    var option = function (s) {
      var label = s.alias && s.alias != s.name ? s.alias + " (" + s.name + ")" : s.name;
      if (s.local) label += " – " + t("thisFhem");
      else if (!s.open) label += " – " + t("offline");
      return '<option value="' + (s.local ? "" : esc(s.name)) + '"' + (s.local ? " selected" : "") +
        (s.local || s.open ? "" : " disabled") + ">" + esc(label) + "</option>";
    };
    return '<div class="fmField"><label for="fmServer">' + esc(t("runsOn")) + '</label><select id="fmServer">' +
      [local].concat(peers).map(option).join("") + '</select><div class="fmHelp">' + esc(t("runsOnHelp")) + "</div></div>";
  }

  /* text as Perl string */
  function perlString(v) {
    return "'" + v.replace(/[\\']/g, "\\$&") + "'";
  }

  /* FHEM define argument: quoted if needed, ; doubled for the command line */
  function arg(v) {
    v = v.replace(/;/g, ";;");
    return /[\s"]/.test(v) ? '"' + v.replace(/"/g, '\\"') + '"' : v;
  }

  function renderDetail(m) {
    var devs = devicesOf(m.id);
    var existing = devs.length ? '<div class="fmDone" style="margin-top:6px">✓ ' + esc(t("setupAlready")) +
      devs.map(function (n) {
        return '<a href="' + FW_root + "?detail=" + encodeURIComponent(n) + '">' + esc(n) + "</a>";
      }).join(", ") + "</div>" : "";
    var n = newsById[m.id];
    var last = n ? '<div class="fmMeta">' + (n["new"] ? '<span class="fmPill fmNew" style="margin:0 6px 0 0">' + esc(t("isNew")) + "</span>" : "") +
      esc(t("lastChange", { v: n.version })) + " (" + fmtDate(n.date) + ")</div>" : "";
    var modes = m.modes ? '<div class="fmField"><label>' + esc(t("howConnect")) + "</label>" +
      m.modes.map(function (mo, i) {
        return '<label class="fmMode" style="font-weight:normal"><input type="radio" name="fmMode" value="' + i + '"' +
          (i ? "" : " checked") + "> " + esc(mo.label) + "</label>";
      }).join("") + "</div>" : "";
    var warning = m.repo ? '<div class="fmWarn"><b>⚠️ ' + esc(t("ghWarnTitle")) + "</b><br>" + esc(t("ghWarn", { o: m.repo.split("/")[0] })) + "</div>" : "";
    var action = t(m.repo ? "ghTrust" : "setup");
    $("#fhempyModules").html(
      '<div><a href="#" class="fmBack">' + esc(t("back")) + "</a></div>" +
      '<div style="display:flex;gap:14px;align-items:center;margin:12px 0">' + logo(m, true) +
      '<div><div class="fmTitle" style="font-size:var(--fs-l,18px)">' + esc(m.title) + "</div>" +
      '<div style="font-size:var(--fs-m,13px);opacity:0.8">' + esc(m.description) + "</div>" +
      '<div style="font-size:var(--fs-s,12px);margin-top:3px"><a href="' + (m.docs || docs + m.id) + '" target="_blank">' + esc(t("docs")) + "</a>" +
      (m.docs ? "" : " · " + esc(t("module")) + " " + esc(m.id)) + "</div>" + last + existing + "</div></div>" +
      '<div class="fmForm"' + (m.once && devs.length ? ' style="display:none"' : "") + ">" + warning + modes +
      '<div class="fmField"><label for="fmName">' + esc(t("devName")) + '</label><input id="fmName" type="text" value="' +
      esc(freeName(m.name)) + '"></div>' + runsOn(m) + '<div class="fmParams"></div><div class="fmError"></div></div>');
    renderParams(m);
    $("#fhempyModules input[name=fmMode]").change(function () { renderParams(m); });
    $("#fhempyModules .fmBack").click(function (e) { e.preventDefault(); renderMain(); });
    $("#fhempyModules input").keydown(function (e) { if (e.which == 13) setup(m); });
    buttons([
      m.once && devs.length ? { text: t("open", { n: devs[0] }), click: function () { openDevice(devs[0]); } }
        : { text: action, "class": "fmSetupBtn", click: function () { setup(m); } },
      { text: t("backBtn"), click: renderMain }
    ]);
    var first = $("#fhempyModules .fmParams input, #fhempyModules .fmParams select").first();
    (first.length ? first : $("#fmName")).focus();
  }

  function setup(m) {
    var btn = $(".fmSetupBtn");
    if (btn.prop("disabled")) return;
    var err = $("#fhempyModules .fmError");
    var name = $("#fmName").val().trim();
    if (!/^[A-Za-z0-9._]+$/.test(name)) {
      err.text(t("badName"));
      return;
    }
    if (allNames[name]) {
      err.text(t("exists", { n: name }));
      return;
    }
    var mode = modeOf(m);
    var args = mode.args.slice();
    var missing = [];
    var empty = null;
    mode.params.forEach(function (prm, i) {
      var v = ($("#fmParam" + i).val() || "").trim();
      if (v === "") {
        if (!prm.optional) missing.push(prm.label);
        else if (!empty) empty = prm.label;
        return;
      }
      /* optional arguments are positional, a later one needs the earlier ones */
      if (empty) {
        missing.push(empty);
        empty = null;
      }
      if (prm.multi) v.split(/\s+/).forEach(function (x) { args.push(arg(x)); });
      else args.push(arg(v));
    });
    if (missing.length) {
      err.text(t("fillIn") + missing.join(", "));
      return;
    }
    err.text("");
    btn.prop("disabled", true).html('<span class="fmSpin"></span>' + esc(t("settingUp")));
    var def = name + " fhempy " + m.id.replace("/", " ") + (args.length ? " " + args.join(" ") : "");
    var peer = $("#fmServer").val() || "";
    /* new fhempy devices use the local fhempy on their own. FHEM loads
       10_fhempy.pm with the first fhempy device, it might be this one */
    var cmd = peer ? '{LoadModule("fhempy");;fhempy_defineOn(' + perlString(peer) + "," + perlString(def) + ")}" : "define " + def;
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function (r) {
      r = (r || "").replace(/[\r\n]+$/, "");
      if (r !== "") {
        btn.prop("disabled", false).text(t(m.repo ? "ghTrust" : "setup"));
        err.text(r.replace(/<br>/g, "\n").replace(/<[^>]+>/g, ""));
        return;
      }
      defined[name] = m.id;
      allNames[name] = 1;
      if (m.once) {
        waitForPage(name, function () { openDevice(name, "&ha_add=1"); }, 40);
        return;
      }
      done(m, name, peer);
    });
  }

  /* the first device of a module has its page as soon as fhempy loaded the module */
  function waitForPage(name, done, tries) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent("get " + name + " status") + "&XHR=1", function (r) {
      if (tries && !/^\s*\{/.test(r || "")) setTimeout(function () { waitForPage(name, done, tries - 1); }, 500);
      else done();
    });
  }

  function openDevice(name, params) {
    location.href = FW_root + "?detail=" + encodeURIComponent(name) + (params || "");
  }

  function done(m, name, peer) {
    $("#fhempyModules").html(
      '<div style="text-align:center;padding:10px 0">' + logo(m, true) +
      '<div class="fmOk">✓ ' + esc(t("isSetUp", { t: m.title })) + "</div>" +
      "<div>" + t(peer ? "createdOn" : "created", { n: esc(name), p: esc(peer) }) + (m.category == "bt" || m.id == "matter" || m.id == "zigbee2mqtt" ?
        esc(t("firstStart")) : ".") + "</div>" +
      '<div style="margin-top:6px;font-size:var(--fs-m,13px)"><a href="' + docs + m.id + '" target="_blank">' + esc(t("whatCan", { t: m.title })) + "</a></div></div>");
    buttons([
      { text: t("open", { n: name }), click: function () { openDevice(name); } },
      { text: t("another"), click: renderMain },
      { text: t("close"), click: close }
    ]);
  }

  function buttons(list) {
    var d = $("#fhempyModules");
    if (!d.dialog("instance")) return;
    d.dialog("option", "buttons", list);
    center();
  }

  /* the content changed, keep the dialog on the screen */
  function center() {
    var d = $("#fhempyModules");
    if (d.dialog("instance")) d.dialog("option", "position", { my: "center", at: "center", of: window });
  }

  function close() {
    $("#fhempyModules").dialog("close");
  }

  function loadCatalog(cb) {
    if (modules.length) {
      cb();
      return;
    }
    $.ajax({ url: base + "modules.json", dataType: "json", cache: false })
      .done(function (list) {
        modules = list;
        byId = {};
        modules.forEach(function (m) { byId[m.id] = m; });
        loadNews(cb);
      })
      .fail(function (xhr, status, error) { cb(error || status); });
  }

  /* older fhempy versions have no modules_news.json, the view is hidden then */
  function loadNews(cb) {
    $.ajax({ url: base + "modules_news.json", dataType: "json", cache: false })
      .done(function (list) {
        news = $.isArray(list) ? list.filter(function (n) { return byId[n.id]; }) : [];
        newsById = {};
        news.forEach(function (n) { newsById[n.id] = n; });
      })
      .always(function () { loadHa(cb); });
  }

  function loadHa(cb) {
    $.ajax({ url: base + "ha_catalog.json", dataType: "json", cache: false })
      .done(function (list) { haList = $.isArray(list) ? list : []; })
      .always(function () { cb(); });
  }

  function loadDefined(cb) {
    /* "ha_integration wled" and "ha_integration wled <owner>/<name>" become ha_integration/wled, without the devices of it ("ha_integration wled <key>") */
    var cmd = '{join(",", map {$_.":".(InternalVal($_,"DEF","") =~ m/^(ha_integration) (\\w+)(?: \\S+\\/\\S+)?$/ ? "$1/$2" : InternalVal($_,"FHEMPYTYPE",""))} devspec2array("TYPE=fhempy"))."|".join(",", devspec2array(".*"))."|".AttrVal("global","language","EN")."|".' +
      'join(",", map {join(":", $_, InternalVal($_,"localBinding",0) ? 1 : 0, DevIo_IsOpen($defs{$_}) ? 1 : 0, AttrVal($_,"alias","") =~ tr/,:|/ /r)} devspec2array("TYPE=BindingsIo:FILTER=BindingType=fhempy"))}';
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", function (r) {
      var parts = (r || "").replace(/[\r\n]+$/, "").split("|");
      defined = {};
      allNames = {};
      (parts[0] || "").split(",").forEach(function (d) {
        var x = d.split(":");
        if (x[0] && x[1]) defined[x[0]] = x[1];
      });
      (parts[1] || "").split(",").forEach(function (n) { if (n) allNames[n] = 1; });
      if (parts.length > 2) lang = parts[2].toUpperCase() == "DE" ? "DE" : "EN";
      servers = (parts[3] || "").split(",").map(function (s) {
        var x = s.split(":");
        return { name: x[0], local: x[1] == "1", open: x[2] == "1", alias: x[3] || "" };
      }).filter(function (s) { return s.name && allNames[s.name]; });
      cb();
    });
  }

  window.fhempyModules = function (search, open) {
    css();
    $("#fhempyModules").remove();
    view = { cat: "all", search: search || "" };
    var div = $('<div id="fhempyModules"></div>');
    $("body").append(div);
    div.html('<div class="fmEmpty">' + esc(t("loading")) + "</div>");
    div.dialog({
      modal: true,
      title: t("title"),
      width: Math.min(820, $(window).width() - 20),
      close: function () { $(this).remove(); }
    });
    /* attr global language decides, the browser language until it is known */
    loadDefined(function () {
      div.dialog("option", "title", t("title"));
      loadCatalog(function (err) {
        if (err) {
          div.html('<div class="fmError">' + esc(t("loadError") + err) + "</div>");
          buttons([{ text: t("close"), click: close }]);
          return;
        }
        if (open && open.ha !== undefined) {
          var repo = ghRepo("github.com/" + open.ha);
          if (repo) {
            view.cat = "ha";
            renderGithub(repo);
            return;
          }
          var ha = haModule(open.ha);
          if (ha) {
            renderDetail(ha);
            return;
          }
          view = { cat: "ha", search: open.ha, note: open.ha ? "" : t("haOther") };
        }
        if (!open || !byId[open.id]) {
          renderMain();
          return;
        }
        renderDetail(byId[open.id]);
        $.each(open.prefill || {}, function (i, v) { $("#fmParam" + i).val(v); });
      });
    });
  };
})();
