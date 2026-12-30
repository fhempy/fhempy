/* Page of the energy manager (fhempy energy_manager): what happens right now
   and why, the managed devices, the next 24 hours, what was saved. The page
   asks for few things, everything else is behind "more options". */
/* global fhempyPageApi, $ */
function fhempyEnergy(device) {
  "use strict";
  // every text as [German, English]
  var TEXTS = {
    title: ["Energie-Manager", "Energy manager"], loading: ["Lädt …", "Loading …"],
    modeAuto: ["Automatik", "Automatic"], modeAdvice: ["Nur Tipps", "Only advice"], modeOff: ["Aus", "Off"],
    solar: ["Sonne", "Solar"], load: ["Haus", "House"], buy: ["Netzbezug", "From grid"], sell: ["Einspeisung", "To grid"],
    grid: ["Netz", "Grid"], battery: ["Akku", "Battery"], soc: ["Akkustand", "Battery level"], price: ["Strompreis", "Price"], charging: ["lädt", "charging"], discharging: ["entlädt", "discharging"],
    devices: ["Geräte", "Devices"], orderHelp: ["Von oben nach unten: Das erste Gerät bekommt die Sonne zuerst.", "From top to bottom: the first device gets the sun first."],
    add: ["Gerät hinzufügen", "Add device"], edit: ["Einstellungen", "Settings"], up: ["Weiter nach oben", "Move up"],
    runNow: ["Jetzt an", "Run now"], pause: ["Pause", "Pause"], resume: ["Automatik", "Automatic"],
    st: { running: ["Läuft", "Running"], waiting: ["Wartet", "Waiting"], done: ["Fertig", "Done"], paused: ["Pause", "Paused"], hint: ["Tipp", "Advice"], advice: ["Tipp", "Advice"], off: ["Aus", "Off"], problem: ["Problem", "Problem"] },
    today: ["Heute", "Today"], of: ["von", "of"],
    noDevices: ["Noch kein Gerät. Womit möchtest du anfangen?", "No device yet. What do you want to start with?"],
    found: ["Das habe ich gefunden", "This is what I found"],
    foundHelp: ["Kurz prüfen, ob die Werte stimmen. Alles lässt sich später ändern.", "Please check the values. Everything can be changed later."],
    foundNone: ["Ich habe weder Wechselrichter noch Stromzähler erkannt. Wähle die Werte selbst aus, oder nutze nur die Strompreise.", "I found neither an inverter nor an electricity meter. Choose the values yourself, or only use the prices."],
    fits: ["Passt", "Looks good"], change: ["Ändern", "Change"],
    next: ["Die nächsten 24 Stunden", "The next 24 hours"],
    fcToday: ["Sonne heute: {x} kWh", "Solar today: {x} kWh"], fcTomorrow: ["morgen: {x} kWh", "tomorrow: {x} kWh"],
    fcLearn: ["Die Prognose lernt deine Anlage noch kennen und wird jeden Tag genauer.", "The forecast is still learning your system and gets better every day."],
    fcPlace: ["Für die Sonnenprognose fehlt der Standort.", "The solar forecast needs a location."],
    chSolar: ["Solarprognose (kW)", "Solar forecast (kW)"], chPrice: ["Strompreis (ct/kWh)", "Price (ct/kWh)"], chPlan: ["Geplant", "Planned"], unknown: ["geschätzt", "estimated"], table: ["Als Tabelle", "As table"], time: ["Uhrzeit", "Time"],
    saved: ["Gespart", "Saved"], days30: ["30 Tage", "30 days"], total: ["Gesamt", "Total"], sunShare: ["{x} % Sonne", "{x} % solar"],
    savedHelp: ["Verglichen mit Netzstrom zum Durchschnittspreis, die entgangene Einspeisung ist abgezogen.", "Compared with grid power at the average price, the missed feed-in is subtracted."],
    diary: ["Was ist passiert?", "What happened?"], diaryNone: ["Noch nichts geschaltet.", "Nothing switched yet."], on: ["an", "on"], off: ["aus", "off"],
    house: ["Haus und Strompreis", "House and price"],
    choose: ["Welches Gerät?", "Which device?"], chooseHelp: ["Alles, was sich in FHEM ein- und ausschalten lässt.", "Everything FHEM can switch on and off."],
    suggested: ["Vorschläge", "Suggestions"], others: ["Alle anderen", "All others"], search: ["Suchen …", "Search …"],
    noSwitch: ["Gerät ohne Schalter", "Device without a switch"], noSwitchHelp: ["Zum Beispiel die Waschmaschine: Ich sage dir die beste Startzeit.", "For example the washing machine: I tell you the best time to start."],
    when: ["Wann soll es laufen?", "When should it run?"],
    sun: ["Nur mit Sonne", "Only with sun"], sunHelp: ["Läuft, wenn genug Überschuss da ist.", "Runs when there is enough surplus."],
    daily: ["Jeden Tag", "Every day"], dailyHelp: ["Läuft eine bestimmte Zeit, mit Sonne oder so günstig wie möglich.", "Runs for some time, with sun or as cheap as possible."],
    hint: ["Nur Tipp", "Only advice"], hintHelp: ["Schaltet nichts, zeigt die beste Startzeit.", "Switches nothing, shows the best time to start."],
    name: ["Name", "Name"], namePh: ["Waschmaschine", "Washing machine"],
    hours: ["Wie lange pro Tag?", "How long per day?"], hoursHint: ["Wie lange läuft es?", "How long does it run?"], hoursU: ["Stunden", "hours"],
    kwh: ["Oder wie viel Energie?", "Or how much energy?"], kwhHelp: ["Praktisch fürs Auto, zählt statt der Stunden.", "Handy for the car, used instead of the hours."],
    until: ["Fertig bis", "Finished by"], untilHelp: ["Leer: bis Mitternacht", "Empty: until midnight"],
    power: ["Leistung", "Power"], powerAuto: ["Leer: Das Gerät misst selbst, ich lerne es.", "Empty: the device measures it, I learn it."], powerHelp: ["Steht meist auf dem Typenschild.", "Usually on the label of the device."],
    more: ["Mehr Möglichkeiten", "More options"],
    extra: ["Danach mit Sonne weiterlaufen", "Keep running with sun after that"],
    block: ["Am Stück laufen lassen", "Run without interruption"],
    notify: ["Benachrichtigen, wenn die beste Zeit beginnt", "Notify me when the best time begins"],
    sunSharePct: ["Anteil Sonne zum Starten", "Share of solar power to start"], sunShareHelp: ["100 %: nur Überschuss. Mit 50 % darf die Hälfte aus dem Netz kommen.", "100 %: only surplus. With 50 % half of it may come from the grid."],
    priceMax: ["Auch laufen, wenn Strom billiger ist als", "Also run if power is cheaper than"], priceMaxHelp: ["Leer: aus", "Empty: off"],
    minOn: ["Mindestens an", "At least on"], minOff: ["Mindestens aus", "At least off"], minutes: ["Minuten", "minutes"],
    onlyIf: ["Nur wenn", "Only if"], onlyIfHelp: ["Gerät:Wert, z. B. Auto:plugged=1", "Device:reading, e.g. Car:plugged=1"],
    doneIf: ["Fertig, sobald", "Done as soon as"], doneIfHelp: ["z. B. Auto:soc>=80 oder Boiler:temperature>=60", "e.g. Car:soc>=80 or Boiler:temperature>=60"],
    onCmd: ["Befehl zum Einschalten", "Command to switch on"], offCmd: ["Befehl zum Ausschalten", "Command to switch off"],
    levelCmd: ["Befehl für die Stärke", "Command for the level"], levelHelp: ["Für Wallbox oder Heizstab: Die Leistung folgt der Sonne. Leer: nur an und aus.", "For a wallbox or heating rod: the power follows the sun. Empty: only on and off."],
    levelUnit: ["Einheit", "Unit"], levelMin: ["Kleinster Wert", "Lowest value"], levelMax: ["Größter Wert", "Highest value"],
    units: { A1: ["Ampere, 1-phasig", "Ampere, 1 phase"], A3: ["Ampere, 3-phasig", "Ampere, 3 phases"], W: ["Watt", "Watt"], "%": ["Prozent", "Percent"] },
    gRules: ["Regeln", "Rules"], gProtect: ["Gerät schonen", "Protect the device"], gLevel: ["Leistung stufenlos regeln", "Adjust the power"], gNames: ["Name und Befehle", "Name and commands"],
    assumed: ["angenommen, trag deinen Preis ein", "assumed, enter your price"], tariffNow: ["Fester Preis", "Fixed price"],
    save: ["Speichern", "Save"], cancel: ["Abbrechen", "Cancel"], back: ["Zurück", "Back"], remove: ["Nicht mehr steuern", "Stop managing"], removeSure: ["Wirklich entfernen?", "Really remove?"],
    working: ["Einen Moment …", "One moment …"],
    houseHelp: ["Woher kommen die Werte? Der wichtigste ist der Stromzähler am Netzanschluss.", "Where do the values come from? The most important one is the meter at the grid."],
    src: { solar: ["Solarleistung", "Solar power"], grid: ["Netzleistung", "Grid power"], load: ["Hausverbrauch", "House consumption"], battery: ["Akkuleistung", "Battery power"], soc: ["Akkustand", "Battery level"], price: ["Strompreis", "Price"], "export": ["Einspeisung (nur wenn getrennt gemessen)", "Feed-in (only if measured separately)"] },
    auto: ["Automatisch", "Automatic"], none: ["Gibt es nicht", "Not available"], nothing: ["Nichts gefunden", "Nothing found"], now: ["gerade", "now"],
    flip: ["Falsche Richtung? Umdrehen", "Wrong direction? Flip"], unitAsk: ["Watt oder Kilowatt?", "Watt or kilowatt?"], unitAuto: ["selbst erkennen", "detect"],
    unitWait: ["Einheit noch unklar", "Unit not clear yet"], gone: ["kein Wert", "no value"],
    flowBuy: ["Bezug", "bought"], flowSell: ["Einspeisung", "sold"],
    tariff: ["Dein Stromtarif", "Your tariff"], fixed: ["Fester Preis", "Fixed price"], market: ["Börsenpreis", "Exchange price"], dev: ["Aus FHEM", "From FHEM"], devHelp: ["Zum Beispiel Tibber: Das Gerät oben bei Strompreis wählen.", "For example Tibber: choose the device above at price."],
    ct: ["ct/kWh", "ct/kWh"], feedIn: ["Einspeisung bringt", "Feed-in earns"], night: ["Nachttarif", "Night tariff"], nightFrom: ["von", "from"], nightTo: ["bis", "to"], nightHelp: ["Leer: kein Nachttarif", "Empty: no night tariff"],
    zone: ["Preiszone", "Price zone"], vat: ["Umsatzsteuer %", "VAT %"], surcharge: ["Netz, Abgaben, Aufschlag", "Grid fees, taxes, markup"], surchargeHelp: ["Alles, was zum Börsenpreis dazukommt, brutto", "Everything on top of the exchange price, including VAT"],
    batteryH: ["Akku", "Battery"], batFirst: ["Akku zuerst laden bis", "Charge the battery first up to"], batFirstHelp: ["Darüber dürfen die Geräte die Sonne nutzen. 0 %: Geräte zuerst.", "Above it the devices may use the sun. 0 %: devices first."], batKwh: ["Größe des Akkus", "Size of the battery"],
    placeH: ["Sonnenprognose", "Solar forecast"], place: ["Adresse oder Ort", "Address or town"], placeHelp: ["Für die Wetterdaten. Leer: Standort von FHEM", "For the weather data. Empty: location of FHEM"], placeNow: ["Aktuell: {x}", "Currently: {x}"], kwp: ["Größe der Solaranlage", "Size of the solar system"], kwpHelp: ["Leer: wird gelernt", "Empty: is learned"],
    limits: ["Grenzen", "Limits"], maxGrid: ["Höchstens aus dem Netz", "At most from the grid"], maxGridHelp: ["Schützt den Hausanschluss. Leer: keine Grenze", "Protects the connection of the house. Empty: no limit"], reserve: ["Immer übrig lassen", "Always leave"], reserveHelp: ["Überschuss, den die Geräte nicht nutzen", "Surplus the devices don't use"]
  };
  var ICONS = { car: "🚗", water: "🚿", pool: "🏊", heatpump: "♨️", washer: "🧺", climate: "❄️", pump: "💧", "": "🔌" };
  var ROLES = ["solar", "grid", "battery", "soc", "load", "price", "export"];
  var api = fhempyPageApi(device), root = $("#fhempyEnergy");
  var S = null, choices = null, view = "main", form = null, timer = null, confirmRemove = false, openParts = {}, message = "";

  // --- small helpers ---
  function pick(entry) { return api.lang === "DE" ? entry[0] : entry[1]; }
  function t(key, sub) { var e = TEXTS[key]; return pick(sub === undefined ? e : e[sub] || ["", ""]); }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html().replace(/"/g, "&quot;"); }
  function fill(text, x) { return text.replace("{x}", function () { return x; }); }
  function num(v, digits) { return (Number(v) + 0).toLocaleString(api.lang === "DE" ? "de-DE" : "en-GB", { minimumFractionDigits: digits || 0, maximumFractionDigits: digits || 0 }); }
  function watt(v) { if (v === null || v === undefined) return "–"; return Math.abs(v) >= 1000 ? num(v / 1000, 1) + " kW" : num(v) + " W"; }
  function euro(v) { return num(Math.abs(v) < 0.005 ? 0 : v, 2) + " €"; }
  function clock(ts) { var d = new Date(ts * 1000); return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2); }
  function duration(s) { var m = Math.round(s / 60); return Math.floor(m / 60) + ":" + ("0" + m % 60).slice(-2) + " h"; }
  function plain(v) { return v ? String(v).replace(".", api.lang === "DE" ? "," : ".") : ""; }

  function css() {
    if ($("#fhempyEnergyCss").length) return;
    var line = "var(--md-outline-variant,#E1E5EA)", card = "var(--md-lowest,#fff)", muted = "var(--md-on-surface-variant,#5B6470)", text = "var(--md-on-surface,#1C2128)", main = "var(--md-primary,#2F6DB0)", soft = "var(--md-high,#E9EDF2)";
    $("head").append('<style id="fhempyEnergyCss">' +
      "#fhempyEnergy{--em-sun:var(--p-yellow,#d28e05);--em-price:var(--p-blue,#257de0);--em-plan:var(--p-green,#008a17);font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:" + text + ";background:var(--md-low,#F4F5F7);border-radius:16px;padding:18px;margin:0 0 16px;max-width:920px;text-align:left;font-size:15px;line-height:1.45;font-variant-numeric:tabular-nums}" +
      "#fhempyEnergy *{box-sizing:border-box}#fhempyEnergy.busy{opacity:.6;pointer-events:none}" +
      "#fhempyEnergy h2,#fhempyEnergy h3{color:inherit;margin:0;font-weight:600;letter-spacing:0}#fhempyEnergy .em-h4{font-size:15px;font-weight:600;color:inherit;margin:16px 0 0;padding:0}#fhempyEnergy h2{font-size:22px}#fhempyEnergy h3{font-size:17px}" +
      ".em-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 14px}.em-head h2{flex:1}" +
      ".em-card{background:" + card + ";border:1px solid " + line + ";border-radius:16px;padding:16px;margin:0 0 12px}.em-cardh{display:flex;align-items:center;gap:10px;margin:0 0 4px}.em-cardh h3{flex:1}" +
      ".em-m{color:" + muted + ";font-size:13px;margin:0 0 10px}.em-big{font-size:24px;font-weight:600;line-height:1.25;margin:0 0 12px}" +
      "#fhempyEnergy button{font:inherit;cursor:pointer;margin:0}#fhempyEnergy .em-b{border:1px solid var(--md-outline,#C9CED6);background:transparent;color:" + main + ";border-radius:20px;min-height:40px;padding:6px 16px;font-weight:600;font-size:14px}" +
      "#fhempyEnergy .em-b.p{background:" + main + ";border-color:" + main + ";color:var(--md-on-primary,#fff)}#fhempyEnergy .em-b.t{border-color:transparent;padding:6px 8px}#fhempyEnergy .em-b.d{color:var(--md-error,#ba1a1a)}#fhempyEnergy .em-b:hover{filter:brightness(.96)}" +
      "#fhempyEnergy .em-ib{width:40px;height:40px;border:0;border-radius:20px;background:transparent;color:" + muted + ";font-size:18px;line-height:1;padding:0}#fhempyEnergy .em-ib:hover{background:" + soft + "}" +
      "#fhempyEnergy :focus-visible{outline:2px solid " + main + ";outline-offset:2px}" +
      ".em-seg{display:inline-flex;background:" + soft + ";border-radius:20px;padding:3px}#fhempyEnergy .em-seg button{border:0;background:transparent;border-radius:17px;min-height:34px;padding:0 14px;color:" + muted + ";font-weight:600;font-size:14px}#fhempyEnergy .em-seg button.on{background:" + card + ";color:" + text + ";box-shadow:0 1px 2px rgb(0 0 0 / .2)}" +
      ".em-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px}.em-tile{background:" + soft + ";border-radius:12px;padding:10px 12px;min-width:0}.em-tile small{display:block;color:" + muted + ";font-size:13px}.em-tile b{font-size:18px;font-weight:600;white-space:nowrap}" +
      ".em-dev{display:grid;grid-template-columns:auto 1fr auto;gap:2px 12px;align-items:center;padding:12px 0;border-top:1px solid " + line + "}.em-dev:first-of-type{border-top:0}.em-ic{width:42px;height:42px;border-radius:21px;background:" + soft + ";display:grid;place-items:center;font-size:20px;grid-row:span 2}.em-dev.running .em-ic{background:var(--ok-soft,#d5f2de)}" +
      ".em-name{font-weight:600;display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-width:0;overflow-wrap:anywhere}.em-why{color:" + muted + ";font-size:14px;grid-column:2/4}.em-acts{grid-column:2/4;display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px}.em-acts .em-b{min-height:36px}" +
      ".em-pill{font-size:12px;font-weight:600;border-radius:10px;padding:2px 9px;background:" + soft + ";color:" + muted + ";white-space:nowrap}.em-pill.running{background:var(--ok-soft,#d5f2de);color:var(--ok-text,#15713d)}.em-pill.problem{background:var(--md-error-container,#ffdad6);color:var(--md-on-error-container,#93000a)}.em-pill.hint,.em-pill.advice{background:var(--on-soft,#ffddb8);color:var(--on-text,#6b3d00)}" +
      ".em-bar{flex:1;min-width:80px;max-width:220px;height:6px;border-radius:3px;background:" + soft + ";overflow:hidden}.em-bar i{display:block;height:100%;background:var(--em-plan);border-radius:3px}" +
      ".em-list{display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}#fhempyEnergy .em-pick{display:flex;align-items:center;gap:12px;text-align:left;border:1px solid " + line + ";background:" + card + ";color:inherit;border-radius:14px;padding:10px 12px;min-height:60px;width:100%}#fhempyEnergy .em-pick:hover{border-color:" + main + "}.em-pick b{display:block;overflow-wrap:anywhere}.em-pick small{color:" + muted + "}.em-pick .em-ic{width:36px;height:36px;font-size:18px;flex:none}" +
      ".em-modes{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));margin:0 0 16px}#fhempyEnergy .em-mode{text-align:left;border:2px solid " + line + ";background:transparent;color:inherit;border-radius:14px;padding:12px}#fhempyEnergy .em-mode.on{border-color:" + main + ";background:color-mix(in srgb," + main + " 8%,transparent)}.em-mode b{display:block}.em-mode small{color:" + muted + ";font-weight:400}" +
      ".em-grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));align-items:start;margin:0 0 14px}.em-f label{display:block;font-weight:600;margin:0 0 4px}.em-f small{display:block;color:" + muted + ";margin:4px 0 0}.em-in{display:flex;align-items:center;gap:8px}.em-in span{color:" + muted + ";white-space:nowrap}" +
      "#fhempyEnergy input:not([type=checkbox]),#fhempyEnergy select{width:100%;max-width:none;min-width:0;height:44px;margin:0;border-radius:10px;border:1px solid var(--md-outline,#C9CED6);background:" + card + ";color:" + text + ";padding:0 12px;font:inherit}" +
      ".em-check{display:flex;gap:10px;align-items:center;min-height:40px}#fhempyEnergy .em-check input{width:20px;height:20px;margin:0;flex:none}" +
      "#fhempyEnergy details{margin:0 0 12px}#fhempyEnergy .em-card>details:last-child{margin:0}#fhempyEnergy summary{cursor:pointer;font-weight:600;padding:8px 0;color:" + main + "}.em-foot{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:6px}.em-foot .sp{flex:1}" +
      ".em-src{display:grid;grid-template-columns:minmax(150px,1fr) 2fr;gap:6px 14px;padding:12px 0;border-top:1px solid " + line + ";align-items:center}.em-src:first-child{border-top:0;padding-top:0}.em-src>div:first-child b{display:block}.em-src small{color:" + muted + "}.em-found{display:flex;gap:10px;padding:8px 0;border-top:1px solid " + line + "}.em-found span{flex:1;min-width:0;overflow-wrap:anywhere}.em-found small{color:" + muted + ";display:block}.em-found b{white-space:nowrap}" +
      ".em-err{background:var(--md-error-container,#ffdad6);color:var(--md-on-error-container,#93000a);border-radius:12px;padding:10px 14px;margin:0 0 12px;overflow-wrap:anywhere}" +
      ".em-chart{position:relative;touch-action:pan-y}#fhempyEnergy .em-chart svg{display:block;width:100%;max-width:none;height:var(--em-h);margin:0;overflow:visible}.em-chart text{fill:" + muted + ";font-size:12px;font-family:inherit}.em-chart text.n{fill:" + text + ";font-weight:600}.em-tip{position:absolute;top:0;pointer-events:none;background:var(--md-on-surface,#1C2128);color:var(--md-surface,#fff);border-radius:8px;padding:6px 10px;font-size:13px;white-space:nowrap;z-index:2;display:none}" +
      "#fhempyEnergy table{border-collapse:collapse;width:100%;font-size:14px}#fhempyEnergy td,#fhempyEnergy th{text-align:left;padding:5px 8px 5px 0;border:0;border-bottom:1px solid " + line + ";background:none;color:inherit}" +
      ".em-day{display:flex;gap:10px;padding:7px 0;border-top:1px solid " + line + ";font-size:14px}.em-day time{color:" + muted + ";white-space:nowrap}" +
      ".em-cols{display:flex;align-items:flex-end;gap:2px;height:56px;margin:14px 0 0}.em-cols i{flex:1;max-width:24px;background:var(--em-plan);border-radius:4px 4px 0 0;min-height:1px}" +
      "html.fhth #fhempyEnergy{background:none;padding:0;margin:0;max-width:none}" +
      "@media (max-width:600px){#fhempyEnergy{padding:12px;border-radius:0}.em-card{padding:14px}.em-src{grid-template-columns:1fr}.em-seg{width:100%;order:3}#fhempyEnergy .em-seg button{flex:1;padding:0 6px}.em-tiles{grid-template-columns:1fr 1fr}.em-list{grid-template-columns:1fr}}" +
      "</style>");
  }

  // --- main page ---
  function tile(label, value) { return '<div class="em-tile"><small>' + esc(label) + "</small><b>" + esc(value) + "</b></div>"; }
  function segments(name, value, options) {
    return '<div class="em-seg" role="group">' + options.map(function (o) { return '<button type="button" data-em="' + name + '" data-id="' + o[0] + '" aria-pressed="' + (o[0] === value) + '" class="' + (o[0] === value ? "on" : "") + '">' + esc(o[1]) + "</button>"; }).join("") + "</div>";
  }
  function nowCard() {
    var v = S.values, tiles = "";
    if (v.solar !== null) tiles += tile(t("solar"), watt(v.solar));
    if (v.load !== null) tiles += tile(t("load"), watt(v.load));
    if (v.grid !== null) tiles += tile(t(v.grid < 0 ? "sell" : "buy"), watt(Math.abs(v.grid)));
    if (v.soc !== null) tiles += tile(t("battery") + (v.battery && Math.abs(v.battery) >= 50 ? " " + t(v.battery > 0 ? "charging" : "discharging") : ""), num(v.soc) + " %");
    if (v.price !== null && S.price.varies) tiles += tile(t("price"), num(v.price * 100, 1) + " ct");
    return '<div class="em-card"><div class="em-big">' + esc(S.state) + "</div>" + (tiles ? '<div class="em-tiles">' + tiles + "</div>" : "") + "</div>";
  }
  function deviceRow(d, index) {
    var held = d.hold || (d.state === "problem"), acts = "";
    if (d.mode !== "hint" && S.mode !== "off") {
      if (held) acts += button("resume", d.id, t("resume")) + (d.on ? button("pause", d.id, t("pause")) : "");
      else acts += (d.on ? "" : button("run", d.id, t("runNow"))) + button("pause", d.id, t("pause"));
    }
    var progress = "";
    if (d.mode === "daily") {
      var byEnergy = d.kwh > 0, share = byEnergy ? d.energy / d.kwh : d.goal ? d.ran / d.goal : 0;
      progress = '<span class="em-bar"><i style="width:' + Math.min(100, Math.round(share * 100)) + '%"></i></span><small class="em-why">' +
        esc(byEnergy ? num(d.energy, 1) + " " + t("of") + " " + num(d.kwh, 1) + " kWh" : duration(Math.min(d.ran, d.goal)) + " " + t("of") + " " + duration(d.goal)) + "</small>";
    }
    return '<div class="em-dev ' + d.state + '"><div class="em-ic" aria-hidden="true">' + ICONS[d.kind || ""] + '</div><div class="em-name">' + esc(d.name) +
      ' <span class="em-pill ' + d.state + '">' + esc(t("st", d.state)) + "</span>" + (d.on && d.watt ? "<span>" + esc(watt(d.watt)) + "</span>" : "") + "</div><div>" +
      (index ? iconButton("up", d.id, "↑", t("up")) : "") + iconButton("edit", d.id, "⚙", t("edit")) + '</div><div class="em-why">' + esc(d.text) + (d.state === "hint" && d.sun ? " · " + esc(fill(t("sunShare"), d.sun)) : "") +
      "</div>" + (acts || progress ? '<div class="em-acts">' + acts + progress + "</div>" : "") + "</div>";
  }
  function button(act, id, label, cls) { return '<button type="button" class="em-b ' + (cls || "") + '" data-em="' + act + '" data-id="' + esc(id) + '">' + esc(label) + "</button>"; }
  function iconButton(act, id, sign, label) { return '<button type="button" class="em-ib" data-em="' + act + '" data-id="' + esc(id) + '" title="' + esc(label) + '" aria-label="' + esc(label) + '">' + sign + "</button>"; }
  function devicesCard() {
    var many = S.devices.length > 1, h = '<div class="em-card"><div class="em-cardh"><h3>' + esc(t("devices")) + "</h3>" + (S.devices.length ? button("add", "", "+ " + t("add")) : "") + "</div>";
    if (!S.devices.length) {
      h += '<p class="em-m">' + esc(t("noDevices")) + "</p>" + (choices ? suggestions(choices.devices.filter(function (d) { return d.score > 0; }).slice(0, 5)) : '<p class="em-m">' + esc(t("loading")) + "</p>");
      return h + '<div class="em-foot">' + button("add", "", t("others")) + "</div></div>";
    }
    return h + (many ? '<p class="em-m">' + esc(t("orderHelp")) + "</p>" : "") + S.devices.map(deviceRow).join("") + "</div>";
  }
  function pickButton(d) {
    var where = [d.room, d.device !== d.name ? d.device : ""].filter(Boolean).join(" · ");
    return '<button type="button" class="em-pick" data-em="pick" data-id="' + esc(d.device) + '"><span class="em-ic" aria-hidden="true">' + ICONS[d.kind || ""] + "</span><span><b>" + esc(d.name) + "</b><small>" + esc(where) + "</small></span></button>";
  }
  function noSwitchButton() {
    return '<button type="button" class="em-pick" data-em="pickhint"><span class="em-ic" aria-hidden="true">🧺</span><span><b>' + esc(t("noSwitch")) + "</b><small>" + esc(t("noSwitchHelp")) + "</small></span></button>";
  }
  function suggestions(list) { return '<div class="em-list">' + list.map(pickButton).join("") + noSwitchButton() + "</div>"; }
  function foundCard() {
    var rows = ROLES.filter(function (r) { return S.sources[r]; }).map(function (r) {
      var s = S.sources[r];
      return '<div class="em-found"><span>' + esc(t("src", r)) + "<small>" + esc(s.alias + " · " + s.reading) + "</small></span><b>" + esc(sourceValue(r, s)) + "</b></div>";
    }).join(""), values = rows;
    if (!S.sources.price) rows += '<div class="em-found"><span>' + esc(t("src", "price")) + "<small>" + esc(S.price.kind === "fixed" ? t(S.price.price ? "tariffNow" : "assumed") : t("market")) + "</small></span><b>" + esc(num((S.values.price || 0) * 100, 1) + " " + t("ct")) + "</b></div>";
    return '<div class="em-card"><h3>' + esc(t("found")) + '</h3><p class="em-m">' + esc(t(values ? "foundHelp" : "foundNone")) + "</p>" + rows +
      '<div class="em-foot" style="margin-top:12px">' + (values ? button("confirm", "", t("fits"), "p") : "") + button("house", "", t("change"), values ? "" : "p") + "</div></div>";
  }
  function sourceValue(role, s) {
    if (s.raw === null || s.raw === undefined) return t("gone");
    if (role === "soc") return num(s.value) + " %";
    if (role === "price") return s.raw;
    if (s.value === null) return s.raw + " (" + t("unitWait") + ")";
    if (role === "grid") return watt(Math.abs(s.value)) + " " + t(s.value < 0 ? "flowSell" : "flowBuy");
    if (role === "battery" && s.value) return watt(Math.abs(s.value)) + " " + t(s.value > 0 ? "charging" : "discharging");
    return watt(s.value);
  }
  function savingsCard() {
    var s = S.savings, max = Math.max.apply(null, s.days.map(function (d) { return d.saved; }));
    if (!s.total.kwh) return "";
    function one(label, e) { return '<div class="em-tile"><small>' + esc(label) + "</small><b>" + esc(euro(e.saved)) + "</b><small>" + esc(num(e.kwh, 1) + " kWh, " + fill(t("sunShare"), e.kwh ? Math.round(e.sun / e.kwh * 100) : 0)) + "</small></div>"; }
    return '<div class="em-card"><h3>' + esc(t("saved")) + '</h3><p class="em-m">' + esc(t("savedHelp")) + '</p><div class="em-tiles">' + one(t("today"), s.today) + one(t("days30"), s.month) + one(t("total"), s.total) + "</div>" +
      (s.days.filter(function (d) { return d.saved > 0; }).length > 1 ? '<div class="em-cols" role="img" aria-label="' + esc(t("saved") + ", " + t("days30")) + '">' + s.days.map(function (d) {
        return '<i title="' + esc(new Date(d.day + "T12:00").toLocaleDateString(api.lang === "DE" ? "de-DE" : "en-GB") + ": " + euro(d.saved)) + '" style="height:' + Math.max(0, d.saved / max * 100) + '%"></i>';
      }).join("") + "</div>" : "") + "</div>";
  }
  function details(key, title, body) { return "<details data-part=\"" + key + '"' + (openParts[key] ? " open" : "") + "><summary>" + esc(title) + "</summary>" + body + "</details>"; }
  function diaryCard() {
    var now = new Date(S.time * 1000).toDateString();
    var rows = S.diary.map(function (d) {
      var day = new Date(d.t * 1000);
      return '<div class="em-day"><time>' + (day.toDateString() === now ? "" : day.toLocaleDateString(api.lang === "DE" ? "de-DE" : "en-GB", { day: "numeric", month: "numeric" }) + " ") + clock(d.t) + "</time><span><b>" + esc(d.name + " " + t(d.on ? "on" : "off")) + "</b> · " + esc(d.text) + "</span></div>";
    }).join("");
    return '<div class="em-card">' + details("diary", t("diary"), rows || '<p class="em-m">' + esc(t("diaryNone")) + "</p>") + "</div>";
  }

  // --- the next 24 hours ---
  function chartCard() {
    var c = S.chart, planned = S.devices.filter(function (d) { return d.plan.length; }), f = S.forecast, lines = [];
    if (!c.solar && !S.price.varies && !planned.length) return S.sources.solar && !S.place ? '<div class="em-card"><p class="em-m">' + esc(t("fcPlace")) + "</p>" + button("house", "", t("change")) + "</div>" : "";
    if (f.today !== null) lines.push(fill(t("fcToday"), num(f.today, 1)));
    if (f.tomorrow !== null) lines.push(fill(t("fcTomorrow"), num(f.tomorrow, 1)));
    var note = lines.join(", ");
    if (S.sources.solar && !S.place) note = t("fcPlace");
    else if (S.sources.solar && f.days < 5) note += (note ? ". " : "") + t("fcLearn");
    return '<div class="em-card"><h3>' + esc(t("next")) + '</h3><p class="em-m">' + esc(note) + '</p><div class="em-chart"></div>' + details("table", t("table"), table(planned)) + "</div>";
  }
  function runs(d, ts) { return d.plan.some(function (p) { return p[0] <= ts && ts < p[1]; }); }
  function table(planned) {
    var c = S.chart, rows = "";
    for (var i = 0; i < 96; i += 4) {
      var ts = c.start + i * 900;
      rows += "<tr><td>" + clock(ts) + "</td>" + (c.solar ? "<td>" + esc(num(c.solar[i] / 1000, 1)) + "</td>" : "") + (S.price.varies ? "<td>" + esc(num(c.price[i], 1)) + (i < c.known ? "" : " (" + esc(t("unknown")) + ")") + "</td>" : "") +
        "<td>" + esc(planned.filter(function (d) { return runs(d, ts); }).map(function (d) { return d.name; }).join(", ")) + "</td></tr>";
    }
    return "<table><tr><th>" + esc(t("time")) + "</th>" + (c.solar ? "<th>" + esc(t("chSolar")) + "</th>" : "") + (S.price.varies ? "<th>" + esc(t("chPrice")) + "</th>" : "") + "<th>" + esc(t("chPlan")) + "</th></tr>" + rows + "</table>";
  }
  function niceMax(v) { var steps = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 40, 50, 60, 80, 100, 150, 200]; return steps.filter(function (s) { return s >= v; })[0] || Math.ceil(v); }
  function drawChart() {
    var box = root.find(".em-chart");
    if (!box.length) return;
    var c = S.chart, W = Math.max(260, box.width()), L = 26, R = 4, w = W - L - R, y = 0, h = "", planned = S.devices.filter(function (d) { return d.plan.length; });
    function x(ts) { return L + Math.min(1, Math.max(0, (ts - c.start) / 86400)) * w; }
    function line(yy) { return '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + yy + '" y2="' + yy + '" stroke="var(--md-outline-variant,#E1E5EA)"/>'; }
    function label(text) { y += 14; h += '<text x="0" y="' + y + '">' + esc(text) + "</text>"; y += 8; }
    function scale(top, height, max) { h += line(top) + line(top + height) + '<text x="' + (L - 6) + '" y="' + (top + 10) + '" text-anchor="end">' + num(max) + '</text><text x="' + (L - 6) + '" y="' + (top + height) + '" text-anchor="end">0</text>'; }
    if (c.solar) {
      label(t("chSolar"));
      var H = 90, max = niceMax(Math.max(0.5, Math.max.apply(null, c.solar) / 1000)), base = y + H;
      scale(y, H, max);
      var pts = c.solar.map(function (v, i) { return x(c.start + i * 900 + 450).toFixed(1) + "," + (base - Math.min(1, v / 1000 / max) * H).toFixed(1); });
      h += '<polygon points="' + x(c.start + 450) + "," + base + " " + pts.join(" ") + " " + x(c.start + 95.5 * 900) + "," + base + '" fill="var(--em-sun)" opacity=".14"/><polyline points="' + pts.join(" ") + '" fill="none" stroke="var(--em-sun)" stroke-width="2" stroke-linejoin="round"/>';
      y += H + 10;
    }
    if (S.price.varies) {
      label(t("chPrice"));
      var PH = 64, pmax = niceMax(Math.max(1, Math.max.apply(null, c.price))), pbase = y + PH;
      scale(y, PH, pmax);
      for (var i = 0; i < 96; i += 4) {
        var from = x(c.start + i * 900), part = c.price.slice(i, i + 4), mean = part.reduce(function (a, b) { return a + b; }, 0) / part.length, ph = Math.max(1, Math.max(0, mean) / pmax * PH);
        h += '<rect x="' + (from + 1).toFixed(1) + '" y="' + (pbase - ph).toFixed(1) + '" width="' + Math.min(24, w / 24 - 2).toFixed(1) + '" height="' + ph.toFixed(1) + '" rx="2" fill="var(--em-price)" opacity="' + (i < c.known ? 1 : 0.35) + '"/>';
      }
      y += PH + 10;
    }
    if (planned.length) {
      label(t("chPlan"));
      planned.forEach(function (d) {
        h += '<text class="n" x="' + L + '" y="' + (y + 10) + '">' + esc(d.name) + "</text>" + line(y + 22);
        d.plan.forEach(function (p) {
          if (p[0] >= c.start + 86400) return;
          h += '<rect x="' + x(p[0]).toFixed(1) + '" y="' + (y + 16) + '" width="' + Math.max(3, x(p[1]) - x(p[0]) - 2).toFixed(1) + '" height="12" rx="4" fill="var(--em-plan)"/>';
        });
        y += 36;
      });
    }
    var step = W < 520 ? 6 : 3, first = new Date(c.start * 1000);
    first.setMinutes(0, 0, 0);
    for (var k = 1; k <= 24; k++) {
      var ts = first.getTime() / 1000 + k * 3600, hour = new Date(ts * 1000).getHours();
      if (hour % step === 0 && ts < c.start + 86400) h += '<text x="' + x(ts).toFixed(1) + '" y="' + (y + 14) + '" text-anchor="middle">' + hour + "</text>";
    }
    y += 18;
    box.html('<svg viewBox="0 0 ' + W + " " + y + '" style="--em-h:' + y + 'px" role="img" aria-label="' + esc(t("next")) + '">' + h + '<line class="em-x" y1="0" y2="' + (y - 16) + '" stroke="var(--md-on-surface-variant,#5B6470)" visibility="hidden"/></svg><div class="em-tip"></div>');
    box.off(".em").on("pointermove.em pointerdown.em", function (e) {
      var px = (e.originalEvent.clientX - box[0].getBoundingClientRect().left) * W / box.width(), i = Math.floor((px - L) / w * 96);
      if (i < 0 || i > 95) { hide(); return; }
      var at = c.start + i * 900, rows = ["<b>" + clock(at) + "</b>"];
      if (c.solar) rows.push(esc(t("solar") + ": " + watt(c.solar[i])));
      if (S.price.varies) rows.push(esc(t("price") + ": " + num(c.price[i], 1) + " ct" + (i < c.known ? "" : " (" + t("unknown") + ")")));
      planned.forEach(function (d) { if (runs(d, at)) rows.push(esc(d.name)); });
      var tip = box.find(".em-tip").html(rows.join("<br>")).css({ display: "block" });
      tip.css("left", Math.max(0, Math.min(box.width() - tip.outerWidth(), px > W / 2 ? px - tip.outerWidth() - 12 : px + 12)) + "px");
      box.find(".em-x").attr({ x1: x(at + 450), x2: x(at + 450), visibility: "visible" });
    }).on("pointerleave.em", hide);
    function hide() { box.find(".em-tip").hide(); box.find(".em-x").attr("visibility", "hidden"); }
  }

  // --- choose a device ---
  function chooseView() {
    var list = choices ? choices.devices : [], top = list.filter(function (d) { return d.score > 0; }).slice(0, 8), rest = list.filter(function (d) { return top.indexOf(d) < 0; });
    return head(t("choose"), t("chooseHelp")) + '<div class="em-card"><input type="search" id="emSearch" aria-label="' + esc(t("search")) + '" placeholder="' + esc(t("search")) + '"></div>' +
      '<div class="em-card"><h3>' + esc(t("suggested")) + '</h3><p class="em-m"></p>' + (choices ? suggestions(top) : esc(t("loading"))) + "</div>" +
      (rest.length ? '<div class="em-card"><h3>' + esc(t("others")) + '</h3><p class="em-m"></p><div class="em-list">' + rest.map(pickButton).join("") + "</div></div>" : "");
  }
  function head(title, help) {
    return '<div class="em-head">' + iconButton("main", "", "←", t("back")) + "<h2>" + esc(title) + "</h2></div>" + (help ? '<p class="em-m">' + esc(help) + "</p>" : "");
  }

  // --- settings of a device ---
  function field(key, label, help, inner) { return '<div class="em-f"><label for="em_' + key + '">' + esc(label) + "</label>" + inner + (help ? "<small>" + esc(help) + "</small>" : "") + "</div>"; }
  function input(key, value, unit, more) { return '<div class="em-in"><input id="em_' + key + '" data-key="' + key + '" value="' + esc(value) + '" ' + (more || "") + ">" + (unit ? "<span>" + esc(unit) + "</span>" : "") + "</div>"; }
  function numeric(key, label, help, unit) { return field(key, label, help, input(key, plain(form[key]), unit, 'inputmode="decimal"')); }
  function check(key, label) { return '<label class="em-check"><input type="checkbox" data-key="' + key + '"' + (form[key] ? " checked" : "") + "> " + esc(label) + "</label>"; }
  function select(key, value, options) { return '<select id="em_' + key + '" data-key="' + key + '">' + options.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(value) ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select>"; }
  function formView() {
    var hint = form.mode === "hint", daily = form.mode === "daily", h = head(form.name || t("noSwitch"));
    h += '<div class="em-card">' + (form.device ? '<h3>' + esc(t("when")) + '</h3><p class="em-m"></p><div class="em-modes">' + ["sun", "daily", "hint"].map(function (m) {
      return '<button type="button" class="em-mode' + (form.mode === m ? " on" : "") + '" aria-pressed="' + (form.mode === m) + '" data-em="usage" data-id="' + m + '"><b>' + esc(t(m)) + "</b><small>" + esc(t(m + "Help")) + "</small></button>";
    }).join("") + "</div>" : "");
    h += '<div class="em-grid">';
    if (!form.device) h += field("name", t("name"), "", input("name", form.name, "", 'placeholder="' + esc(t("namePh")) + '"'));
    if (daily || hint) {
      h += numeric("hours", t(hint ? "hoursHint" : "hours"), "", t("hoursU"));
      if (daily && form.kind === "car") h += numeric("kwh", t("kwh"), t("kwhHelp"), "kWh");
      h += field("until", t("until"), t("untilHelp"), input("until", form.until, "", 'type="time"'));
    }
    if (!form.level_cmd) h += numeric("power", t("power"), t(form.measured ? "powerAuto" : "powerHelp"), "W");
    h += "</div>" + (hint ? check("notify", t("notify")) : "") + (daily ? check("extra", t("extra")) + check("block", t("block")) : "");
    var more = "";
    if (!hint) {
      more = group("gRules", numeric("sun_share", t("sunSharePct"), t("sunShareHelp"), "%") + numeric("price_max", t("priceMax"), t("priceMaxHelp"), t("ct")) +
          field("only_if", t("onlyIf"), t("onlyIfHelp"), input("only_if", form.only_if)) + field("done_if", t("doneIf"), t("doneIfHelp"), input("done_if", form.done_if)) +
          (daily && form.kind !== "car" ? numeric("kwh", t("kwh"), t("kwhHelp"), "kWh") : "")) +
        group("gProtect", numeric("min_on", t("minOn"), "", t("minutes")) + numeric("min_off", t("minOff"), "", t("minutes"))) +
        group("gLevel", field("level_cmd", t("levelCmd"), t("levelHelp"), input("level_cmd", form.level_cmd)) + field("level_unit", t("levelUnit"), "", select("level_unit", form.level_unit, Object.keys(TEXTS.units).map(function (u) { return [u, t("units", u)]; }))) +
          numeric("level_min", t("levelMin")) + numeric("level_max", t("levelMax"))) +
        group("gNames", field("name", t("name"), "", input("name", form.name)) + field("on_cmd", t("onCmd"), "", input("on_cmd", form.on_cmd)) + field("off_cmd", t("offCmd"), "", input("off_cmd", form.off_cmd)));
    } else if (form.device) more = group("", field("name", t("name"), "", input("name", form.name)));
    if (more) h += details("more", t("more"), more);
    return h + '<div class="em-foot">' + button("save", "", t("save"), "p") + button("main", "", t("cancel")) + '<span class="sp"></span>' + (form.id ? button("remove", form.id, t(confirmRemove ? "removeSure" : "remove"), "t d") : "") + "</div></div>";
  }
  function group(title, inner) { return (title ? '<h4 class="em-h4">' + esc(t(title)) + "</h4>" : "") + '<div class="em-grid" style="margin-top:8px">' + inner + "</div>"; }
  function readForm() {
    root.find("[data-key]").each(function () { form[$(this).data("key")] = this.type === "checkbox" ? this.checked : $(this).val(); });
  }
  function startForm(data) {
    form = $.extend({ mode: "sun", name: "", device: "", hours: 0, kwh: 0, until: "", power: 0, extra: true, block: false, notify: true, sun_share: 100, price_max: 0, min_on: 10, min_off: 5, only_if: "", done_if: "", on_cmd: "on", off_cmd: "off", level_cmd: "", level_unit: "A3", level_min: 6, level_max: 16 }, data);
    if (!form.hours) form.hours = form.mode === "hint" ? 2 : 4;
    confirmRemove = false; openParts.more = false;
    show("form");
  }

  // --- house and price ---
  function houseView() {
    var p = form, h = head(t("house"), t("houseHelp")) + '<div class="em-card">';
    ROLES.forEach(function (role) {
      var s = p.sources[role], now = S.sources[role], saved = now && s && now.device === s.device && now.reading === s.reading, value = s === undefined ? "auto" : s === null || !s.device ? "none" : s.device + ":" + s.reading;
      var list = (choices ? choices.sources[role] : []).map(function (c) { return [c.device + ":" + c.reading, c.alias + " · " + c.reading + " (" + c.value + ")"]; });
      if (s && s.device && !list.some(function (o) { return o[0] === value; })) list.unshift([value, s.device + " · " + s.reading]);
      var info = value === "auto" ? now && now.automatic ? now.alias + " · " + now.reading + ": " + sourceValue(role, now) : t("nothing") : saved ? t("now") + " " + sourceValue(role, now) : "";
      h += '<div class="em-src"><div><b>' + esc(t("src", role)) + "</b><small>" + esc(info) + "</small></div><div>" +
        '<select data-source="' + role + '" aria-label="' + esc(t("src", role)) + '"><option value="auto"' + (value === "auto" ? " selected" : "") + ">" + esc(t("auto")) + '</option><option value="none"' + (value === "none" ? " selected" : "") + ">" + esc(t("none")) + "</option>" +
        list.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (o[0] === value ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select>";
      var cur = s && s.device ? s : now;
      if (role !== "soc" && role !== "price" && cur && value !== "none") {
        // the direction matters for the grid and the battery, the unit only
        // where it isn't clear
        var turn = role === "grid" || role === "battery" || cur.invert || (now && now.value < 0), unit = value !== "auto" || cur.unit || (now && now.value === null);
        if (turn || unit) {
          h += '<div class="em-in" style="margin-top:6px">' + (turn ? button("flip", role, "⇄ " + t("flip") + (cur.invert ? " ✓" : ""), "t") : "") +
            (unit ? '<select data-unit="' + role + '" aria-label="' + esc(t("unitAsk")) + '" style="width:auto">' + [["", t("unitAuto")], ["W", "W"], ["kW", "kW"]].map(function (o) { return '<option value="' + o[0] + '"' + (o[0] === (cur.unit || "") ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select>" : "") + "</div>";
        }
      }
      h += "</div></div>";
    });
    h += '</div><div class="em-card"><h3>' + esc(t("tariff")) + '</h3><p class="em-m"></p>' + segments("tariff", p.kind, [["fixed", t("fixed")], ["market", t("market")], ["device", t("dev")]]) + '<div class="em-grid" style="margin-top:14px">';
    if (p.kind === "fixed") h += numeric("price", t("price"), "", t("ct"));
    if (p.kind === "market") h += field("zone", t("zone"), "", select("zone", p.zone, S.zones.map(function (z) { return [z, z]; }))) + numeric("surcharge", t("surcharge"), t("surchargeHelp"), t("ct")) + numeric("vat", t("vat"), "", "%");
    if (p.kind === "device") h += '<p class="em-m">' + esc(t("devHelp")) + "</p>";
    h += numeric("feed_in", t("feedIn"), "", t("ct"));
    if (p.kind === "fixed") h += numeric("night_price", t("night"), t("nightHelp"), t("ct")) + field("night_from", t("nightFrom"), "", input("night_from", p.night_from, "", 'type="time"')) + field("night_to", t("nightTo"), "", input("night_to", p.night_to, "", 'type="time"'));
    h += '</div></div><div class="em-card"><h3>' + esc(t("placeH")) + '</h3><p class="em-m">' + (S.place ? esc(fill(t("placeNow"), S.place)) : "") + '</p><div class="em-grid">' + field("place", t("place"), t("placeHelp"), input("place", p.place)) + numeric("kwp", t("kwp"), t("kwpHelp"), "kWp") + "</div></div>";
    if (S.sources.soc || S.sources.battery) h += '<div class="em-card"><h3>' + esc(t("batteryH")) + '</h3><p class="em-m"></p><div class="em-grid">' + numericZero("battery_first", t("batFirst"), t("batFirstHelp"), "%") + numeric("battery_kwh", t("batKwh"), "", "kWh") + "</div></div>";
    h += '<div class="em-card">' + details("limits", t("limits"), '<div class="em-grid" style="margin-top:8px">' + numeric("max_grid", t("maxGrid"), t("maxGridHelp"), "W") + numeric("reserve", t("reserve"), t("reserveHelp"), "W") + "</div>") + "</div>";
    return h + '<div class="em-foot">' + button("savehouse", "", t("save"), "p") + button("main", "", t("cancel")) + "</div>";
  }
  function numericZero(key, label, help, unit) { return field(key, label, help, input(key, String(form[key]).replace(".", api.lang === "DE" ? "," : "."), unit, 'inputmode="decimal"')); }
  function cents(v) { return v ? Math.round(v * 10000) / 100 : ""; }
  function startHouse() {
    var p = S.price, sources = {};
    ROLES.forEach(function (r) {
      var s = S.sources[r];
      if (s && !s.automatic) sources[r] = { device: s.device, reading: s.reading, invert: s.invert, unit: s.unit };
      else if (!s && S.off && S.off.indexOf(r) >= 0) sources[r] = null;
    });
    form = $.extend({ sources: sources, touched: {}, kind: p.kind, price: cents(p.price), feed_in: cents(p.feed_in), night_price: cents(p.night_price), night_from: p.night_from || "", night_to: p.night_to || "", zone: p.zone || S.zones[0], vat: p.vat === undefined ? 20 : p.vat, surcharge: p.surcharge || "", place: null }, S.options);
    form.placeOld = S.place && S.place !== "FHEM" ? S.place : ""; form.place = form.placeOld;
    show("house");
    loadChoices();
  }
  function saveHouse() {
    readForm();
    // prices are entered in ct
    var price = { kind: form.kind, zone: form.zone, vat: form.vat, surcharge: form.surcharge, night_from: form.night_from, night_to: form.night_to };
    ["price", "feed_in", "night_price"].forEach(function (k) { var v = parseFloat(String(form[k]).replace(",", ".")); price[k] = isNaN(v) ? "" : v / 100; });
    var data = { action: "house", sources: {}, price: price, options: { battery_first: form.battery_first, battery_kwh: form.battery_kwh || 0, max_grid: form.max_grid || 0, reserve: form.reserve || 0, kwp: form.kwp || 0 } };
    Object.keys(form.touched).forEach(function (r) { var s = form.sources[r]; data.sources[r] = s === undefined ? null : s === null ? {} : s; });
    if (form.place !== form.placeOld) data.place = form.place;
    send(data);
  }

  // --- drawing and talking ---
  function draw() {
    css();
    var h = message ? '<div class="em-err" role="alert">' + esc(message) + "</div>" : "";
    if (view === "choose") h += chooseView();
    else if (view === "form") h += formView();
    else if (view === "house") h += houseView();
    else {
      var fresh = !S.confirmed && !S.devices.length;
      h = '<div class="em-head"><h2>' + esc(t("title")) + "</h2>" + (fresh ? "" : segments("mode", S.mode, [["auto", t("modeAuto")], ["advice", t("modeAdvice")], ["off", t("modeOff")]]) + iconButton("house", "", "⚙", t("house"))) + "</div>" + h;
      h += fresh ? foundCard() + devicesCard() : nowCard() + devicesCard() + chartCard() + savingsCard() + diaryCard();
    }
    // the page is drawn again every few seconds, the keyboard stays where it was
    var old = $(document.activeElement), kept = root.has(old[0]).length && old.attr("data-em") ? [old.attr("data-em"), old.attr("data-id")] : null;
    root.html(h);
    if (kept) root.find("[data-em]").filter(function () { return $(this).attr("data-em") === kept[0] && $(this).attr("data-id") === kept[1]; }).first().trigger("focus");
    root.find("details").on("toggle", function () { openParts[$(this).data("part")] = this.open; });
    if (view === "main") drawChart();
  }
  function show(name) { view = name; message = ""; draw(); if (root[0].getBoundingClientRect().top < 0) root[0].scrollIntoView(); }
  function use(status) { S = status; api.lang = S.lang; }
  function loadChoices() {
    api.call("get " + device + " choices", function (res) {
      if (res.error) { message = res.error; } else { choices = res; }
      if (view === "form") return;
      if (view === "house") readForm();
      draw();
    });
  }
  function refresh() {
    clearTimeout(timer);
    // the page was left
    if (!document.body.contains(root[0])) return;
    timer = setTimeout(refresh, 15000);
    // not under the finger or the mouse on the chart
    if (document.hidden || (S && view !== "main") || root.find(".em-tip").is(":visible")) return;
    api.call("get " + device + " status", function (res) {
      if (res.error) { if (!S) root.text(res.error); return; }
      if (!res.ready) { root.text(t("loading")); clearTimeout(timer); timer = setTimeout(refresh, 1500); return; }
      var first = !S;
      use(res);
      if (view === "main") draw();
      if (first && !S.devices.length) loadChoices();
    });
  }
  function send(data, stay) {
    root.addClass("busy");
    api.apply(data, function (res) {
      root.removeClass("busy");
      if (res.error) { message = res.error; draw(); return; }
      if (res.status) use(res.status);
      choices = null;
      if (!stay) view = "main";
      message = ""; draw();
      if (!S.devices.length) loadChoices();
    });
  }
  var ACTS = {
    main: function () { show("main"); }, house: startHouse,
    mode: function (id) { send({ action: "mode", mode: id }); },
    run: function (id) { send({ action: "run", id: id }); }, pause: function (id) { send({ action: "pause", id: id }); }, resume: function (id) { send({ action: "resume", id: id }); },
    confirm: function () { send({ action: "confirm" }); },
    add: function () { show("choose"); if (!choices) loadChoices(); },
    pick: function (id) {
      var d = choices.devices.filter(function (c) { return c.device === String(id); })[0];
      startForm($.extend({}, d, { mode: d.kind === "washer" ? "hint" : d.kind === "pool" || d.kind === "pump" ? "daily" : "sun" }));
    },
    pickhint: function () { startForm({ mode: "hint" }); },
    edit: function (id) { startForm(S.devices.filter(function (d) { return d.id === String(id); })[0]); },
    up: function (id) {
      var ids = S.devices.map(function (d) { return d.id; }), i = ids.indexOf(String(id));
      ids.splice(i - 1, 0, ids.splice(i, 1)[0]);
      send({ action: "order", ids: ids });
    },
    usage: function (id) { readForm(); form.mode = id; draw(); },
    tariff: function (id) { readForm(); form.kind = id; draw(); },
    flip: function (role) { readForm(); var s = own(role); s.invert = !s.invert; draw(); },
    remove: function (id) { if (!confirmRemove) { readForm(); confirmRemove = true; draw(); return; } send({ action: "remove", id: id }); },
    save: function () {
      readForm();
      var settings = {};
      ["name", "mode", "power", "hours", "kwh", "until", "block", "extra", "min_on", "min_off", "sun_share", "price_max", "on_cmd", "off_cmd", "level_cmd", "level_unit", "level_min", "level_max", "only_if", "done_if", "notify"].forEach(function (k) { settings[k] = form[k]; });
      if (!form.name) settings.name = t("namePh");
      if (form.id) send({ action: "edit", id: form.id, settings: settings });
      else { settings.device = form.device; send({ action: "add", settings: settings }); }
    },
    savehouse: saveHouse
  };
  // the source of a role, a copy of the automatic one when it is changed
  function own(role) {
    var s = form.sources[role], now = S.sources[role];
    if (!s) s = form.sources[role] = { device: now.device, reading: now.reading, invert: now.invert, unit: now.unit };
    form.touched[role] = true;
    return s;
  }
  root.off(".em").on("click.em", "[data-em]", function () { ACTS[$(this).attr("data-em")]($(this).attr("data-id")); });
  root.on("change.em", "[data-source]", function () {
    var role = $(this).attr("data-source"), v = $(this).val(), i = v.indexOf(":");
    readForm(); form.touched[role] = true;
    if (v === "auto") delete form.sources[role];
    else if (v === "none") form.sources[role] = null;
    else {
      var c = choices.sources[role].filter(function (o) { return o.device + ":" + o.reading === v; })[0] || {};
      form.sources[role] = { device: v.slice(0, i), reading: v.slice(i + 1), invert: false, unit: c.unit || "" };
    }
    draw();
  });
  root.on("change.em", "[data-unit]", function () { own($(this).attr("data-unit")).unit = $(this).val(); });
  root.on("input.em", "#emSearch", function () {
    var q = $(this).val().toLowerCase();
    root.find(".em-pick").each(function () { $(this).toggle($(this).text().toLowerCase().indexOf(q) >= 0); });
  });
  var resized;
  $(window).off("resize.em").on("resize.em", function () { clearTimeout(resized); resized = setTimeout(function () { if (S && view === "main") drawChart(); }, 200); });
  $(document).off("visibilitychange.em").on("visibilitychange.em", function () { if (!document.hidden) refresh(); });
  css();
  root.text(t("loading"));
  refresh();
}
