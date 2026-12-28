/* Automations: visual editor for DOIF and overview of all automations (fhempy doif_editor) */
/* global FW_cmd, FW_root, $ */
(function () {
  "use strict";

  var T = {
    DE: {
      title: "Automations", rules: "Automations", values: "Werte", map: "Zusammenhänge", plan: "Tagesplan", changes: "Änderungen",
      newRule: "Neue Regel", search: "Suchen…", edit: "Bearbeiten", back: "Zurück", save: "Speichern", saved: "Gespeichert",
      cancel: "Abbrechen", ok: "Übernehmen",
      copyDevs: "Für andere Geräte übernehmen", copyDevsHelp: "Wähle für jedes Gerät, welches in der Kopie verwendet wird. Die Kopie wird erst beim Speichern angelegt.", copyName: "Name", copy_: "Kopie",
      copyKeep: "gleich lassen", copyFor: "Statt {d}", copyNone: "Wähle mindestens ein anderes Gerät.", copyCreate: "Kopie anlegen", copyDone: "Kopie erstellt, noch nicht gespeichert", del: "Löschen", code: "Code", visual: "Ansicht", test: "Testen",
      when: "WENN", and: "UND", or: "ODER", then: "DANN", elseif: "SONST WENN", else: "SONST", oneOf: "eine davon",
      allOf: "alle davon", caseN: "Fall {n}", comment: "Beschreibung (optional)", addCond: "Bedingung", addGroup: "Gruppe",
      addCmd: "Befehl", addStep: "Danach", addCase: "Sonst-wenn-Fall", addElse: "Sonst-Fall", wait: "nach {t}",
      waitEdit: "Warten vor diesem Schritt", noWait: "sofort", trigger: "Löst aus: Änderung startet die Regel",
      check: "Nur prüfen: startet die Regel nicht", chooseDevice: "Gerät wählen", reading: "Wert", value: "Vergleichswert",
      changes_: "ändert sich", isTrue: "ist wahr", reports: "meldet", anyEvent: "Ereignis", at: "um", between: "zwischen",
      every: "alle", everyIn: "alle {t}", not: "NICHT", days: "Tage", allDays: "jeden Tag", weekend: "Wochenende",
      workday: "Werktag", sunrise: "Sonnenaufgang", sunset: "Sonnenuntergang", offset: "Versatz (Minuten)",
      clock: "Uhrzeit", fromReading: "aus einem Reading", timeKind: "Art", condKind: "Art der Bedingung",
      k_cmp: "Gerät hat Wert", k_change: "Gerät ändert sich", k_event: "Gerät meldet Ereignis", k_time: "Uhrzeit",
      k_range: "Zeitraum", k_every: "Regelmäßig", k_code: "Perl-Ausdruck", k_agg: "Mehrere Geräte",
      command: "Befehl", args: "Wert / Parameter", setreading: "Reading setzen", fhemcmd: "FHEM-Befehl", perl: "Perl",
      cmdKind: "Art des Befehls", k_set: "Gerät schalten", k_setreading: "Reading setzen", k_fhem: "FHEM-Befehl",
      k_perl: "Perl-Code", advanced: "Erweitert", nowQ: "Was würde jetzt passieren?", nowWould: "Jetzt würde {c} ausgeführt.",
      nowNothing: "Jetzt würde nichts ausgeführt.",
      whatIf: "Was wäre wenn?", whatIfD: "Werte annehmen und sehen, welcher Fall greifen würde. Leere Felder behalten den aktuellen Wert.", whatIfTime: "Uhrzeit", whatIfRun: "Prüfen", whatIfReset: "Zurücksetzen",
      whatIfWould: "Dann würde {c} ausgeführt.", whatIfNothing: "Dann würde nichts ausgeführt.", whatIfBlocked: "Dann würde {c} zutreffen, ist aber schon ausgeführt worden (DOIF wiederholt ihn nicht).", nowBlocked: "{c} ist schon ausgeführt worden, DOIF wiederholt ihn nicht (siehe Erweitert).",
      nowUnknown: "Ein Teil ist Perl-Code und kann hier nicht ausgewertet werden.", nowDisabled: "Die Regel ist ausgeschaltet.",
      waiting: "Wartet: {t}", lastTrigger: "Zuletzt ausgelöst durch: {t}", simulate: "Was wäre passiert?",
      simDays: "letzte {n} Tage", simNone: "In diesem Zeitraum wäre nichts ausgeführt worden.",
      simCount: "{n} Ausführungen", simUnknown: "{n} Auslöser konnten wegen Perl-Code nicht ausgewertet werden.",
      noHistory: "Für die Simulation wird ein Timeline-Gerät gebraucht (define timeline fhempy timeline).",
      versions: "Versionen", restore: "Wiederherstellen", noVersions: "Noch keine gespeicherten Versionen.",
      runNow: "Jetzt ausführen", on: "an", off: "aus", enabled: "eingeschaltet", disabled: "ausgeschaltet",
      lastRun: "zuletzt {t}", never: "noch nie", codeParts: "{n} Code-Teile", allVisual: "komplett visuell",
      perlMode: "Perl-Modus: jeder Block wird bei seinen Auslösern ausgeführt.", block: "Block", name: "Name",
      alias: "Anzeigename", room: "Raum", ruleName: "Name in FHEM", template: "Vorlage", t_empty: "Leere Regel",
      t_motion: "Licht bei Bewegung", t_schedule: "Zeitplan", t_window: "Fenster offen: Heizung runter",
      t_notify: "Benachrichtigung", t_irrigation: "Bewässerung nach Wetter", t_cook: "Kochzeit mit Erinnerung",
      calcQ: "Vorher rechnen", calcNone: "nicht rechnen", zoomHint: "Mausrad zoomt, ziehen verschiebt", zoomFit: "Alles zeigen", health: "Health Check", healthOk: "Keine Probleme gefunden.", hints: "{n} Hinweise",
      h_conflict: "{d} wird von mehreren Regeln unterschiedlich geschaltet.", h_flaps: "{n}× schnell hin und her in 7 Tagen.",
      h_loop: "Diese Regeln lösen sich gegenseitig aus (Schleife).", h_selfloop: "Diese Regel schaltet ein Gerät, das sie selbst auslöst.",
      h_missing: "Gerät fehlt: {d}", h_dead: "Seit über {n} Tagen nicht mehr ausgeführt.", h_deadNever: "Wurde noch nie ausgeführt.",
      h_duplicate: "Diese Regeln sind identisch.", h_error: "Fehler: {t}", h_unused_value: "Wert „{t}“ wird von keiner Regel benutzt.",
      wins: "{r} hat Vorrang", disableRule: "Ausschalten", focus: "Blick auf", house: "ganzes Haus", inputs: "Auslöser und Abfragen",
      outputs: "Geschaltete Geräte", time: "Zeit", why: "Warum ist das so?", whyQ: "Warum hat ein Gerät seinen Zustand?",
      whyCause: "{r} hat um {t} geschaltet", whyTrigger: "ausgelöst durch {t}", whyManual: "Keine Regel hat zu dieser Zeit geschaltet: vermutlich von Hand, per App oder vom Gerät selbst.",
      whyNoChange: "Keine Änderung in den letzten 24 Stunden gefunden.", candidates: "Diese Regeln können es schalten:",
      planEmpty: "Heute ist nichts mehr geplant.", nowLine: "jetzt", planTimer: "Zeitpunkt", planWait: "Wartezeit endet",
      planDone: "ausgeführt", planAt: "at", noChanges: "Noch keine Änderungen.", c_created: "angelegt", c_saved: "gespeichert",
      c_modified: "in FHEM geändert", c_defined: "in FHEM angelegt", c_deleted: "gelöscht", c_renamed: "umbenannt",
      rename: "Umbenennen", renameTitle: "{r} umbenennen", renameHelp: "Neuer FHEM-Name der Regel (nur Buchstaben, Ziffern, Punkt und _). Der Anzeigename oben links bleibt.", renameBad: "Nur Buchstaben, Ziffern, Punkt und _ erlaubt", renameSaveFirst: "Bitte zuerst speichern", renamedTo: "Umbenannt in {n}",
      c_restored: "wiederhergestellt", c_enabled: "eingeschaltet", c_disabled: "ausgeschaltet", c_paused: "pausiert bis", c_resumed: "Pause beendet",
      pause: "Pausieren", pausedUntil: "pausiert bis {t}", resume: "Fortsetzen", pauseTitle: "{r} pausieren",
      pauseHelp: "Die Regel wird ausgeschaltet und schaltet sich danach von selbst wieder ein.", pauseClock: "Oder bis Uhrzeit",
      p_1h: "1 Stunde", p_2h: "2 Stunden", p_4h: "4 Stunden", p_8h: "8 Stunden", p_1d: "1 Tag", pausedN: "{n} pausiert", c_value: "Wert gespeichert",
      c_value_deleted: "Wert gelöscht", newValue: "Neuer Wert", valueTitle: "Bezeichnung", unit: "Einheit",
      start: "Start mit", mul: "× Faktor", add: "+ dazu", sub: "− weg", set: "= ersetzen durch", fixed: "fester Wert",
      dependsOn: "je nach", onlyIf: "nur wenn", src_reading: "Gerät", src_history: "Verlauf", src_time: "Uhrzeit/Tag",
      src_input: "Eingabe", src_value: "anderer Wert", m_direct: "direkt", m_per: "pro Einheit", m_steps: "Stufen",
      m_values: "Texte", m_linear: "gleitend", from: "von", to: "bis", result: "Ergebnis", otherwise: "sonst",
      limits: "Grenzen", min: "mindestens", max: "höchstens", round: "runden auf", useIn: "In Regeln: {a} (bei Warten: {b})",
      f_sum: "Summe", f_min: "Minimum", f_max: "Maximum", f_avg: "Durchschnitt", f_count: "Anzahl Änderungen",
      f_since: "Sekunden seit letzter Änderung", hours: "der letzten Stunden", hour: "Stunde", weekday: "Wochentag",
      roomValuesT: "Raumwerte", roomValuesHelp: "Ein Wert für einen ganzen Raum, z. B. wie viele Fenster offen sind. Neue Geräte im Raum zählen automatisch mit. Anlegen: in einer Regel „Ganzer Raum“ aus der Geräteliste wählen oder set {d} room_value <Raum> <Art>.",
      month: "Monat", addRow: "Zeile", inputsT: "Eingaben", newInput: "Neue Eingabe", inputKind: "Art", number: "Zahl",
      choice: "Auswahl", options: "Auswahl (mit Komma)", current: "aktuell", unknown: "unbekannt", noValues: "Noch keine berechneten Werte.",
      valuesHelp: "Ein Wert wird wie ein Kassenzettel von oben nach unten gerechnet. fhempy schreibt das Ergebnis als Reading, jede Regel kann es benutzen.",
      empty: "leer", needDevice: "Bitte in jedem Baustein ein Gerät wählen.", error: "Fehler", confirmDelete: "„{n}“ wirklich löschen? Es bleibt als Version erhalten.",
      kinds_all: "Alle", kinds_light: "Licht", kinds_switch: "Schalter", kinds_sensor: "Sensoren", kinds_climate: "Heizung",
      kinds_blind: "Rollläden", kinds_rule: "Regeln", stateR: "Status", applyCode: "In Ansicht übernehmen",
      codeHelp: "Definition und Attribute wie in FHEM. Unveränderte Teile bleiben beim Speichern genau so erhalten.",
      attrsT: "Attribute", q_do: "Bei jedem Auslöser ausführen, auch wenn derselbe Fall schon ausgeführt wurde",
      q_resetwait: "Wartezeit bei erneutem Auslösen neu starten (do resetwait)", q_checkall: "Bei Ereignissen und Zeiten alle Fälle prüfen",
      q_selftrigger: "Darf sich selbst auslösen", q_timerWithWait: "Zeiten erst nach der Wartezeit neu planen",
      q_initialize: "Status beim Start", q_repeatsame: "Höchstens so oft hintereinander", q_cmdpause: "Danach Pause (Sekunden)",
      q_waitsame: "Nur wenn innerhalb von Sekunden zweimal ausgelöst", q_waitdel: "Wartezeit abbrechen, wenn neu ausgelöst (Sekunden)",
      q_cmdState: "Status-Text dieses Falls", q_state: "Status der Regel (Ausdruck)", q_startup: "Beim Start ausführen",
      perCase: "Für diesen Fall", forRule: "Für die ganze Regel", nothingYet: "Noch keine Regeln. Lege die erste an!", loadFailed: "Die Automations konnten nicht geladen werden. Bitte die Seite neu laden.", noAnswer: "FHEM oder fhempy ist gerade beschäftigt und hat nicht geantwortet. Bitte gleich noch einmal versuchen.",
      p_no_trigger: "Fall {c} hat keinen Auslöser (nur Prüfungen) und wird nie ausgeführt.",
      p_single_case: "Nur ein Fall: DOIF führt ihn erst wieder aus, wenn die Bedingung dazwischen falsch war.",
      p_wait_always: "Mit „bei jedem Auslöser ausführen“ startet die Wartezeit bei jedem Ereignis neu.",
      p_self_trigger: "Die Regel schaltet {d} und wird auch von {d} ausgelöst.", fixElse: "Sonst-Fall hinzufügen", fixAlways: "Jedes Mal ausführen",
      sec: "Sek.", mins: "Min.", hrs: "Std.", computed: "berechneter Wert", loading: "Lädt…", device: "Gerät",
      deviceBox: "Wer steuert das?", controlledBy: "Geschaltet von", usedBy: "Benutzt von", noRules: "Keine Regel benutzt dieses Gerät.",
      editVisual: "Visuell bearbeiten", conflictHint: "Mehrere Regeln schalten dieses Gerät.", open: "öffnen", today: "Heute",
      noRoom: "Ohne Raum"
    },
    EN: {
      title: "Automations", rules: "Automations", values: "Values", map: "Relations", plan: "Day plan", changes: "Changes",
      newRule: "New rule", search: "Search…", edit: "Edit", back: "Back", save: "Save", saved: "Saved",
      cancel: "Cancel", ok: "Apply",
      copyDevs: "Use for other devices", copyDevsHelp: "Choose for each device which one the copy uses. The copy is only created when you save it.", copyName: "Name", copy_: "copy",
      copyKeep: "keep", copyFor: "Instead of {d}", copyNone: "Choose at least one other device.", copyCreate: "Create copy", copyDone: "Copy created, not saved yet", del: "Delete", code: "Code", visual: "Visual", test: "Test",
      when: "WHEN", and: "AND", or: "OR", then: "THEN", elseif: "ELSE IF", else: "ELSE", oneOf: "one of",
      allOf: "all of", caseN: "Case {n}", comment: "Description (optional)", addCond: "Condition", addGroup: "Group",
      addCmd: "Command", addStep: "Then", addCase: "Else-if case", addElse: "Else case", wait: "after {t}",
      waitEdit: "Wait before this step", noWait: "immediately", trigger: "Trigger: a change starts the rule",
      check: "Check only: doesn't start the rule", chooseDevice: "Choose device", reading: "Reading", value: "Value",
      changes_: "changes", isTrue: "is true", reports: "reports", anyEvent: "Event", at: "at", between: "between",
      every: "every", everyIn: "every {t}", not: "NOT", days: "Days", allDays: "every day", weekend: "weekend",
      workday: "workday", sunrise: "sunrise", sunset: "sunset", offset: "Offset (minutes)",
      clock: "Time", fromReading: "from a reading", timeKind: "Kind", condKind: "Kind of condition",
      k_cmp: "Device has value", k_change: "Device changes", k_event: "Device reports event", k_time: "Time",
      k_range: "Period", k_every: "Regularly", k_code: "Perl expression", k_agg: "Several devices",
      command: "Command", args: "Value / parameters", setreading: "Set reading", fhemcmd: "FHEM command", perl: "Perl",
      cmdKind: "Kind of command", k_set: "Switch device", k_setreading: "Set reading", k_fhem: "FHEM command",
      k_perl: "Perl code", advanced: "Advanced", nowQ: "What would happen now?", nowWould: "Now {c} would be executed.",
      nowNothing: "Now nothing would be executed.",
      whatIf: "What if?", whatIfD: "Assume values and see which case would apply. Empty fields keep the current value.", whatIfTime: "Time", whatIfRun: "Check", whatIfReset: "Reset",
      whatIfWould: "Then {c} would be executed.", whatIfNothing: "Then nothing would be executed.", whatIfBlocked: "Then {c} would apply, but it was executed already (DOIF doesn't repeat it).", nowBlocked: "{c} was already executed, DOIF doesn't repeat it (see Advanced).",
      nowUnknown: "A part is Perl code and can't be evaluated here.", nowDisabled: "The rule is switched off.",
      waiting: "Waiting: {t}", lastTrigger: "Last triggered by: {t}", simulate: "What would have happened?",
      simDays: "last {n} days", simNone: "Nothing would have been executed in this period.",
      simCount: "{n} executions", simUnknown: "{n} triggers couldn't be evaluated because of Perl code.",
      noHistory: "The simulation needs a timeline device (define timeline fhempy timeline).",
      versions: "Versions", restore: "Restore", noVersions: "No saved versions yet.",
      runNow: "Run now", on: "on", off: "off", enabled: "on", disabled: "off",
      lastRun: "last {t}", never: "never", codeParts: "{n} code parts", allVisual: "fully visual",
      perlMode: "Perl mode: each block runs on its own triggers.", block: "Block", name: "Name",
      alias: "Display name", room: "Room", ruleName: "Name in FHEM", template: "Template", t_empty: "Empty rule",
      t_motion: "Light on motion", t_schedule: "Schedule", t_window: "Window open: heating down",
      t_notify: "Notification", t_irrigation: "Irrigation by weather", t_cook: "Cooking time with reminder",
      calcQ: "Calculate first", calcNone: "no calculation", zoomHint: "Scroll to zoom, drag to move", zoomFit: "Show all", health: "Health check", healthOk: "No problems found.", hints: "{n} hints",
      h_conflict: "{d} is switched differently by several rules.", h_flaps: "{n}× fast back and forth in 7 days.",
      h_loop: "These rules trigger each other (loop).", h_selfloop: "This rule switches a device that triggers it.",
      h_missing: "Device missing: {d}", h_dead: "Not executed for more than {n} days.", h_deadNever: "Never executed.",
      h_duplicate: "These rules are identical.", h_error: "Error: {t}", h_unused_value: "Value “{t}” isn't used by any rule.",
      wins: "{r} wins", disableRule: "Switch off", focus: "Focus", house: "whole house", inputs: "Triggers and checks",
      outputs: "Switched devices", time: "Time", why: "Why is it so?", whyQ: "Why does a device have its state?",
      whyCause: "{r} switched at {t}", whyTrigger: "triggered by {t}", whyManual: "No rule switched at this time: probably by hand, an app or the device itself.",
      whyNoChange: "No change found in the last 24 hours.", candidates: "These rules can switch it:",
      planEmpty: "Nothing more planned for today.", nowLine: "now", planTimer: "Time", planWait: "Wait ends",
      planDone: "executed", planAt: "at", noChanges: "No changes yet.", c_created: "created", c_saved: "saved",
      c_modified: "changed in FHEM", c_defined: "created in FHEM", c_deleted: "deleted", c_renamed: "renamed",
      rename: "Rename", renameTitle: "Rename {r}", renameHelp: "New FHEM name of the rule (only letters, digits, dot and _). The display name at the top left stays.", renameBad: "Only letters, digits, dot and _ are allowed", renameSaveFirst: "Please save first", renamedTo: "Renamed to {n}",
      c_restored: "restored", c_enabled: "switched on", c_disabled: "switched off", c_paused: "paused until", c_resumed: "pause ended",
      pause: "Pause", pausedUntil: "paused until {t}", resume: "Resume", pauseTitle: "Pause {r}",
      pauseHelp: "The rule is switched off and comes back on by itself afterwards.", pauseClock: "Or until a time",
      p_1h: "1 hour", p_2h: "2 hours", p_4h: "4 hours", p_8h: "8 hours", p_1d: "1 day", pausedN: "{n} paused", c_value: "value saved",
      c_value_deleted: "value deleted", newValue: "New value", valueTitle: "Title", unit: "Unit",
      start: "Start with", mul: "× factor", add: "+ add", sub: "− subtract", set: "= replace by", fixed: "fixed value",
      dependsOn: "depending on", onlyIf: "only if", src_reading: "Device", src_history: "History", src_time: "Time/day",
      src_input: "Input", src_value: "other value", m_direct: "direct", m_per: "per unit", m_steps: "steps",
      m_values: "texts", m_linear: "sliding", from: "from", to: "to", result: "Result", otherwise: "otherwise",
      limits: "Limits", min: "at least", max: "at most", round: "round to", useIn: "In rules: {a} (for waiting: {b})",
      f_sum: "Sum", f_min: "Minimum", f_max: "Maximum", f_avg: "Average", f_count: "Number of changes",
      f_since: "Seconds since last change", hours: "of the last hours", hour: "Hour", weekday: "Weekday",
      roomValuesT: "Room values", roomValuesHelp: "One value for a whole room, e.g. how many windows are open. New devices in the room count automatically. Create: choose \u201cWhole room\u201d in the device list of a rule or set {d} room_value <room> <kind>.",
      month: "Month", addRow: "Row", inputsT: "Inputs", newInput: "New input", inputKind: "Kind", number: "Number",
      choice: "Choice", options: "Choices (comma separated)", current: "current", unknown: "unknown", noValues: "No computed values yet.",
      valuesHelp: "A value is calculated like a receipt from top to bottom. fhempy writes the result as reading, every rule can use it.",
      empty: "empty", needDevice: "Please choose a device in every part.", error: "Error", confirmDelete: "Really delete “{n}”? It is kept as version.",
      kinds_all: "All", kinds_light: "Lights", kinds_switch: "Switches", kinds_sensor: "Sensors", kinds_climate: "Heating",
      kinds_blind: "Blinds", kinds_rule: "Rules", stateR: "State", applyCode: "Apply to visual view",
      codeHelp: "Definition and attributes as in FHEM. Unchanged parts are kept exactly when saving.",
      attrsT: "Attributes", q_do: "Execute on every trigger, even if the same case was executed before",
      q_resetwait: "Restart the waiting time on a new trigger (do resetwait)", q_checkall: "Check all cases on events and times",
      q_selftrigger: "May trigger itself", q_timerWithWait: "Plan times again only after the waiting time",
      q_initialize: "State at start", q_repeatsame: "At most this many times in a row", q_cmdpause: "Pause afterwards (seconds)",
      q_waitsame: "Only if triggered twice within seconds", q_waitdel: "Cancel the waiting time when triggered again (seconds)",
      q_cmdState: "State text of this case", q_state: "State of the rule (expression)", q_startup: "Execute at start",
      perCase: "For this case", forRule: "For the whole rule", nothingYet: "No rules yet. Create the first one!", loadFailed: "The automations could not be loaded. Please reload the page.", noAnswer: "FHEM or fhempy is busy and didn't answer. Please try again in a moment.",
      p_no_trigger: "Case {c} has no trigger (only checks) and is never executed.",
      p_single_case: "Only one case: DOIF executes it again only after the condition was false in between.",
      p_wait_always: "With “execute on every trigger” the waiting time restarts on every event.",
      p_self_trigger: "The rule switches {d} and is triggered by {d} as well.", fixElse: "Add else case", fixAlways: "Execute every time",
      sec: "s", mins: "min", hrs: "h", computed: "computed value", loading: "Loading…", device: "Device",
      deviceBox: "Who controls this?", controlledBy: "Switched by", usedBy: "Used by", noRules: "No rule uses this device.",
      editVisual: "Edit visually", conflictHint: "Several rules switch this device.", open: "open", today: "Today",
      noRoom: "Without room"
    }
  };

  var OPS = {
    DE: { "==": "ist", "!=": "ist nicht", "<": "kleiner als", ">": "größer als", "<=": "höchstens", ">=": "mindestens",
      eq: "ist", ne: "ist nicht", lt: "vor (Text)", gt: "nach (Text)", le: "bis (Text)", ge: "ab (Text)", "=~": "enthält", "!~": "enthält nicht" },
    EN: { "==": "is", "!=": "is not", "<": "less than", ">": "greater than", "<=": "at most", ">=": "at least",
      eq: "is", ne: "is not", lt: "before (text)", gt: "after (text)", le: "up to (text)", ge: "from (text)", "=~": "contains", "!~": "doesn't contain" }
  };
  var DAYNAMES = { DE: ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"], EN: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] };

  var S = { device: "", lang: "DE", tab: "rules", overview: null, catalog: null, rule: null, model: null, orig: null,
    view: "visual", now: null, sim: null, dirty: false, filter: "", focus: { kind: "house", id: "" }, value: null };

  function t(key, params) {
    var text = (T[S.lang] && T[S.lang][key]) || T.EN[key] || key;
    if (params) Object.keys(params).forEach(function (k) { text = text.split("{" + k + "}").join(params[k]); });
    return text;
  }
  function translit(v) {
    var map = { "ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss" };
    return String(v).replace(/[äöüÄÖÜß]/g, function (c) { return map[c]; });
  }
  function esc(v) { return $("<div>").text(v === undefined || v === null ? "" : String(v)).html(); }
  function attr(v) { return esc(v).replace(/"/g, "&quot;"); }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function b64(obj) {
    var bytes = new TextEncoder().encode(JSON.stringify(obj)), bin = "";
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    // base64url without padding: FHEM takes "a=b" as named argument
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function cmd(command, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(command) + "&XHR=1", function (r) { if (cb) cb(r); });
  }
  // empty: FHEM stopped waiting for fhempy, ask again (only twice, FHEM is
  // frozen up to 3 s each time)
  function getJSON(sub, cb, tries) {
    tries = tries || 0;
    cmd("get " + S.device + " " + sub, function (r) {
      var data, text = String(r || "").trim();
      if (!text && tries < 2) { setTimeout(function () { getJSON(sub, cb, tries + 1); }, 1000 * (tries + 1)); return; }
      try { data = JSON.parse(text); } catch (e) { data = { error: text || t("noAnswer") }; }
      cb(data);
    });
  }
  // gets answered from the index of all rules: "pending" while it is built
  function getJSONReady(sub, cb) {
    var tries = 0;
    (function ask() {
      getJSON(sub, function (data) {
        if (data && data.pending && ++tries < 60) { setTimeout(ask, 1000); return; }
        cb(data);
      });
    })();
  }
  function setCmd(sub, cb) {
    cmd("set " + S.device + " " + sub, function (r) {
      var data = null;
      try { data = JSON.parse(r); } catch (e) { data = null; }
      if (data && data.ok) { cb(null, data); return; }
      if (!r || !String(r).trim()) { cb(null, {}); return; }
      cb(String(r), null);
    });
  }
  // sets with data: FHEM replies empty when fhempy needs longer than 50 ms,
  // then the result is fetched with get reply <rid>
  function setData(sub, data, cb) {
    data = Object.assign({}, data, { rid: Math.random().toString(36).slice(2) });
    cmd("set " + S.device + " " + sub + " " + b64(data), function (r) {
      if (r && String(r).trim()) { finish(String(r)); return; }
      var tries = 0;
      (function poll() {
        getJSON("reply " + data.rid, function (res) {
          if (res.pending && ++tries < 60) { setTimeout(poll, 250); return; }
          finish(res.pending ? "" : res.reply === undefined ? (res.error || "") : String(res.reply || ""));
        });
      })();
    });
    function finish(text) {
      var parsed = null;
      try { parsed = JSON.parse(text); } catch (e) { parsed = null; }
      if (parsed && parsed.ok) cb(null, parsed);
      else if (!text.trim()) cb(null, {});
      else cb(text, null);
    }
  }
  function storageGet(key) { try { return window.localStorage.getItem("fhempyRegeln." + key); } catch (e) { return null; } }
  function storageSet(key, v) { try { window.localStorage.setItem("fhempyRegeln." + key, v); } catch (e) { /* private */ } }
  function ago(ts) {
    if (!ts) return t("never");
    var d = new Date(ts * 1000), now = new Date();
    var hm = pad(d.getHours()) + ":" + pad(d.getMinutes());
    if (d.toDateString() === now.toDateString()) return hm;
    return pad(d.getDate()) + "." + pad(d.getMonth() + 1) + ". " + hm;
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function clockOf(ts) { var d = new Date(ts * 1000); return pad(d.getHours()) + ":" + pad(d.getMinutes()); }
  function dayOf(ts) { var d = new Date(ts * 1000); return DAYNAMES[S.lang][d.getDay()] + " " + pad(d.getDate()) + "." + pad(d.getMonth() + 1) + "."; }

  var ICONS = {
    bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>', pause: '<path d="M9 5v14M15 5v14"/>', plus: '<path d="M12 5v14M5 12h14"/>', x: '<path d="M6 6l12 12M18 6 6 18"/>',
    back: '<path d="M15 18l-6-6 6-6"/>', clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    code: '<path d="m8 8-5 4 5 4M16 8l5 4-5 4"/>', play: '<path d="M7 5v14l11-7z"/>', check: '<path d="M5 12l5 5 9-10"/>',
    warn: '<path d="M12 3 2 20h20zM12 10v4M12 17v.5"/>', info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.5"/>',
    light: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0 0 12 3z"/>',
    plug: '<path d="M9 2v6M15 2v6M6 8h12v3a6 6 0 0 1-12 0zM12 17v5"/>', sensor: '<circle cx="12" cy="12" r="3"/><path d="M5 5a10 10 0 0 0 0 14M19 5a10 10 0 0 1 0 14"/>',
    temp: '<path d="M14 14V5a2 2 0 0 0-4 0v9a4 4 0 1 0 4 0z"/>', blind: '<path d="M4 4h16M5 4v12h14V4M5 8h14M5 12h14M12 16v4"/>',
    rule: '<path d="M4 6h10M4 12h16M4 18h7"/><circle cx="18" cy="6" r="2"/>', dev: '<rect x="5" y="3" width="14" height="18" rx="3"/><path d="M10 17h4"/>',
    hist: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5"/>', edit: '<path d="M4 20h4L19 9l-4-4L4 16zM14 6l4 4"/>',
    trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>', search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    up: '<path d="M6 15l6-6 6 6"/>', down: '<path d="M6 9l6 6 6-6"/>',
    maximize: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'
  };
  function icon(name, cls) {
    return '<svg class="rg-i ' + (cls || "") + '" viewBox="0 0 24 24">' + (ICONS[name] || "") + "</svg>";
  }
  function kindIcon(kind) {
    return { light: "light", dimmer: "light", switch: "plug", outlet: "plug", blind: "blind", thermostat: "temp",
      temperature: "temp", humidity: "temp", contact: "sensor", motion: "sensor", lock: "sensor" }[kind] || "dev";
  }

  /* ------------------------------------------------------------------ css */

  function css() {
    if ($("#fhempyRegelnCss").length) return;
    $("head").append('<style id="fhempyRegelnCss">' +
      ".rg,.rg-modal-dim{--pg:#EEF0F3;--card:#fff;--line:#E3E6EB;--line2:#EEF0F3;--tx:#1C2128;--mu:#69717D;--mu2:#9AA1AC;--blue:#3D7FC4;--blue2:#E8F1FB;--blue3:#C9DDF3;" +
      "--green:#1E9E5A;--green2:#E5F6EC;--amber:#C77700;--amber2:#FFF4DF;--amber3:#F4D49A;--violet:#6B5BD6;--violet2:#EEEBFD;--red:#D2453F;--red2:#FCE9E8;" +
      "}" +
      ".rg{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--tx);font-size:var(--fs-m,14px);background:var(--pg);border-radius:16px;padding:16px;margin:0 0 16px;line-height:1.4;text-align:left}" +
      ".rg *,.rg-modal *{box-sizing:border-box}" +
      "@keyframes rgIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}.rg.rg-in{animation:rgIn .28s ease-out}" +
      "@media (prefers-reduced-motion:reduce){.rg.rg-in{animation:none}}" +
      ".rg-i{width:18px;height:18px;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none;vertical-align:middle}" +
      ".rg-i,.rg-i *{fill:none!important;stroke:currentColor!important}" +
      ".rg-i.s{width:15px;height:15px}" +
      ".rg-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px}" +
      ".rg-head h2{font-size:var(--fs-xl,22px);font-weight:var(--fw-b,700);margin:0;letter-spacing:-.3px}" +
      ".rg-tabs{display:inline-flex;background:var(--soft2,#E2E5EA);border-radius:18px;padding:3px;gap:2px;flex-wrap:wrap}" +
      ".rg-tabs a{height:30px;padding:0 14px;border-radius:15px;display:flex;align-items:center;gap:6px;font-size:var(--fs-m,13px);font-weight:600;color:var(--mu);cursor:pointer;text-decoration:none}" +
      ".rg-tabs a.on{background:var(--card,#fff);color:var(--tx);box-shadow:0 1px 2px rgba(0,0,0,.12)}" +
      ".rg-btn{height:34px;padding:0 14px;border-radius:17px;display:inline-flex;align-items:center;gap:6px;font-size:var(--fs-m,13.5px);font-weight:600;border:1px solid var(--line);background:var(--card,#fff);color:var(--tx);white-space:nowrap;cursor:pointer;font-family:inherit}" +
      ".rg-btn.p{background:var(--blue);border-color:var(--blue);color:var(--onblue,#fff)}.rg-btn.g{background:var(--green);border-color:var(--green);color:var(--ongreen,#fff)}" +
      ".rg-btn.q{background:transparent;border-color:transparent;color:var(--blue)}.rg-btn.sm{height:28px;padding:0 10px;font-size:var(--fs-s,12.5px)}" +
      ".rg-btn.r{color:var(--red)}.rg-btn[disabled]{opacity:.5;cursor:default}" +
      ".rg-ml{margin-left:auto}.rg-mu{color:var(--mu)}.rg-small{font-size:var(--fs-s,12.5px)}" +
      ".rg-card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin-bottom:12px}" +
      ".rg-sh{font-size:var(--fs-s,12px);color:var(--mu);text-transform:uppercase;letter-spacing:.07em;font-weight:var(--fw-b,700);margin:14px 0 8px}" +
      ".rg-input,.rg select,.rg textarea,.rg-modal select,.rg-modal textarea{height:34px;border:1px solid var(--line);border-radius:10px;padding:0 10px;font-size:var(--fs-m,14px);background:var(--card,#fff);color:var(--tx);font-family:inherit;max-width:100%}" +
      ".rg textarea,.rg-modal textarea{height:auto;padding:8px 10px;font-family:var(--mono,'DejaVu Sans Mono',monospace);font-size:var(--fs-s,12.5px);width:100%;min-height:70px}" +
      ".rg-list .rg-item{display:flex;align-items:center;gap:12px;padding:12px 14px;border-bottom:1px solid var(--line2);cursor:pointer}" +
      ".rg-list .rg-item:last-child{border-bottom:0}.rg-list .rg-item:hover{background:var(--soft,#F7F9FB)}" +
      ".rg-item .n{font-weight:600}.rg-item .d{color:var(--mu);font-size:var(--fs-s,12.5px);margin-top:2px}" +
      ".rg-badge{display:inline-flex;align-items:center;gap:5px;height:22px;padding:0 9px;border-radius:11px;font-size:var(--fs-s,12px);font-weight:600;white-space:nowrap;background:var(--soft,#EDEFF2);color:var(--mu)}" +
      ".rg-badge.g{background:var(--green2);color:var(--green)}.rg-badge.a{background:var(--amber2);color:var(--amber)}.rg-badge.b{background:var(--blue2);color:var(--blue)}.rg-badge.r{background:var(--red2);color:var(--red)}.rg-badge.v{background:var(--violet2);color:var(--violet)}" +
      ".rg-toggle{width:40px;height:24px;border-radius:12px;background:var(--off,#CBD0D7);position:relative;flex:none;cursor:pointer;border:0}" +
      ".rg-toggle::after{content:'';position:absolute;width:18px;height:18px;border-radius:50%;background:var(--knob,#fff);top:3px;left:3px;box-shadow:0 1px 2px rgba(0,0,0,.2);transition:left .15s}" +
      ".rg-toggle.on{background:var(--green)}.rg-toggle.on::after{left:19px}" +
      ".rg-case{background:var(--card,#fff);border:1px solid var(--line);border-radius:16px;margin-bottom:12px}" +
      ".rg-case.active{border-color:var(--green);box-shadow:0 0 0 3px rgba(30,158,90,.12)}" +
      ".rg-case .hd{display:flex;align-items:center;gap:10px;padding:10px 14px;border-bottom:1px solid var(--line2);flex-wrap:wrap}" +
      ".rg-case .hd input{border:0;background:transparent;font-size:var(--fs-m,13px);color:var(--mu);flex:1;min-width:120px;height:28px}" +
      ".rg-row{display:flex;align-items:center;gap:7px;padding:8px 14px;min-height:46px;flex-wrap:wrap}" +
      ".rg-row+.rg-row{border-top:1px dashed var(--line2)}" +
      ".rg-kw{width:58px;flex:none;font-size:var(--fs-s,11px);font-weight:var(--fw-b,800);letter-spacing:.08em;color:var(--mu);cursor:default}" +
      ".rg-kw.then{color:var(--blue)}.rg-kw.click{cursor:pointer;text-decoration:underline dotted}" +
      ".rg-tok{display:inline-flex;align-items:center;gap:6px;min-height:30px;padding:3px 10px;border-radius:9px;font-size:var(--fs-m,14px);font-weight:600;background:var(--soft,#F2F4F7);border:1px solid transparent;cursor:pointer;max-width:100%;overflow-wrap:anywhere}" +
      ".rg-tok.dev{background:var(--blue2);color:var(--blue4,#1F5E9E)}.rg-tok.val{background:var(--card,#fff);border:1px solid var(--line);border-bottom:2px solid var(--blue3)}" +
      ".rg-tok.time{background:var(--violet2);color:var(--violet4,#4C3FB0)}.rg-tok.act{background:var(--blue);color:var(--onblue,#fff)}.rg-tok.wait{background:var(--amber2);color:var(--amber4,#8A5300)}" +
      ".rg-tok.code{background:#2A2F37;color:#E6E9EE;font-family:var(--mono,'DejaVu Sans Mono',monospace);font-weight:400;font-size:var(--fs-s,12.5px);white-space:pre-wrap}" +
      ".rg-tok.add{background:transparent;border:1px dashed var(--line3,#C4CAD3);color:var(--mu);font-weight:500}.rg-tok.miss{background:var(--red2);color:var(--red)}" +
      ".rg-op{color:var(--mu);font-size:var(--fs-m,14px)}" +
      ".rg-trig{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;flex:none;cursor:pointer;border:0}" +
      ".rg-trig.on{background:var(--amber5,#FFF1C9);color:var(--amber4,#B07800)}.rg-trig.off{background:var(--soft,#F2F4F7);color:var(--mu2,#B3B9C2)}" +
      ".rg-res{margin-left:auto;display:flex;align-items:center;gap:6px;color:var(--mu);font-size:var(--fs-s,12.5px)}" +
      ".rg-res .ok{color:var(--green)}.rg-res .no{color:var(--red)}" +
      ".rg-x{border:0;background:transparent;color:var(--mu2);cursor:pointer;padding:2px;display:inline-flex}" +
      ".rg-x:hover{color:var(--red)}" +
      ".rg-group{border:1px dashed var(--line);border-radius:12px;padding:4px 0;flex:1;min-width:260px}" +
      ".rg-group .rg-row{padding:5px 10px;min-height:40px}" +
      ".rg-hint{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:12px;background:var(--amber2);border:1px solid var(--amber3);color:var(--amber4,#6E4300);font-size:var(--fs-m,13px);margin-bottom:8px;flex-wrap:wrap}" +
      ".rg-hint.info{background:var(--blue2);border-color:var(--blue3);color:var(--blue4,#1F4F80)}.rg-hint.err{background:var(--red2);border-color:var(--red3,#F2C2BF);color:var(--red4,#8A2420)}.rg-hint.ok{background:var(--green2);border-color:var(--green3,#BFE6CF);color:var(--green4,#145F38)}" +
      ".rg-grid{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:16px;align-items:start}" +
      ".rg-side .rg-card{padding:12px 14px}" +
      ".rg-codep{background:#1F242C;color:#D7DCE3;border-radius:14px;padding:12px;font-family:var(--mono,'DejaVu Sans Mono',monospace);font-size:var(--fs-s,12.5px)}" +
      ".rg-codep textarea{background:#262C35;color:#E6E9EE;border-color:#39414D;min-height:180px}" +
      ".rg-modal-dim{position:fixed;inset:0;background:rgba(28,33,40,.42);z-index:10000;display:flex;align-items:center;justify-content:center;padding:16px}" +
      ".rg-modal{background:var(--card,#fff);border-radius:18px;box-shadow:0 30px 80px rgba(0,0,0,.28);width:640px;max-width:100%;max-height:92vh;display:flex;flex-direction:column;overflow:hidden;font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--tx,#1C2128);font-size:var(--fs-m,14px);text-align:left}" +
      ".rg-modal .mh{display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--line,#E3E6EB);background:var(--soft,#F7F8FA)}.rg-modal .mh h3{font-size:var(--fs-l,17px);margin:0}" +
      ".rg-modal .mb{padding:14px 18px;overflow:auto;flex:1}.rg-modal .mf{display:flex;gap:10px;padding:12px 18px;border-top:1px solid var(--line,#E3E6EB);justify-content:flex-end}" +
      ".rg-modal label{display:block;font-size:var(--fs-s,12px);font-weight:var(--fw-b,700);color:var(--mu,#69717D);margin:10px 0 4px;text-transform:uppercase;letter-spacing:.05em}" +
      ".rg-modal .rg-input,.rg-modal select{width:100%}" +
      ".rg-modal label.chk{text-transform:none;letter-spacing:0;font-size:var(--fs-m,14px);font-weight:500;color:var(--tx,#1C2128);display:flex;gap:8px;align-items:center}" +
      ".rg-chips{display:flex;flex-wrap:wrap;gap:6px}.rg-chip{height:32px;padding:0 12px;border-radius:16px;border:1px solid var(--line,#E3E6EB);display:inline-flex;align-items:center;gap:6px;font-size:var(--fs-m,13px);font-weight:600;color:var(--tx2,#3B434E);background:var(--card,#fff);cursor:pointer}" +
      ".rg-chip.on{background:var(--blue,#3D7FC4);border-color:var(--blue,#3D7FC4);color:var(--onblue,#fff)}" +
      ".rg-devs .room{font-size:var(--fs-s,12px);font-weight:var(--fw-b,700);color:var(--mu,#69717D);text-transform:uppercase;letter-spacing:.06em;padding:10px 4px 4px}" +
      ".rg-dev{display:flex;align-items:center;gap:10px;padding:7px 8px;border-radius:12px;cursor:pointer}.rg-dev:hover{background:var(--blue2,#E8F1FB)}" +
      ".rg-dev .ic{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:var(--soft,#F2F4F7);color:var(--mu3,#59616D);flex:none}" +
      ".rg-dev .t{color:var(--mu,#69717D);font-size:var(--fs-s,12px)}.rg-dev .v{margin-left:auto;font-weight:600;font-size:var(--fs-s,12.5px);color:var(--tx2,#3B434E);white-space:nowrap;max-width:40%;overflow:hidden;text-overflow:ellipsis}" +
      ".rg-receipt .rr{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px dashed var(--line);flex-wrap:wrap}" +
      ".rg-receipt .rr .sum{margin-left:auto;font-weight:var(--fw-b,700);font-variant-numeric:tabular-nums}" +
      ".rg-receipt .tot{display:flex;padding:10px 0 0;font-weight:var(--fw-b,800);font-size:var(--fs-l,16px)}.rg-receipt .tot span:last-child{margin-left:auto}" +
      ".rg-map{position:relative;height:max(420px,calc(100vh - 290px));border:1px solid var(--line);border-radius:12px;background:var(--soft,#FBFCFD);overflow:hidden}" +
      ".rg-map>svg{width:100%;height:100%;display:block;touch-action:none;cursor:grab;user-select:none}.rg-map.grab>svg{cursor:grabbing}.rg-map .node{cursor:pointer}" +
      ".rg-zoom{position:absolute;right:10px;top:10px;display:flex;flex-direction:column;background:var(--card,#fff);border:1px solid var(--line);border-radius:10px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.08)}" +
      ".rg-zoom button{width:34px;height:32px;border:0;background:var(--card,#fff);font-size:var(--fs-l,18px);line-height:1;cursor:pointer;color:var(--tx);display:flex;align-items:center;justify-content:center}.rg-zoom button+button{border-top:1px solid var(--line2)}.rg-zoom button:hover{background:var(--blue2)}" +
      ".rg-plan .pe{display:flex;gap:12px;padding:8px 0;border-bottom:1px solid var(--line2);align-items:center;flex-wrap:wrap}" +
      ".rg-plan .pe.past{opacity:.55}.rg-plan .tm{font-weight:var(--fw-b,700);width:52px;font-variant-numeric:tabular-nums}" +
      ".rg-plan .nowl{border-top:2px solid var(--red);margin:6px 0;position:relative}.rg-plan .nowl span{position:absolute;top:-10px;left:0;background:var(--red);color:var(--onred,#fff);font-size:var(--fs-s,11px);font-weight:var(--fw-b,700);padding:1px 6px;border-radius:6px}" +
      ".rg-sim .se{display:flex;gap:10px;padding:6px 0;border-bottom:1px solid var(--line2);font-size:var(--fs-m,13px);flex-wrap:wrap}" +
      ".rg-flex{display:flex;gap:8px;align-items:center;flex-wrap:wrap}" +
      ".rg-q{display:flex;gap:10px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line2);flex-wrap:wrap}.rg-q span{flex:1;min-width:200px}" +
      ".rg-msg{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--inv,#1C2128);color:var(--oninv,#fff);padding:10px 16px;border-radius:12px;z-index:10001;font-size:var(--fs-m,14px);max-width:90vw}" +
      "@media (max-width:820px){.rg-item{flex-wrap:wrap}.rg-item>div{flex-basis:calc(100% - 60px)!important}.rg-item>.rg-badge:first-of-type{margin-left:52px}.rg{padding:10px;border-radius:0;margin:0 0 12px;max-width:calc(100vw - 8px);box-sizing:border-box;overflow:hidden}.rg-grid{grid-template-columns:1fr}.rg-kw{width:auto;flex-basis:100%}.rg-row{padding:8px 10px}" +
      ".rg-head h2{font-size:var(--fs-xl,19px)}.rg-tabs{width:100%;overflow:auto;flex-wrap:nowrap}.rg-tabs a{padding:0 10px}.rg-modal-dim{padding:0;align-items:flex-end}.rg-modal{border-radius:18px 18px 0 0;max-height:94vh}}" +
      "</style>");
  }

  /* ---------------------------------------------------------------- modal */

  function modal(title, body, onOk, okText, extraClass) {
    var $dim = $('<div class="rg-modal-dim"><div class="rg-modal ' + (extraClass || "") + '"><div class="mh"><h3>' + esc(title) +
      '</h3><button class="rg-x rg-ml" data-close>' + icon("x") + '</button></div><div class="mb">' + body +
      '</div><div class="mf">' + '<button class="rg-btn" data-close>' + esc(t("cancel")) + "</button>" +
      (onOk ? '<button class="rg-btn p" data-ok>' + esc(okText || t("ok")) + "</button>" : "") + "</div></div></div>");
    $("body").append($dim);
    $dim.on("click", "[data-close]", function () { $dim.remove(); });
    $dim.on("click", function (e) { if (e.target === $dim[0]) $dim.remove(); });
    $dim.on("click", "[data-ok]", function () { if (onOk($dim.find(".mb")) !== false) $dim.remove(); });
    return $dim;
  }
  // pause a rule: it is switched off and fhempy switches it on again
  function pauseRule(name, title, done) {
    var body = '<p class="rg-mu" style="margin:0 0 12px">' + esc(t("pauseHelp")) + '</p><div style="display:flex;flex-wrap:wrap;gap:8px">' +
      ["1h", "2h", "4h", "8h", "1d"].map(function (k) { return '<button type="button" class="rg-btn" data-pz="' + k + '">' + esc(t("p_" + k)) + "</button>"; }).join("") +
      "</div><label>" + esc(t("pauseClock")) + '</label><input type="time" class="rg-input" data-pzclock style="max-width:140px">';
    function run(spec, $dim) {
      setCmd("pause " + name + " " + spec, function (err) { if (err) toast(err); if ($dim) $dim.remove(); if (done) done(); });
    }
    var $dim = modal(t("pauseTitle", { r: title || name }), body, function ($b) {
      var v = $b.find("[data-pzclock]").val();
      if (!v) return false;
      run(v, null); return true;
    }, t("pause"));
    $dim.on("click", "[data-pz]", function () { run($(this).attr("data-pz"), $dim); });
  }
  function pausedUntil(name) { var p = (S.overview && S.overview.paused) || {}; return p[name] || 0; }
  function toast(text) {
    var $m = $('<div class="rg-msg">' + esc(text) + "</div>");
    $("body").append($m);
    setTimeout(function () { $m.remove(); }, 3500);
  }

  /* -------------------------------------------------------------- catalog */

  // fhempy builds the device list in the background, in large setups the
  // first answer is "pending", then the page asks again. An error isn't
  // cached, the next call asks again.
  var catalogWaiting = null;
  function withCatalog(cb) {
    if (S.catalog) { cb(S.catalog); return; }
    if (catalogWaiting) { catalogWaiting.push(cb); return; }
    catalogWaiting = [cb];
    var tries = 0;
    (function ask() {
      getJSON("catalog", function (data) {
        if (data.pending && ++tries < 60) { setTimeout(ask, 1000); return; }
        var cbs = catalogWaiting;
        catalogWaiting = null;
        if (data.devices) S.catalog = data.devices;
        else if (data.error) toast(data.error);
        cbs.forEach(function (f) { f(S.catalog || []); });
      });
    })();
  }
  function devInfo(name) {
    if (!S.catalog) return null;
    for (var i = 0; i < S.catalog.length; i++) if (S.catalog[i].name === name) return S.catalog[i];
    return null;
  }
  function devLabel(name) {
    if (!name) return t("chooseDevice");
    if (name === "$SELF") return S.lang === "DE" ? "diese Regel" : "this rule";
    if (name === S.device) return t("computed");
    var info = devInfo(name);
    return info && info.alias ? info.alias : name;
  }

  // room values of the editor device: one reading for a whole room (rooms.py)
  var ROOM_KINDS = { open: ["contact"], motion: ["motion"], light: ["light", "dimmer"], temperature: ["temperature", "thermostat"], humidity: ["humidity"] };
  var ROOM_BINARY = ["open", "motion", "light"];
  function roomValue(dev, reading) {
    if (dev !== S.device || !S.overview) return null;
    return (S.overview.room_values || []).filter(function (r) { return r.name === reading; })[0] || null;
  }
  function roomKinds(room) {
    var found = {};
    (S.catalog || []).forEach(function (d) {
      if (d.rule || d.name === S.device || String(d.room || "").split(",").indexOf(room) < 0) return;
      Object.keys(ROOM_KINDS).forEach(function (k) {
        if ((d.kinds || [d.kind]).some(function (x) { return ROOM_KINDS[k].indexOf(x) >= 0; })) found[k] = (found[k] || 0) + 1;
      });
    });
    return found;
  }
  function roomTitle(rv) {
    return rv.room + ": " + (ROOM_BINARY.indexOf(rv.kind) >= 0 ? t("rkn_" + rv.kind) : t("rf_" + rv.func) + " " + t("rk_" + rv.kind));
  }
  // asks what to watch in a room, creates the room value and gives the block
  function pickRoomLeaf(room, check, cb) {
    var found = roomKinds(room), kinds = Object.keys(ROOM_KINDS).filter(function (k) { return found[k]; });
    if (!kinds.length) { toast(t("roomNone")); return; }
    var body = '<div class="rg-devs">' + kinds.map(function (k) {
      var choices = ROOM_BINARY.indexOf(k) >= 0 ? [["count", t("rk_" + k)]] : ["min", "max", "avg"].map(function (f) { return [f, t("rk_" + k) + " (" + t("rf_" + f) + ")"]; });
      return choices.map(function (c) {
        return '<div class="rg-dev" data-rk="' + k + '" data-rf="' + c[0] + '"><div class="ic">' + icon(kindIcon(ROOM_KINDS[k][0])) + '</div><div><div class="n">' + esc(c[1]) +
          '</div><div class="t">' + esc(found[k] === 1 ? t("roomDevice1") : t("roomDevices", { n: found[k] })) + "</div></div></div>";
      }).join("");
    }).join("") + "</div>";
    var $m = modal(t("roomWhat", { r: room }), body, null);
    $m.on("click", "[data-rk]", function () {
      var kind = $(this).attr("data-rk"), func = $(this).attr("data-rf");
      $m.remove();
      setData("room_value_save", { room_value: { room: room, kind: kind, func: func } }, function (err, res) {
        if (err) { toast(err); return; }
        var list = S.overview.room_values = (S.overview.room_values || []).filter(function (r) { return r.name !== res.name; });
        list.push(Object.assign({}, res.item, { members: res.members || [] }));
        var binary = ROOM_BINARY.indexOf(kind) >= 0;
        cb({ t: "cmp", check: !!check, dev: S.device, reading: res.name, fmt: "", op: binary ? ">" : "<",
          value: { k: "number", v: binary ? "0" : kind === "temperature" ? "18" : "40" } });
      });
    });
  }

  var KINDS = { light: ["light", "dimmer"], switch: ["switch", "outlet"], sensor: ["contact", "motion", "temperature", "humidity", "lock"],
    climate: ["thermostat"], blind: ["blind"] };

  function pickDevice(cb, opts) {
    opts = opts || {};
    withCatalog(function (devices) {
      var kind = "all", query = "";
      var body = '<div class="rg-flex" style="margin-bottom:10px"><input class="rg-input" data-q placeholder="' + attr(t("search")) +
        '" style="flex:1"></div><div class="rg-chips" data-kinds>' +
        ["all", "light", "switch", "sensor", "climate", "blind", "rule"].map(function (k) {
          return '<span class="rg-chip' + (k === "all" ? " on" : "") + '" data-k="' + k + '">' + esc(t("kinds_" + k)) + "</span>";
        }).join("") + '</div><div class="rg-devs" data-list></div>';
      var $m = modal(opts.title || t("chooseDevice"), body, null);
      function draw() {
        var q = query.toLowerCase(), rooms = {};
        devices.forEach(function (d) {
          if (kind === "rule" ? !d.rule : (kind !== "all" && KINDS[kind].indexOf(d.kind) < 0)) return;
          if (q && (d.name + " " + d.alias + " " + d.room + " " + d.type).toLowerCase().indexOf(q) < 0) return;
          var room = (d.room || "-").split(",")[0];
          (rooms[room] = rooms[room] || []).push(d);
        });
        var html = "";
        if (opts.self) html += '<div class="rg-dev" data-dev="' + attr(S.device) + '"><div class="ic">' + icon("rule") + '</div><div><div class="n">' + esc(t("computed")) + '</div><div class="t">' + esc(S.device) + "</div></div></div>";
        Object.keys(rooms).sort().forEach(function (room) {
          html += '<div class="room">' + esc(room) + "</div>";
          rooms[room].slice(0, 200).forEach(function (d) {
            html += '<div class="rg-dev" data-dev="' + attr(d.name) + '"><div class="ic">' + icon(d.rule ? "rule" : kindIcon(d.kind)) +
              '</div><div><div class="n">' + esc(d.alias || d.name) + '</div><div class="t">' + esc(d.alias ? d.name + " · " + d.type : d.type) +
              '</div></div><div class="v">' + esc(d.state) + "</div></div>";
          });
        });
        $m.find("[data-list]").html(html || '<div class="rg-mu">–</div>');
      }
      $m.on("input", "[data-q]", function () { query = this.value; draw(); });
      $m.on("click", "[data-k]", function () { kind = $(this).data("k"); $m.find("[data-k]").removeClass("on"); $(this).addClass("on"); draw(); });
      $m.on("click", "[data-dev]", function () { var n = $(this).attr("data-dev"); $m.remove(); cb(n); });
      draw();
      $m.find("[data-q]").focus();
    });
  }

  function readingOptions(dev, selected) {
    var info = devInfo(dev), names = ["state"];
    if (dev === S.device && S.overview) {
      names = [];
      (S.overview.values || []).forEach(function (v) { names.push(v.name); if (["min", "h"].indexOf(v.unit) >= 0) names.push(v.name + "_s"); });
      (S.overview.inputs || []).forEach(function (v) { names.push(v.name); });
      (S.overview.room_values || []).forEach(function (v) { names.push(v.name); });
    } else if (info) {
      Object.keys(info.readings || {}).sort().forEach(function (r) { if (r !== "state") names.push(r); });
    }
    if (selected && names.indexOf(selected) < 0) names.push(selected);
    return names.map(function (r) {
      var cur = info && info.readings ? info.readings[r] : "";
      return '<option value="' + attr(r) + '"' + (r === (selected || "state") ? " selected" : "") + ">" + esc(r) + (cur ? " (" + esc(String(cur).slice(0, 30)) + ")" : "") + "</option>";
    }).join("");
  }
  function valueSuggestions(dev, reading) {
    var info = devInfo(dev), list = [];
    if (info) {
      var cur = (info.readings || {})[reading || "state"];
      if (cur !== undefined) list.push(cur);
      if (!reading || reading === "state") info.sets.forEach(function (s) { if (!s.options || s.options === "noArg") list.push(s.cmd); });
    }
    return list.filter(function (v, i) { return list.indexOf(v) === i; }).slice(0, 30)
      .map(function (v) { return '<option value="' + attr(v) + '">'; }).join("");
  }

  /* ----------------------------------------------------- condition model */

  function isGroup(n) { return n && (n.t === "and" || n.t === "or"); }
  function nodeAt(tree, path) {
    var node = tree;
    for (var i = 0; i < path.length; i++) node = node.items[path[i]];
    return node;
  }
  function timeLabel(tm) {
    if (!tm) return "?";
    if (tm.k === "clock") return tm.v;
    if (tm.k === "sun") {
      var off = Math.round((tm.offset || 0) / 60);
      return t(tm.event) + (off ? (off > 0 ? " +" : " ") + off + " " + t("mins") : "");
    }
    if (tm.k === "reading") return devLabel(tm.dev) + ":" + tm.reading;
    return tm.v || "?";
  }
  function daysLabel(days) {
    if (!days) return "";
    var parts = String(days).split(/[\s,]+/).filter(Boolean), out = [];
    parts.forEach(function (p) {
      if (/^\d+$/.test(p)) {
        p.split("").forEach(function (c) {
          var n = parseInt(c, 10);
          out.push(n < 7 ? DAYNAMES[S.lang][n] : n === 7 ? t("weekend") : t("workday"));
        });
      } else out.push(p);
    });
    return out.join(", ");
  }
  function valueLabel(v) {
    if (!v) return "?";
    if (v.k === "text") return "„" + v.v + "“";
    if (v.k === "reading") return devLabel(v.dev) + (v.reading ? ":" + v.reading : "") + calcLabel(v.calc);
    return v.v;
  }
  var CALC_SIGNS = { "+": "+", "-": "−", "*": "×", "/": "÷" };
  function calcLabel(c) {
    return c && c.op && c.v !== undefined && c.v !== "" ? " " + (CALC_SIGNS[c.op] || c.op) + " " + c.v : "";
  }
  function valueRef(v) {
    if (!v || v.k !== "reading") return null;
    var c = v.calc && v.calc.op && v.calc.v !== "" ? v.calc.op + v.calc.v : "";
    return "[" + (v.check ? "?" : "") + v.dev + (v.reading ? ":" + v.reading : "") + "]" + c;
  }
  function durationLabel(text) {
    text = String(text || "").trim();
    if (!text || text === "0") return t("noWait");
    if (/^\d+$/.test(text)) {
      var s = parseInt(text, 10);
      if (s % 3600 === 0) return s / 3600 + " " + t("hrs");
      if (s % 60 === 0) return s / 60 + " " + t("mins");
      return s + " " + t("sec");
    }
    var m = text.match(/^\[\??([^:\]]+):([^\]:]+)\]$/);
    if (m) return devLabel(m[1]) === t("computed") ? m[2].replace(/_s$/, "") : devLabel(m[1]) + ":" + m[2];
    return text;
  }

  /* -------------------------------------------------------- leaf editing */

  function newLeaf(kind) {
    switch (kind) {
      case "cmp": return { t: "cmp", check: false, dev: "", reading: "", fmt: "", op: "eq", value: { k: "text", v: "on" } };
      case "change": return { t: "change", check: false, dev: "", reading: "", fmt: "" };
      case "event": return { t: "event", check: false, dev: "", regex: "on" };
      case "time": return { t: "time", at: { k: "clock", v: "07:00" } };
      case "range": return { t: "range", from: { k: "clock", v: "08:00" }, to: { k: "clock", v: "22:00" }, check: true };
      case "every": return { t: "every", every: { k: "clock", v: "00:15" } };
      default: return { t: "code", text: "1" };
    }
  }

  function timeEditor(key, tm) {
    tm = tm || { k: "clock", v: "07:00" };
    var kind = tm.k === "sun" ? tm.event : tm.k;
    return '<div class="rg-flex" data-time="' + key + '"><select data-tk>' +
      ["clock", "sunrise", "sunset", "reading"].map(function (k) {
        return '<option value="' + k + '"' + (k === kind ? " selected" : "") + ">" + esc(t(k === "reading" ? "fromReading" : k)) + "</option>";
      }).join("") + '</select><input class="rg-input" data-tv style="width:140px" value="' +
      attr(tm.k === "clock" ? tm.v : tm.k === "sun" ? Math.round((tm.offset || 0) / 60) : tm.k === "reading" ? tm.dev + ":" + tm.reading : tm.v || "") +
      '" placeholder="' + attr(tm.k === "sun" ? t("offset") : "07:00") + '"></div>';
  }
  function readTime($root, key) {
    var $b = $root.find('[data-time="' + key + '"]'), k = $b.find("[data-tk]").val(), v = $.trim($b.find("[data-tv]").val());
    if (k === "clock") return { k: "clock", v: v || "00:00" };
    if (k === "reading") { var p = v.split(":"); return { k: "reading", dev: p[0] || "", reading: p[1] || "state" }; }
    var off = parseInt(v, 10) || 0;
    return { k: "sun", event: k, offset: off * 60, raw: "{" + k + "(" + (off ? off * 60 : "") + ")}" };
  }
  function daysEditor(days) {
    var set = String(days || "").replace(/[^0-9]/g, "");
    var opts = [1, 2, 3, 4, 5, 6, 0, 7, 8];
    return '<div class="rg-chips" data-days>' + opts.map(function (n) {
      var label = n < 7 ? DAYNAMES[S.lang][n] : n === 7 ? t("weekend") : t("workday");
      return '<span class="rg-chip' + (set.indexOf(String(n)) >= 0 ? " on" : "") + '" data-day="' + n + '">' + esc(label) + "</span>";
    }).join("") + "</div>";
  }
  function readDays($root) {
    var out = "";
    $root.find("[data-day].on").each(function () { out += $(this).data("day"); });
    return out;
  }

  function editLeaf(leaf, onDone, isNew) {
    withCatalog(function () {
      var kinds = ["cmp", "change", "event", "time", "range", "every", "code"];
      var body = "<label>" + esc(t("condKind")) + '</label><select data-kind>' + kinds.map(function (k) {
        return '<option value="' + k + '"' + (k === leaf.t ? " selected" : "") + ">" + esc(t("k_" + k)) + "</option>";
      }).join("") + (leaf.t === "agg" || leaf.t === "anyevent" ? '<option value="' + leaf.t + '" selected>' + esc(t("k_agg")) + "</option>" : "") +
        '</select><div data-form></div><label class="chk"><input type="checkbox" data-not' + (leaf.not ? " checked" : "") + "> " + esc(t("not")) + "</label>";
      var $m = modal(t("addCond"), body, function ($b) {
        var kind = $b.find("[data-kind]").val(), out = { t: kind };
        if (kind === "cmp" || kind === "change" || kind === "event") {
          out.dev = $b.find("[data-dev]").attr("data-value") || "";
          out.check = !$b.find("[data-trigger]").is(":checked");
          if (kind !== "event") { out.reading = $b.find("[data-reading]").val() || ""; if (out.reading === "state") out.reading = ""; out.fmt = leaf.fmt || ""; }
          if (kind === "cmp") {
            out.op = $b.find("[data-op]").val();
            var raw = $b.find("[data-value]").val();
            var isNum = /^-?\d+(\.\d+)?$/.test(raw) && ["==", "!=", "<", ">", "<=", ">="].indexOf(out.op) >= 0;
            var refm = raw.match(/^\[(\??)([^:\]]+)(?::([^:\]]+))?\]$/);
            out.value = refm ? { k: "reading", dev: refm[2], reading: refm[3] || "", fmt: "", check: refm[1] === "?" } : isNum ? { k: "number", v: raw } : { k: "text", v: raw };
            if (isNum && ["eq", "ne"].indexOf(out.op) >= 0) out.value = { k: "text", v: raw };
          }
          if (kind === "event") out.regex = $b.find("[data-value]").val();
          if (!out.dev) { toast(t("needDevice")); return false; }
        } else if (kind === "time") {
          out.at = readTime($b, "at"); out.check = !$b.find("[data-trigger]").is(":checked");
        } else if (kind === "range") {
          out.from = readTime($b, "from"); out.to = readTime($b, "to"); out.check = !$b.find("[data-trigger]").is(":checked");
          var ev = $.trim($b.find("[data-every]").val() || "");
          if (ev) out.every = { k: "clock", v: ev };
        } else if (kind === "every") {
          out.every = { k: "clock", v: $.trim($b.find("[data-every]").val() || "00:15") };
        } else if (kind === "agg" || kind === "anyevent") {
          out = leaf;
        } else {
          out.text = $b.find("[data-code]").val();
        }
        if (["time", "range", "every"].indexOf(kind) >= 0) { var d = readDays($b); if (d) out.days = d; }
        if (!out.check) delete out.check;
        if (["cmp", "change", "event"].indexOf(kind) >= 0) out.check = !$b.find("[data-trigger]").is(":checked");
        if ($b.find("[data-not]").is(":checked")) out.not = true;
        onDone(out);
      });
      function form() {
        var kind = $m.find("[data-kind]").val(), l = kind === leaf.t ? leaf : newLeaf(kind), h = "";
        var trig = '<label class="chk"><input type="checkbox" data-trigger' + (l.check ? "" : " checked") + "> " + esc(t("trigger")) + "</label>";
        if (kind === "cmp" || kind === "change" || kind === "event") {
          h += "<label>" + esc(t("device")) + '</label><span class="rg-tok ' + (l.dev ? "dev" : "miss") + '" data-dev data-value="' + attr(l.dev) + '">' + esc(l.dev ? devLabel(l.dev) + " (" + l.dev + ")" : t("chooseDevice")) + "</span>";
          if (kind !== "event") h += "<label>" + esc(t("reading")) + '</label><select data-reading>' + readingOptions(l.dev, l.reading || "state") + "</select>";
          if (kind === "cmp") {
            h += "<label>" + esc(t("value")) + '</label><div class="rg-flex"><select data-op style="width:auto">' + Object.keys(OPS[S.lang]).map(function (o) {
              return '<option value="' + attr(o) + '"' + (o === l.op ? " selected" : "") + ">" + esc(OPS[S.lang][o] + " (" + o + ")") + "</option>";
            }).join("") + '</select><input class="rg-input" data-value list="rgSugg" style="flex:1" value="' + attr(l.value ? (l.value.k === "reading" ? "[" + (l.value.check ? "?" : "") + l.value.dev + (l.value.reading ? ":" + l.value.reading : "") + "]" : l.value.v) : "") + '"></div><datalist id="rgSugg">' + valueSuggestions(l.dev, l.reading) + "</datalist>";
          }
          if (kind === "event") h += "<label>" + esc(t("value")) + ' (regex)</label><input class="rg-input" data-value value="' + attr(l.regex) + '">';
          h += trig;
        } else if (kind === "time") {
          h += "<label>" + esc(t("clock")) + "</label>" + timeEditor("at", l.at) + "<label>" + esc(t("days")) + "</label>" + daysEditor(l.days) + trig;
        } else if (kind === "range") {
          h += "<label>" + esc(t("from")) + "</label>" + timeEditor("from", l.from) + "<label>" + esc(t("to")) + "</label>" + timeEditor("to", l.to) +
            "<label>" + esc(t("every")) + ' (HH:MM, optional)</label><input class="rg-input" data-every value="' + attr(l.every ? l.every.v || "" : "") + '">' +
            "<label>" + esc(t("days")) + "</label>" + daysEditor(l.days) + trig;
        } else if (kind === "every") {
          h += "<label>" + esc(t("every")) + ' (HH:MM)</label><input class="rg-input" data-every value="' + attr(l.every ? l.every.v : "00:15") + '">' +
            "<label>" + esc(t("days")) + "</label>" + daysEditor(l.days);
        } else if (kind === "agg" || kind === "anyevent") {
          h += '<p class="rg-mu">' + esc(t("codeHelp")) + "</p>";
        } else {
          h += "<label>" + esc(t("k_code")) + '</label><textarea data-code>' + esc(l.text || "") + "</textarea>";
        }
        $m.find("[data-form]").html(h);
      }
      $m.on("change", "[data-kind]", form);
      $m.on("click", "[data-day]", function () { $(this).toggleClass("on"); });
      $m.on("change", "[data-tk]", function () {
        var k = $(this).val(), $v = $(this).siblings("[data-tv]");
        $v.attr("placeholder", k === "clock" ? "07:00" : k === "reading" ? "device:reading" : t("offset"));
        if (k === "clock") $v.val("07:00"); else if (k === "reading") $v.val(""); else $v.val("0");
      });
      $m.on("click", "[data-dev]", function () {
        var $tok = $(this);
        pickDevice(function (name) {
          $tok.attr("data-value", name).removeClass("miss").addClass("dev").text(devLabel(name) + " (" + name + ")");
          $m.find("[data-reading]").html(readingOptions(name, "state"));
          $m.find("#rgSugg").html(valueSuggestions(name, "state"));
        }, { self: true });
      });
      $m.on("change", "[data-reading]", function () {
        $m.find("#rgSugg").html(valueSuggestions($m.find("[data-dev]").attr("data-value"), $(this).val()));
      });
      form();
      if (["cmp", "change", "event"].indexOf(leaf.t) >= 0 && !leaf.dev) $m.find("[data-dev]").trigger("click");
    });
  }


  /* ------------------------------------------------------ command editing */

  /* -------------------------------------------------------------- loading */

  // fhempy builds the overview in the background: "pending" (or an empty
  // answer, FHEM stopped waiting for the get) means it isn't finished yet,
  // the get waits for it a moment, so asking again right away gets it as
  // soon as it is there. Meanwhile the page keeps its loading state, an
  // empty answer is never shown as "no rules yet".
  var overviewLoad = null;
  function loadOverview(cb) {
    if (overviewLoad) { if (cb) overviewLoad.push(cb); return; }
    overviewLoad = cb ? [cb] : [];
    var tries = 0, started = Date.now();
    (function ask() {
      cmd("get " + S.device + " overview", function (r) {
        var data = null;
        try { data = JSON.parse(r); } catch (e) { data = null; }
        var waiting = !data || data.pending || (data.error && data.retry);
        if (waiting && Date.now() - started < 300000) {
          tries++;
          setTimeout(ask, tries < 3 ? 100 : 1000);
          return;
        }
        var cbs = overviewLoad;
        overviewLoad = null;
        if (!data || data.pending || data.error) {
          var msg = data && data.error ? data.error : t("loadFailed");
          $("#fhempyRegeln").html('<div class="rg"><div class="rg-hint err">' + esc(msg || String(r || "")) + "</div></div>");
          return;
        }
        S.overview = data;
        S.lang = data.lang || "DE";
        cbs.forEach(function (f) { f(); });
      });
    })();
  }

  /* ================================================================ STUDIO
     Full page editor: building blocks on the left (drag or tap), the
     automation in the middle as WHEN / ONLY IF / THEN, settings of the
     selected block on the right. Phones get the blocks and the settings as
     bottom sheets. The model stays the DOIF model of parser.py: triggers
     are leaves without "?", conditions leaves with "?", steps are command
     blocks with their wait. */

  var T2 = {
    DE: {
      st_blocks: "Bausteine", st_devices: "Geräte", st_search: "Suchen, Enter fügt hinzu",
      loadingDevices: "Geräte werden geladen …", noMatch: "Kein Gerät passt zur Suche", noDevices: "Keine Geräte gefunden",
      g_when: "Auslöser", g_only: "Bedingungen", g_then: "Aktionen", g_flow: "Ablauf",
      z_when: "WENN", z_whenSub: "das startet die Automation", z_elseif: "SONST WENN", z_only: "UND NUR WENN",
      ways_: "wenn eine dieser Möglichkeiten zutrifft", allCases: "gilt für alle Möglichkeiten", editLogic: "Experten-Ansicht", overview_: "Einfache Ansicht",
      wayNew: "Weitere Möglichkeit (oder)", wayAdd: "Zu dieser Möglichkeit hinzufügen", wayDel: "Diese Möglichkeit entfernen", allAdd: "Bedingung für alle Möglichkeiten",
      wk_time: "Uhrzeit", wk_sun: "Sonnenauf-/untergang", wk_cmp: "Gerät meldet / hat Wert", wk_range: "Nur zwischen Uhrzeiten",
      s_when: "wenn", s_soon: "sobald", s_each: "jeweils nur wenn",
      z_onlySub: "wird dann geprüft", z_then: "DANN", z_else: "SONST", z_elseSub: "wenn keiner der Fälle davor zutrifft",
      emptyThen: "Nichts tun ()", emptyThenElse: "ist gültig: DOIF merkt sich nur, dass keiner der Fälle davor zutrifft. So führt der Fall davor beim nächsten Mal wieder aus.", emptyThenCase: "ist gültig: DOIF merkt sich nur, dass dieser Fall zutrifft, und führt keinen Befehl aus.",
      drop_when: "Auslöser hierher ziehen oder tippen", drop_only: "Bedingung (optional)", drop_then: "Aktion hierher ziehen oder tippen",
      tap_when: "Auslöser hinzufügen", tap_only: "Bedingung hinzufügen (optional)", tap_then: "Aktion hinzufügen", missing1: "Noch 1 Angabe fehlt",
      pal_cmp: "Gerät meldet", pal_change: "Gerät ändert sich", pal_time: "Uhrzeit", pal_sun: "Sonnenauf-/untergang",
      pal_range: "Zeitraum", pal_every: "Regelmäßig", pal_event: "Ereignis-Text", pal_ccmp: "Gerät hat Wert",
      pal_crange: "Nur zwischen Uhrzeiten", pal_presence: "Anwesenheit", pal_code: "Perl-Ausdruck",
      pal_set: "Gerät schalten", pal_wait: "Warten", pal_notify: "Nachricht senden", pal_setreading: "Reading setzen",
      pal_fhem: "FHEM-Befehl", pal_perl: "Perl-Code", pal_case: "Weiterer Fall", pal_else: "Sonst-Fall",
      oppositeBtn: "Sonst: {a}", oppositeHelp: "Fügt einen Sonst-Fall hinzu, der das Gegenteil schaltet, wenn die Bedingung nicht mehr zutrifft",
      pald_cmp: "Bewegung, Tür, Taster …", pald_change: "jede Änderung", pald_time: "z. B. 07:00 an Werktagen",
      pald_sun: "mit Versatz", pald_range: "Start und Ende", pald_every: "alle 15 Minuten", pald_event: "für Profis",
      pald_ccmp: "dunkel, warm, an …", pald_crange: "z. B. 22–6 Uhr", pald_presence: "jemand da / alle weg",
      pald_code: "für Profis", pald_set: "Licht, Steckdose, Rollladen …", pald_wait: "Verzögerung, Nachlauf",
      pal_afterrun: "Nachlauf", pald_afterrun: "ein, aus nach einer Zeit ohne neues Auslösen", afterrunTag: "Nachlauf", s_afterIdle: "nach {t} ohne neues Auslösen",
      afterrunInfo: "Jedes neue Auslösen startet die Wartezeit neu. Erst wenn so lange nichts mehr kommt, geht es weiter.",
      pald_notify: "Push, Telegram …", pald_setreading: "Wert merken", pald_fhem: "beliebiger Befehl", pald_perl: "für Profis",
      pald_case: "sonst wenn …", pald_else: "wenn nichts davon zutrifft",
      trigOn: "Startet die Automation", trigOnSub: "Aus: wird nur geprüft, wenn etwas anderes startet",
      negate: "Umkehren (nicht)", dup: "Duplizieren", remove: "Entfernen", done: "Fertig", showAll: "Alle Geräte",
      suitable: "Passende Geräte", choose: "Wählen", change_: "Ändern", what: "Was", compare: "Vergleich", valueQ: "Wert",
      cmdQ: "Befehl", argQ: "Wert", msgTo: "Senden mit", msgText: "Text", insertValue: "Wert einfügen",
      waitFor: "Warten für", custom: "Eigener Wert", every_: "Intervall", offsetMin: "Versatz in Minuten",
      sunrise_: "Sonnenaufgang", sunset_: "Sonnenuntergang", clock_: "Uhrzeit", fromDev: "Aus Gerät",
      whenFrom: "Von", whenTo: "Bis", anyDay: "Jeden Tag", missing: "Noch {n} Angaben fehlen", next: "Weiter",
      allSet: "Alles ausgefüllt", inWords: "In Worten", test: "Testen", settings: "Einstellungen", code_: "Code",
      versions_: "Versionen", nothingSel: "Tippe einen Baustein an, um ihn einzustellen.", undo: "Rückgängig", redo: "Wiederholen",
      unsaved: "Nicht gespeichert", keys: "Tastatur: Strg+S speichern · Strg+Z rückgängig · Entf entfernen · Strg+D duplizieren · / suchen",
      case_: "Fall {n}", caseName: "Name des Falls (optional)", caseOpts: "Optionen dieses Falls", moveUp: "Nach oben",
      moveDown: "Nach unten", logicTree: "Klammern und verschachtelte Logik", simpleView: "Einfache Ansicht",
      treeHint: "Diese Bedingung ist verschachtelt und wird als Logik-Baum gezeigt.", addLeaf: "Bedingung", addGroup2: "Gruppe",
      startedBy: "Startet bei", checkedOnly: "geprüft", trueNow: "trifft gerade zu", falseNow: "trifft gerade nicht zu",
      runCase: "Diesen Fall jetzt ausführen", quick: "Schnellstart", quickSub: "Wähle ein Rezept, fhempy fragt nur noch nach den Geräten.",
      suggestions: "Vorschläge aus deinem Alltag", accept: "Übernehmen", reject: "Nein danke", habitModel: "Dieser Vorschlag entscheidet mit vielen Werten in habits und kann nur so übernommen werden", allAuto: "Deine Automations",
      f_all: "Alle", f_on: "Aktiv", f_off: "Aus", f_paused: "Pausiert", f_hint: "Mit Hinweisen", findAuto: "Name oder geschaltetes Gerät", byRoom: "Nach Raum", byDevice: "Nach Gerät", switches_: "Schaltet „{q}“", otherHits: "Weitere Treffer", switchesNone: "Schaltet kein Gerät", noHit: "Keine Automation gefunden", newAuto: "Neue Automation",
      r_empty: "Leer beginnen", r_emptyD: "Alles selbst zusammenstellen",
      tplSave: "Als eigene Vorlage speichern", tplSaveD: "Die Automation erscheint unter Schnellstart, beim Anlegen fragt fhempy nach den Geräten.", tplTitle: "Name der Vorlage", tplDesc: "Beschreibung (optional)",
      tplSaved: "Vorlage gespeichert", tplOwn: "Eigene Vorlage", tplDelQ: "Vorlage „{t}“ löschen? Automations, die damit angelegt wurden, bleiben.", tplCode: "Geräte in Code-Teilen bleiben in der Vorlage gleich.",
      r_motion: "Licht bei Bewegung", r_motionD: "Bewegung → Licht an, nach 3 Min. ohne Bewegung aus",
      r_schedule: "Zeitplan", r_scheduleD: "Werktags um 7:00 an, um 22:00 aus",
      r_window: "Fenster offen → Heizung", r_windowD: "Fenster 1 Min. offen → Thermostat runter, zu → wieder hoch",
      r_appliance: "Gerät fertig", r_applianceD: "Leistung 3 Min. unter 5 W → Nachricht",
      r_leave: "Alle weg", r_leaveD: "Niemand zu Hause → Licht aus",
      r_door: "Tür-Benachrichtigung", r_doorD: "Tür geht auf → Nachricht",
      r_dusk: "Abends Licht an", r_duskD: "Bei Sonnenuntergang an, um 23:00 aus",
      slot_motion: "Bewegungsmelder", slot_light: "Licht", slot_switch: "Gerät", slot_contact: "Fenster- oder Türkontakt",
      slot_thermostat: "Thermostat", slot_power: "Gerät mit Leistungsmessung", slot_presence: "Anwesenheit (RESIDENTS/ROOMMATE)",
      slot_notify: "Benachrichtigung", slot_any: "Gerät",
      msgDone: "fertig", msgDoor: "wurde geöffnet", room_: "Raum", alias_: "Name", fhemName: "Name in FHEM",
      v_on: "an", v_off: "aus", v_open: "offen", v_closed: "geschlossen", v_motion: "Bewegung", v_nomotion: "keine Bewegung",
      v_present: "anwesend", v_absent: "abwesend", v_home: "zu Hause", v_gone: "verreist", v_asleep: "schläft",
      v_pressed: "gedrückt", v_tilted: "gekippt", v_locked: "abgeschlossen", v_unlocked: "aufgeschlossen",
      c_on: "einschalten", c_off: "ausschalten", c_toggle: "umschalten", c_up: "hochfahren", c_down: "runterfahren",
      c_open: "öffnen", c_close: "schließen", c_stop: "stoppen", c_pct: "auf {v} %", c_dim: "auf {v} % dimmen",
      c_brightness: "Helligkeit {v}", c_desiredtemp: "auf {v} °C", c_position: "auf Position {v}",
      s_changes: "ändert sich", s_reports: "meldet", s_at: "um", s_sunAt: "bei", s_between: "zwischen", s_and: "und",
      s_every: "alle", s_then: "dann", s_if: "Wenn", s_onlyIf: "nur wenn", s_after: "nach", s_else: "Sonst", s_or: "oder",
      s_msg: "Nachricht", s_set: "setze", s_code: "Code", s_nothing: "nichts", s_wait: "{t} warten", s_any: "irgendein Ereignis",
      noWaitLabel: "sofort", thenDirect: "danach direkt", minShort: "Min.", secShort: "Sek.", hShort: "Std.",
      perlBlocks: "Perl-Modus: jeder Block ist ein eigener Ablauf.", codeOnly: "{t} wird als Code bearbeitet.",
      proOn: "Code", proOff: "Visuell", proHelp: "Profi-Modus: die Regel als Code bearbeiten, mit Vorschlägen und Prüfung",
      proIntro: "Profi-Modus: Strg+Leertaste schlägt Geräte, Readings und Befehle vor, FHEM prüft beim Tippen. Mit „Visuell“ geht es zurück zur Ansicht.",
      editCode: "Bearbeiten", liveCode: "So steht es in FHEM", phoneAdd: "Hinzufügen", whatNow: "Jetzt",
      saveFirst: "Erst speichern, dann ausführen.", deleted: "Gelöscht",
      wholeRoom: "Ganzer Raum", wholeRoomD: "zählt auch neue Geräte im Raum", roomWhat: "{r}: worauf soll die Regel achten?",
      rk_open: "ein Fenster oder eine Tür ist offen", rk_motion: "Bewegung erkannt", rk_light: "ein Licht ist an", rk_temperature: "Temperatur", rk_humidity: "Luftfeuchte",
      rkn_open: "offene Fenster/Türen", rkn_motion: "Bewegungsmelder mit Bewegung", rkn_light: "Lichter an",
      rf_min: "niedrigste", rf_max: "höchste", rf_avg: "Durchschnitt", roomDevices: "{n} Geräte im Raum zählen", roomDevice1: "1 Gerät im Raum zählt", roomNone: "Keine passenden Geräte im Raum"
    },
    EN: {
      st_blocks: "Blocks", st_devices: "Devices", st_search: "Search, Enter adds",
      loadingDevices: "Loading devices …", noMatch: "No device matches the search", noDevices: "No devices found",
      g_when: "Triggers", g_only: "Conditions", g_then: "Actions", g_flow: "Flow",
      z_when: "WHEN", z_whenSub: "this starts the automation", z_elseif: "ELSE IF", z_only: "AND ONLY IF",
      ways_: "when one of these options applies", allCases: "applies to all options", editLogic: "Expert view", overview_: "Simple view",
      wayNew: "Another option (or)", wayAdd: "Add to this option", wayDel: "Remove this option", allAdd: "Condition for all options",
      wk_time: "Time", wk_sun: "Sunrise / sunset", wk_cmp: "Device reports / has value", wk_range: "Only between times",
      s_when: "if", s_soon: "as soon as", s_each: "in each case only if",
      z_onlySub: "is checked then", z_then: "THEN", z_else: "ELSE", z_elseSub: "if none of the cases before applies",
      emptyThen: "Do nothing ()", emptyThenElse: "is valid: DOIF only remembers that none of the cases before applies. So the case before runs again next time.", emptyThenCase: "is valid: DOIF only remembers that this case applies and runs no command.",
      drop_when: "Drag a trigger here or tap", drop_only: "Condition (optional)", drop_then: "Drag an action here or tap",
      tap_when: "Add trigger", tap_only: "Add condition (optional)", tap_then: "Add action", missing1: "1 detail missing",
      pal_cmp: "Device reports", pal_change: "Device changes", pal_time: "Time", pal_sun: "Sunrise/sunset",
      pal_range: "Period", pal_every: "Regularly", pal_event: "Event text", pal_ccmp: "Device has value",
      pal_crange: "Only between times", pal_presence: "Presence", pal_code: "Perl expression",
      pal_set: "Switch device", pal_wait: "Wait", pal_notify: "Send message", pal_setreading: "Set reading",
      pal_fhem: "FHEM command", pal_perl: "Perl code", pal_case: "Another case", pal_else: "Else case",
      oppositeBtn: "Else: {a}", oppositeHelp: "Adds an else case which switches the opposite when the condition no longer applies",
      pald_cmp: "motion, door, button …", pald_change: "any change", pald_time: "e.g. 07:00 on workdays",
      pald_sun: "with offset", pald_range: "start and end", pald_every: "every 15 minutes", pald_event: "for pros",
      pald_ccmp: "dark, warm, on …", pald_crange: "e.g. 10 pm–6 am", pald_presence: "someone home / all away",
      pald_code: "for pros", pald_set: "light, plug, blind …", pald_wait: "delay, run-on",
      pal_afterrun: "Run-on", pald_afterrun: "on, off after a time without new trigger", afterrunTag: "run-on", s_afterIdle: "after {t} without new trigger",
      afterrunInfo: "Every new trigger restarts the waiting time. Only when nothing comes for that long, it goes on.",
      pald_notify: "push, Telegram …", pald_setreading: "remember a value", pald_fhem: "any command", pald_perl: "for pros",
      pald_case: "else if …", pald_else: "if nothing of it applies",
      trigOn: "Starts the automation", trigOnSub: "Off: only checked when something else starts it",
      negate: "Invert (not)", dup: "Duplicate", remove: "Remove", done: "Done", showAll: "All devices",
      suitable: "Matching devices", choose: "Choose", change_: "Change", what: "What", compare: "Comparison", valueQ: "Value",
      cmdQ: "Command", argQ: "Value", msgTo: "Send with", msgText: "Text", insertValue: "Insert value",
      waitFor: "Wait for", custom: "Own value", every_: "Interval", offsetMin: "Offset in minutes",
      sunrise_: "Sunrise", sunset_: "Sunset", clock_: "Time", fromDev: "From device",
      whenFrom: "From", whenTo: "To", anyDay: "Every day", missing: "{n} details missing", next: "Next",
      allSet: "All filled in", inWords: "In words", test: "Test", settings: "Settings", code_: "Code",
      versions_: "Versions", nothingSel: "Tap a block to set it up.", undo: "Undo", redo: "Redo",
      unsaved: "Not saved", keys: "Keyboard: Ctrl+S save · Ctrl+Z undo · Del remove · Ctrl+D duplicate · / search",
      case_: "Case {n}", caseName: "Name of the case (optional)", caseOpts: "Options of this case", moveUp: "Move up",
      moveDown: "Move down", logicTree: "Brackets and nested logic", simpleView: "Simple view",
      treeHint: "This condition is nested and shown as logic tree.", addLeaf: "Condition", addGroup2: "Group",
      startedBy: "Starts on", checkedOnly: "checked", trueNow: "true right now", falseNow: "not true right now",
      runCase: "Run this case now", quick: "Quick start", quickSub: "Pick a recipe, fhempy only asks for the devices.",
      suggestions: "Suggestions from your daily routine", accept: "Accept", reject: "No thanks", habitModel: "This suggestion decides with many values in habits and can only be accepted as it is", allAuto: "Your automations",
      f_all: "All", f_on: "Active", f_off: "Off", f_paused: "Paused", f_hint: "With hints", findAuto: "Name or switched device", byRoom: "By room", byDevice: "By device", switches_: "Switches “{q}”", otherHits: "Other matches", switchesNone: "Switches no device", noHit: "No automation found", newAuto: "New automation",
      r_empty: "Start empty", r_emptyD: "Put it together yourself",
      tplSave: "Save as own template", tplSaveD: "The automation appears under quick start, fhempy asks for the devices when you use it.", tplTitle: "Template name", tplDesc: "Description (optional)",
      tplSaved: "Template saved", tplOwn: "Own template", tplDelQ: "Delete template “{t}”? Automations created with it stay.", tplCode: "Devices in code parts stay the same in the template.",
      r_motion: "Light on motion", r_motionD: "Motion → light on, off after 3 min without motion",
      r_schedule: "Schedule", r_scheduleD: "On at 7:00 on workdays, off at 22:00",
      r_window: "Window open → heating", r_windowD: "Window open for 1 min → thermostat down, closed → up again",
      r_appliance: "Appliance done", r_applianceD: "Power below 5 W for 3 min → message",
      r_leave: "Everybody left", r_leaveD: "Nobody home → lights off",
      r_door: "Door notification", r_doorD: "Door opens → message",
      r_dusk: "Lights on at dusk", r_duskD: "On at sunset, off at 23:00",
      slot_motion: "Motion sensor", slot_light: "Light", slot_switch: "Device", slot_contact: "Window or door contact",
      slot_thermostat: "Thermostat", slot_power: "Device with power metering", slot_presence: "Presence (RESIDENTS/ROOMMATE)",
      slot_notify: "Notification", slot_any: "Device",
      msgDone: "done", msgDoor: "was opened", room_: "Room", alias_: "Name", fhemName: "Name in FHEM",
      v_on: "on", v_off: "off", v_open: "open", v_closed: "closed", v_motion: "motion", v_nomotion: "no motion",
      v_present: "present", v_absent: "absent", v_home: "home", v_gone: "gone", v_asleep: "asleep",
      v_pressed: "pressed", v_tilted: "tilted", v_locked: "locked", v_unlocked: "unlocked",
      c_on: "switch on", c_off: "switch off", c_toggle: "toggle", c_up: "move up", c_down: "move down",
      c_open: "open", c_close: "close", c_stop: "stop", c_pct: "to {v} %", c_dim: "dim to {v} %",
      c_brightness: "brightness {v}", c_desiredtemp: "to {v} °C", c_position: "to position {v}",
      s_changes: "changes", s_reports: "reports", s_at: "at", s_sunAt: "at", s_between: "between", s_and: "and",
      s_every: "every", s_then: "then", s_if: "When", s_onlyIf: "only if", s_after: "after", s_else: "Else", s_or: "or",
      s_msg: "Message", s_set: "set", s_code: "Code", s_nothing: "nothing", s_wait: "wait {t}", s_any: "any event",
      noWaitLabel: "immediately", thenDirect: "then right away", minShort: "min", secShort: "s", hShort: "h",
      perlBlocks: "Perl mode: every block is a flow of its own.", codeOnly: "{t} is edited as code.",
      proOn: "Code", proOff: "Visual", proHelp: "Pro mode: edit the rule as code, with suggestions and checks",
      proIntro: "Pro mode: Ctrl+Space suggests devices, readings and commands, FHEM checks while you type. “Visual” goes back to the visual view.",
      editCode: "Edit", liveCode: "As it is in FHEM", phoneAdd: "Add", whatNow: "Now",
      saveFirst: "Save first, then run.", deleted: "Deleted",
      wholeRoom: "Whole room", wholeRoomD: "new devices in the room count too", roomWhat: "{r}: what should the rule watch?",
      rk_open: "a window or door is open", rk_motion: "motion detected", rk_light: "a light is on", rk_temperature: "temperature", rk_humidity: "humidity",
      rkn_open: "open windows/doors", rkn_motion: "motion sensors with motion", rkn_light: "lights on",
      rf_min: "lowest", rf_max: "highest", rf_avg: "average", roomDevices: "{n} devices of the room count", roomDevice1: "1 device of the room counts", roomNone: "No fitting devices in the room"
    }
  };
  Object.keys(T2).forEach(function (l) { Object.keys(T2[l]).forEach(function (k) { T[l][k] = T2[l][k]; }); });

  var SICONS = {
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    repeat: '<path d="M17 2l4 4-4 4"/><path d="M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4"/><path d="M21 13v2a3 3 0 0 1-3 3H3"/>',
    range: '<path d="M4 12h16M4 8v8M20 8v8"/>', msg: '<path d="M4 5h16v11H8l-4 4z"/>', home: '<path d="M3 11l9-7 9 7v9H3z"/><path d="M9 20v-6h6v6"/>',
    filter: '<path d="M4 5h16l-6 8v6l-4-2v-4z"/>', zap: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>', flow: '<path d="M6 3v12M18 9v12"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="6" r="3"/><path d="M6 15a9 9 0 0 0 9-9"/>',
    grip: '<circle cx="9" cy="6" r="1"/><circle cx="15" cy="6" r="1"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="9" cy="18" r="1"/><circle cx="15" cy="18" r="1"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
    undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>', redo: '<path d="m15 14 5-5-5-5"/><path d="M20 9H9a5 5 0 0 0 0 10h3"/>',
    more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>', wand: '<path d="M15 4V2M15 16v-2M8 9h2M20 9h2M17.8 11.8 19 13M17.8 6.2 19 5M3 21l9-9M12.2 6.2 11 5"/>',
    person: '<circle cx="12" cy="7" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>', tv: '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 21h8"/>',
    door: '<path d="M6 21V3h12v18M3 21h18M14 12v.5"/>', bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10 21h4"/>'
  };
  Object.keys(SICONS).forEach(function (k) { ICONS[k] = SICONS[k]; });

  /* --------------------------------------------------------- model helpers */

  var LEAF_DEV = ["cmp", "change", "event"];
  var NOTIFY_TYPES = ["TelegramBot", "Pushover", "Pushbullet", "Signalbot", "Jabber", "Matrix", "Gotify", "msgConfig", "PushNotifier", "Pushsafer"];
  var PRESENCE_TYPES = ["RESIDENTS", "ROOMMATE", "GUEST", "PRESENCE"];

  function isTrigLeaf(l) {
    if (!l) return false;
    if (l.t === "code") return /\[(?!\?)/.test(l.text || "");
    if (l.t === "anyevent") return true;
    return !l.check;
  }
  // WHEN / ONLY IF view of a condition, ok false if it is nested deeper
  function splitCond(cond) {
    var r = { ok: true, when: [], wj: "or", only: [], oj: "and" };
    if (!cond) return r;
    if (!isGroup(cond)) { (isTrigLeaf(cond) ? r.when : r.only).push(cond); return r; }
    if (cond.not) return { ok: false };
    if (cond.t === "or") {
      if (cond.items.some(isGroup)) return { ok: false };
      var trig = cond.items.filter(isTrigLeaf);
      if (trig.length === cond.items.length) { r.when = cond.items.slice(); return r; }
      if (!trig.length) { r.only = cond.items.slice(); r.oj = "or"; return r; }
      return { ok: false };
    }
    var gw = [], go = [];
    cond.items.forEach(function (item) {
      if (!r.ok) return;
      if (isGroup(item)) {
        if (item.not || item.t !== "or" || item.items.some(isGroup)) { r.ok = false; return; }
        if (item.items.every(isTrigLeaf)) gw.push(item);
        else if (!item.items.some(isTrigLeaf)) go.push(item);
        else r.ok = false;
      } else (isTrigLeaf(item) ? r.when : r.only).push(item);
    });
    if (!r.ok || gw.length > 1 || go.length > 1) return { ok: false };
    r.wj = r.when.length > 1 ? "and" : "or";
    if (gw.length) { if (r.when.length) return { ok: false }; r.when = gw[0].items.slice(); r.wj = "or"; }
    if (go.length) { if (r.only.length) return { ok: false }; r.only = go[0].items.slice(); r.oj = "or"; }
    return r;
  }
  function joinCond(sp) {
    var parts = [], items = [];
    function grp(list, j) { return list.length === 1 ? list[0] : { t: j, items: list }; }
    if (sp.when.length) parts.push(grp(sp.when, sp.wj));
    if (sp.only.length) parts.push(grp(sp.only, sp.oj));
    if (!parts.length) return { t: "and", items: [] };
    if (parts.length === 1) return parts[0];
    parts.forEach(function (p) { if (isGroup(p) && p.t === "and" && !p.not) items = items.concat(p.items); else items.push(p); });
    return { t: "and", items: items };
  }
  function walkLeaves(tree, fn) {
    (function walk(n) {
      if (!n) return;
      if (isGroup(n)) { n.items.forEach(walk); return; }
      fn(n);
    })(tree);
  }
  function flatSteps(c) {
    var items = [];
    c.blocks.forEach(function (b, bi) {
      if (bi > 0 || (b.wait && String(b.wait) !== "0")) items.push({ type: "wait", bi: bi });
      b.cmds.forEach(function (cm, k) { items.push({ type: "cmd", bi: bi, k: k }); });
    });
    return items;
  }
  function insertCmd(c, pos, cmdv) {
    var items = flatSteps(c);
    if (!c.blocks.length) c.blocks.push({ cmds: [], wait: "" });
    if (pos >= items.length) { c.blocks[c.blocks.length - 1].cmds.push(cmdv); return; }
    var it = items[pos];
    if (it.type === "cmd") { c.blocks[it.bi].cmds.splice(it.k, 0, cmdv); return; }
    if (it.bi === 0) { c.blocks.unshift({ cmds: [cmdv], wait: "" }); return; }
    c.blocks[it.bi - 1].cmds.push(cmdv);
  }
  // returns the block index of the (new) wait
  function insertWait(c, pos, wait) {
    var items = flatSteps(c);
    if (!c.blocks.length) c.blocks.push({ cmds: [], wait: "" });
    if (pos >= items.length) {
      var last = c.blocks[c.blocks.length - 1];
      if (!last.cmds.length && (c.blocks.length > 1 || !last.wait)) { last.wait = wait; return c.blocks.length - 1; }
      c.blocks.push({ cmds: [], wait: wait });
      return c.blocks.length - 1;
    }
    var it = items[pos];
    if (it.type === "wait") return it.bi;
    if (it.k === 0) {
      if (it.bi === 0) { c.blocks[0].wait = wait; return 0; }
      return it.bi;
    }
    var rest = c.blocks[it.bi].cmds.splice(it.k);
    c.blocks.splice(it.bi + 1, 0, { cmds: rest, wait: wait });
    return it.bi + 1;
  }
  function removeWait(c, bi) {
    if (bi === 0) { c.blocks[0].wait = ""; return; }
    c.blocks[bi - 1].cmds = c.blocks[bi - 1].cmds.concat(c.blocks[bi].cmds);
    c.blocks.splice(bi, 1);
  }
  function hasCmd(c) { return c.blocks.some(function (b) { return b.cmds.length; }); }
  function cleanBlocks(m) {
    (m.cases || []).forEach(function (c) {
      c.blocks = c.blocks.filter(function (b, bi) { return bi === 0 || b.cmds.length; });
      if (!c.blocks.length) c.blocks.push({ cmds: [], wait: "" });
    });
  }
  function strip(m) {
    return JSON.stringify(m, function (k, v) { return k === "_live" ? undefined : v; });
  }

  /* ----------------------------------------------------- device knowledge */

  function devKind(name) {
    var d = devInfo(name);
    if (!d) return "";
    if (PRESENCE_TYPES.indexOf(d.type) >= 0) return "presence";
    if (isNotifier(d)) return "notify";
    return d.kind || "";
  }
  function isNotifier(d) {
    if (!d) return false;
    if (d.fhempytype === "push") return true;
    return NOTIFY_TYPES.indexOf(d.type) >= 0;
  }
  function hasSet(d, name) { return !!(d && d.sets || []).filter(function (s) { return s.cmd === name; }).length; }
  function powerReading(d) {
    var keys = Object.keys((d && d.readings) || {});
    for (var i = 0; i < keys.length; i++) if (/^(power|ENERGY_Power|currentPower|cur_power|active_power|power_W)$/i.test(keys[i])) return keys[i];
    return "";
  }
  function fitsSlot(d, slot) {
    if (!slot) return true;
    var kind = PRESENCE_TYPES.indexOf(d.type) >= 0 ? "presence" : isNotifier(d) ? "notify" : d.kind;
    if (slot === "power") return !!powerReading(d);
    if (slot === "light") return kind === "light" || kind === "dimmer";
    if (slot === "switch") return ["light", "dimmer", "switch", "fan", "blind"].indexOf(kind) >= 0;
    if (slot === "contact") return kind === "contact";
    return kind === slot;
  }
  var SENSOR_KINDS = ["contact", "motion", "temperature", "humidity", "presence"];
  function isActuator(name) {
    var k = devKind(name), d = devInfo(name);
    if (SENSOR_KINDS.indexOf(k) >= 0) return false;
    if (["light", "dimmer", "switch", "blind", "thermostat", "fan", "lock", "notify"].indexOf(k) >= 0) return true;
    return !!(d && d.sets && d.sets.length);
  }
  // values a reading had or can have, most likely first
  function knownValues(dev, reading) {
    var d = devInfo(dev), list = [], rec = (S.recent[dev] || {})[reading || "state"] || [];
    rec.forEach(function (v) { list.push(String(v)); });
    if (d) {
      var cur = (d.readings || {})[reading || "state"];
      if (cur !== undefined) list.push(String(cur));
      if (!reading || reading === "state") {
        var k = devKind(dev);
        if (k === "motion") list.push("motion", "nomotion", "on", "off");
        if (k === "contact") list.push("open", "closed", "tilted");
        if (k === "presence") list.push("home", "absent", "gone", "asleep");
        d.sets.forEach(function (s) { if (!s.options || s.options === "noArg") list.push(s.cmd); });
      }
    }
    return list.filter(function (v, i) { return v !== "" && list.indexOf(v) === i && v.length < 40; }).slice(0, 12);
  }
  function isNumberText(v) { return /^-?\d+(\.\d+)?$/.test(String(v).trim()); }
  function numericReading(dev, reading) {
    var d = devInfo(dev), v = d && d.readings ? d.readings[reading || "state"] : undefined;
    return v !== undefined && /^-?\d+(\.\d+)?(\s.*)?$/.test(String(v).trim());
  }
  function fetchRecent(dev, cb) {
    if (!dev || S.recent[dev] || dev === S.device) { if (cb) cb(); return; }
    S.recent[dev] = {};
    getJSON("readings " + dev, function (data) {
      S.recent[dev] = data.recent || {};
      if (cb) cb();
    });
  }
  // a block that fits a device dropped into a zone
  function smartLeaf(dev, check) {
    var d = devInfo(dev), k = devKind(dev), reading = "", op = "eq", value = "on";
    if (k === "motion") { var vals = knownValues(dev, ""); value = vals.indexOf("motion") >= 0 ? "motion" : "on"; }
    else if (k === "contact") value = "open";
    else if (k === "presence") { value = check ? "home" : "absent"; }
    else if (k === "temperature" || k === "humidity" || k === "thermostat") {
      reading = d && d.readings && d.readings.temperature !== undefined ? "temperature" : k === "humidity" ? "humidity" : "";
      var cur = parseFloat((d && d.readings || {})[reading || "state"]);
      op = ">"; value = isNaN(cur) ? "20" : String(Math.round(cur));
      return { t: "cmp", check: !!check, dev: dev, reading: reading, fmt: reading ? "" : "d", op: op, value: { k: "number", v: value } };
    } else if (d) {
      var c = String((d.readings || {}).state || d.state || "");
      if (c && c.length < 20 && !isNumberText(c)) value = c;
    }
    return { t: "cmp", check: !!check, dev: dev, reading: reading, fmt: "", op: op, value: { k: "text", v: value } };
  }
  function smartAction(dev) {
    var d = devInfo(dev), k = devKind(dev);
    if (k === "notify") return { t: "set", dev: dev, cmd: hasSet(d, "message") ? "message" : hasSet(d, "msg") ? "msg" : "message", args: "" };
    if (k === "thermostat") return { t: "set", dev: dev, cmd: hasSet(d, "desired-temp") ? "desired-temp" : (d.sets[0] || { cmd: "on" }).cmd, args: "21" };
    if (k === "blind") return { t: "set", dev: dev, cmd: hasSet(d, "down") ? "down" : hasSet(d, "close") ? "close" : "pct", args: hasSet(d, "down") || hasSet(d, "close") ? "" : "0" };
    if (hasSet(d, "on")) return { t: "set", dev: dev, cmd: "on", args: "" };
    return { t: "set", dev: dev, cmd: d && d.sets.length ? d.sets[0].cmd : "on", args: "" };
  }
  function newPalLeaf(kind, check) {
    switch (kind) {
      case "cmp": return { t: "cmp", check: !!check, dev: "", reading: "", fmt: "", op: "eq", value: { k: "text", v: "" } };
      case "change": return { t: "change", check: false, dev: "", reading: "", fmt: "" };
      case "event": return { t: "event", check: false, dev: "", regex: "" };
      case "time": return { t: "time", at: { k: "clock", v: "07:00" } };
      case "sun": return { t: "time", at: { k: "sun", event: "sunset", offset: 0, raw: "{sunset()}" } };
      case "range": return { t: "range", from: { k: "clock", v: "22:00" }, to: { k: "clock", v: "06:00" }, check: !!check };
      case "every": return { t: "every", every: { k: "clock", v: "00:15" } };
      case "presence": return { t: "cmp", check: !!check, dev: "", reading: "", fmt: "", op: "eq", value: { k: "text", v: "home" }, _slot: "presence" };
      default: return { t: "code", text: check ? "[?$SELF:state] ne \"off\"" : "1" };
    }
  }
  function newPalCmd(kind) {
    switch (kind) {
      case "notify": return { t: "set", dev: "", cmd: "message", args: "", _slot: "notify" };
      case "setreading": return { t: "setreading", dev: "$SELF", reading: "memo", value: "1" };
      case "fhem": return { t: "fhem", text: "set " };
      case "perl": return { t: "perl", text: "Log 3, \"hello\"" };
      default: return { t: "set", dev: "", cmd: "on", args: "" };
    }
  }

  /* -------------------------------------------------------------- texts */

  function vword(v) {
    var key = "v_" + String(v).toLowerCase().replace(/[^a-z]/g, "");
    return T[S.lang][key] || T.EN[key] ? t(key) : String(v);
  }
  function cmdWords(c) {
    var key = "c_" + String(c.cmd || "").toLowerCase().replace(/[^a-z]/g, "");
    if (T[S.lang][key]) {
      var w = t(key, { v: c.args || "" });
      if (w.indexOf(c.args) < 0 && c.args) w += " " + c.args;
      return w;
    }
    return (c.cmd || "") + (c.args ? " " + c.args : "");
  }
  function waitWords(w) {
    w = String(w || "").trim();
    if (!w || w === "0") return t("noWaitLabel");
    if (/^\d+$/.test(w)) {
      var s = parseInt(w, 10);
      if (s >= 3600 && s % 3600 === 0) return s / 3600 + " " + t("hShort");
      if (s >= 60 && s % 60 === 0) return s / 60 + " " + t("minShort");
      if (s > 60) return Math.floor(s / 60) + " " + t("minShort") + " " + (s % 60) + " " + t("secShort");
      return s + " " + t("secShort");
    }
    return durationLabel(w);
  }
  function readingWord(r) { return r && r !== "state" ? r : ""; }
  function timeWords(tm) {
    if (!tm) return "?";
    if (tm.k === "sun") {
      var off = Math.round((tm.offset || 0) / 60);
      return t(tm.event + "_") + (off ? (off > 0 ? " +" : " −") + Math.abs(off) + " " + t("minShort") : "");
    }
    if (tm.k === "clock" && /^00:\d\d$/.test(tm.v)) return parseInt(tm.v.slice(3), 10) + " " + t("minShort");
    if (tm.k === "clock" && /^\d\d:00$/.test(tm.v) && tm._interval) return parseInt(tm.v, 10) + " " + t("hShort");
    return timeLabel(tm);
  }
  // pieces of a block: [{c: css class, x: text}] for chips, plain text for the sentence
  function leafParts(l) {
    var P = [];
    function dev(n) { P.push({ c: n ? "dev" : "miss", x: n ? devLabel(n) : t("choose") + ": " + t("slot_" + (l._slot || "any")) }); }
    switch (l.t) {
      case "cmp":
        var rv = roomValue(l.dev, l.reading);
        if (rv && ROOM_BINARY.indexOf(rv.kind) >= 0 && l.op === ">" && l.value && String(l.value.v) === "0" && !l.calc) {
          P.push({ c: "dev", x: rv.room + ":" }); P.push({ c: "op", x: t("rk_" + rv.kind) });
          break;
        }
        if (rv) { P.push({ c: "dev", x: rv.room }); P.push({ c: "rd", x: ROOM_BINARY.indexOf(rv.kind) >= 0 ? t("rkn_" + rv.kind) : t("rf_" + rv.func) + " " + t("rk_" + rv.kind) }); }
        else dev(l.dev);
        if (!rv && (readingWord(l.reading) || l.calc)) P.push({ c: "rd", x: (l.reading || "state") + calcLabel(l.calc) });
        P.push({ c: "op", x: OPS[S.lang][l.op] || l.op });
        if (l.value && l.value.k === "text" && l.value.v === "") P.push({ c: "miss", x: t("valueQ") });
        else P.push({ c: "val", x: l.value && l.value.k === "text" ? vword(l.value.v) : valueLabel(l.value) });
        break;
      case "change":
        dev(l.dev);
        if (readingWord(l.reading)) P.push({ c: "rd", x: l.reading });
        P.push({ c: "op", x: l.check ? t("isTrue") : t("s_changes") });
        break;
      case "event":
        dev(l.dev); P.push({ c: "op", x: t("s_reports") }); P.push({ c: l.regex ? "val" : "miss", x: l.regex || t("valueQ") });
        break;
      case "anyevent": P.push({ c: "op", x: t("s_any") }); P.push({ c: "val", x: l.regex }); break;
      case "time":
        P.push({ c: "op", x: l.at && l.at.k === "sun" ? t("s_sunAt") : t("s_at") }); P.push({ c: "time", x: timeWords(l.at) }); break;
      case "range":
        P.push({ c: "op", x: t("s_between") }); P.push({ c: "time", x: timeWords(l.from) }); P.push({ c: "op", x: t("s_and") }); P.push({ c: "time", x: timeWords(l.to) });
        if (l.every) P.push({ c: "time", x: t("everyIn", { t: timeWords(l.every) }) });
        break;
      case "every": P.push({ c: "op", x: t("s_every") }); P.push({ c: "time", x: timeWords(l.every) }); break;
      case "agg":
        P.push({ c: "dev", x: (l.mode || "#") + "“" + l.regex + "”" + (l.reading ? ":" + l.reading : "") });
        if (l.op) { P.push({ c: "op", x: OPS[S.lang][l.op] || l.op }); P.push({ c: "val", x: valueLabel(l.value) }); }
        break;
      default: P.push({ c: "code", x: l.text || "" });
    }
    if (l.days) P.push({ c: "time", x: daysLabel(l.days) });
    if (l.not) P.unshift({ c: "op", x: t("not") });
    return P;
  }
  function cmdParts(c) {
    var P = [];
    if (c.t === "set") {
      if (devKind(c.dev) === "notify" || c._slot === "notify") {
        P.push({ c: "op", x: t("s_msg") });
        P.push({ c: c.args ? "val" : "miss", x: c.args ? "„" + c.args + "“" : t("msgText") });
        P.push({ c: c.dev ? "dev" : "miss", x: c.dev ? devLabel(c.dev) : t("choose") + ": " + t("slot_notify") });
        return P;
      }
      P.push({ c: c.dev ? "dev" : "miss", x: c.dev ? devLabel(c.dev) : t("choose") + ": " + t("slot_" + (c._slot || "any")) });
      P.push({ c: "act", x: cmdWords(c) });
    } else if (c.t === "setreading") {
      P.push({ c: "op", x: t("s_set") }); P.push({ c: "dev", x: devLabel(c.dev) }); P.push({ c: "rd", x: c.reading }); P.push({ c: "op", x: "=" }); P.push({ c: "val", x: c.value });
    } else P.push({ c: "code", x: c.t === "perl" ? "{" + c.text + "}" : c.text });
    return P;
  }
  function partsHtml(P) {
    return P.map(function (p) { return '<span class="sx ' + p.c + '">' + esc(p.x) + "</span>"; }).join(" ");
  }
  function partsText(P) { return P.map(function (p) { return p.c === "code" ? "…" : p.x; }).join(" "); }
  function leafIcon(l) {
    if (l.t === "time") return l.at && l.at.k === "sun" ? "sun" : "clock";
    if (l.t === "range") return "range";
    if (l.t === "every") return "repeat";
    if (l.t === "code" || l.t === "anyevent" || l.t === "agg") return "code";
    if (roomValue(l.dev, l.reading)) return "home";
    var k = devKind(l.dev);
    if (k === "presence") return "person";
    return l.dev ? kindIcon(k) : "zap";
  }
  function cmdIcon(c) {
    if (c.t === "set") { var k = devKind(c.dev); return k === "notify" || c._slot === "notify" ? "msg" : c.dev ? kindIcon(k) : "plug"; }
    return c.t === "setreading" ? "edit" : "code";
  }
  function leafMissing(l) {
    if (LEAF_DEV.indexOf(l.t) >= 0 && !l.dev) return true;
    if (l.t === "cmp" && l.value && l.value.k === "text" && l.value.v === "" && l.op !== "ne") return true;
    if (l.t === "event" && !l.regex) return true;
    return false;
  }
  function cmdMissing(c) {
    if ((c.t === "set" || c.t === "setreading") && !c.dev) return true;
    if (c.t === "set" && (devKind(c.dev) === "notify" || c._slot === "notify") && !c.args) return true;
    return false;
  }
  function missingList() {
    var out = [];
    if (!S.model || S.model.mode !== "fhem") return out;
    S.model.cases.forEach(function (c, ci) {
      var isElse = ci > 0 && !c.cond;
      if (!isElse) {
        var sp = splitCond(c.cond);
        if (sp.ok) {
          if (!sp.when.length && !sp.only.length) out.push({ ci: ci, z: "when", add: true });
          ["when", "only"].forEach(function (z) { sp[z].forEach(function (l, i) { if (leafMissing(l)) out.push({ ci: ci, z: z, i: i }); }); });
        } else {
          (function walk(n, path) {
            if (isGroup(n)) { if (!n.items.length) out.push({ ci: ci, z: "tree", path: path }); n.items.forEach(function (it, k) { walk(it, path.concat([k])); }); }
            else if (leafMissing(n)) out.push({ ci: ci, z: "tree", path: path });
          })(c.cond, []);
        }
      }
      c.blocks.forEach(function (b, bi) { b.cmds.forEach(function (cm, k) { if (cmdMissing(cm)) out.push({ ci: ci, z: "then", bi: bi, k: k }); }); });
    });
    return out;
  }
  /* Nested conditions read as "ways": every way it can become true, the
     moments that start it (times, events) merged, and what has to hold in
     all ways pulled out. ((12:00 or (8:00 or 17:00) and t>20) and rain<8)
     reads as "at 12:00 | at 8:00 and 17:00 if t>20" + "always: rain<8". */
  var START_T = ["time", "every", "event", "anyevent"];
  function condWays(node, path) {
    if (!isGroup(node)) return [[{ l: node, path: path }]];
    if (node.not || !node.items.length) return null;
    var parts = [];
    for (var k = 0; k < node.items.length; k++) {
      var w = condWays(node.items[k], path.concat([k]));
      if (!w) return null;
      parts.push(w);
    }
    var out = [];
    if (node.t === "or") parts.forEach(function (p) { out = out.concat(p); });
    else {
      out = [[]];
      parts.forEach(function (p) {
        var nx = [];
        out.forEach(function (a) { p.forEach(function (b) { nx.push(a.concat(b)); }); });
        out = nx;
      });
    }
    return out.length > 16 ? null : out;
  }
  function wayKey(x) { return x.path.join("."); }
  function clockMin(l) {
    var v = l.t === "time" && l.at && l.at.k === "clock" ? /^(\d+):(\d\d)/.exec(l.at.v) : null;
    return v ? parseInt(v[1], 10) * 60 + parseInt(v[2], 10) : 9999;
  }
  function caseWays(cond) {
    if (!isGroup(cond)) return null;
    var ways = condWays(cond, []);
    if (!ways || !ways.length) return null;
    ways = ways.map(function (w) {
      var seen = {};
      return w.filter(function (x) { var k = wayKey(x); if (seen[k]) return false; seen[k] = 1; return true; });
    });
    // A or (A and B) is A
    ways = ways.filter(function (w, i) {
      return !ways.some(function (o, j) {
        if (j === i || o.length > w.length || (o.length === w.length && j > i)) return false;
        return o.every(function (x) { return w.some(function (y) { return wayKey(y) === wayKey(x); }); });
      });
    });
    var rows = [], byKey = {};
    ways.forEach(function (w) {
      var starts = w.filter(function (x) { return START_T.indexOf(x.l.t) >= 0; }),
        states = w.filter(function (x) { return START_T.indexOf(x.l.t) < 0; }),
        key = (starts.length ? "s|" : "n|") + states.map(wayKey).sort().join(",");
      if (byKey[key]) {
        starts.forEach(function (x) { if (!byKey[key].starts.some(function (y) { return wayKey(y) === wayKey(x); })) byKey[key].starts.push(x); });
      } else { byKey[key] = { starts: starts, states: states }; rows.push(byKey[key]); }
    });
    var common = [];
    if (rows.length > 1) {
      common = rows[0].states.filter(function (x) { return rows.every(function (r) { return r.states.some(function (y) { return wayKey(y) === wayKey(x); }); }); });
      rows.forEach(function (r) { r.states = r.states.filter(function (x) { return !common.some(function (y) { return wayKey(y) === wayKey(x); }); }); });
    }
    rows.forEach(function (r) { r.starts.sort(function (a, b) { return clockMin(a.l) - clockMin(b.l); }); });
    rows.sort(function (a, b) { return (a.starts.length ? clockMin(a.starts[0].l) : 10000) - (b.starts.length ? clockMin(b.starts[0].l) : 10000); });
    return { rows: rows, common: common };
  }
  // back from ways to a condition: ((starts) and states) or ... , and common
  function waysToCond(w) {
    function grp(t, list) { return list.length === 1 ? list[0] : { t: t, items: list }; }
    var rows = w.rows.map(function (r) {
      var items = [];
      if (r.starts.length) items.push(grp("or", r.starts.map(function (x) { return x.l; })));
      r.states.forEach(function (x) { items.push(x.l); });
      return items.length ? grp("and", items) : null;
    }).filter(function (n) { return n; });
    var items = rows.length ? [grp("or", rows)] : [];
    if (items.length && items[0].t === "and" && w.common.length) items = items[0].items.slice();
    w.common.forEach(function (x) { items.push(x.l); });
    return items.length ? grp("and", items) : { t: "and", items: [] };
  }
  function pathOf(node, obj, path) {
    if (node === obj) return path;
    if (!isGroup(node)) return null;
    for (var k = 0; k < node.items.length; k++) { var r = pathOf(node.items[k], obj, path.concat([k])); if (r) return r; }
    return null;
  }
  // cases in a plain WHEN / ONLY IF view become ways when another option is added
  function waysOf(c) {
    var w = caseWays(isGroup(c.cond) ? c.cond : { t: "and", items: c.cond ? [c.cond] : [] });
    if (!w) return null;
    if (w.rows.length === 1 && !w.common.length) {
      // a single way: its checked-only conditions belong to all options
      var r = w.rows[0];
      if (r.starts.length) { w.common = r.states; r.states = []; }
    }
    return w;
  }
  function wayAdd(ci, target, kind) {
    var c = S.model.cases[ci], w = waysOf(c);
    if (!w) return;
    var start = kind === "time" || kind === "sun", row;
    if (target === "new") { row = { starts: [], states: [] }; w.rows.push(row); }
    else if (target !== "all") row = w.rows[+target];
    var holdsAll = target === "all" || (row && (row.starts.length || start));
    var leaf = newPalLeaf(kind, !start && holdsAll), x = { l: leaf, path: [] };
    if (target === "all") w.common.push(x);
    else if (start) row.starts.push(x);
    else row.states.push(x);
    c.cond = waysToCond(w);
    delete c._treeEdit;
    var path = pathOf(c.cond, leaf, []);
    S.sel = { ci: ci, z: "tree", path: path || [] };
    S.pick = needsPick(leaf); S.pickQ = ""; S.pickAll = false; S.pickFocus = S.pick; S.phoneInsp = phone(); S.wayMenu = null;
    changed(true);
  }
  // remove a leaf so that the ways stay a clean OR of ANDs
  function wayRemove(c, leaf) {
    var w = waysOf(c);
    if (!w) return false;
    function keep(x) { return x.l !== leaf; }
    w.common = w.common.filter(keep);
    w.rows.forEach(function (r) { r.starts = r.starts.filter(keep); r.states = r.states.filter(keep); });
    w.rows = w.rows.filter(function (r) { return r.starts.length || r.states.length; });
    c.cond = waysToCond(w);
    return true;
  }
  // parts of the moments of a way: "at 8:00 and 17:00"
  function startParts(starts) {
    var P = [];
    starts.forEach(function (x, i) {
      var lp = leafParts(x.l);
      if (i > 0) {
        var prevTime = starts[i - 1].l.t === "time" && x.l.t === "time";
        P.push({ c: "op", x: t(prevTime ? "s_and" : "s_or") });
        if (prevTime && lp.length > 1 && lp[0].c === "op") lp = lp.slice(1);
      }
      lp.forEach(function (p) { p.x2 = x; P.push(p); });
    });
    return P;
  }
  function wayText(r) {
    var st = r.states.map(function (x) { return partsText(leafParts(x.l)); }).join(" " + t("s_and") + " ");
    if (!r.starts.length) return t("s_soon") + " " + st;
    return partsText(startParts(r.starts)) + (st ? " (" + t("s_when") + " " + st + ")" : "");
  }
  function cap(x) { return x ? x.charAt(0).toUpperCase() + x.slice(1) : x; }
  function sentence() {
    var m = S.model, out = [];
    if (!m || m.mode !== "fhem") return "";
    m.cases.forEach(function (c, ci) {
      var isElse = ci > 0 && !c.cond, s = "";
      if (isElse) s = t("s_else") + ": ";
      else {
        var sp = splitCond(c.cond);
        if (sp.ok) {
          s = (ci > 0 ? t("s_else") + ", " + t("s_if").toLowerCase() : t("s_if")) + " " +
            (sp.when.map(function (l) { return partsText(leafParts(l)); }).join(" " + t(sp.wj === "or" ? "s_or" : "s_and") + " ") || "…");
          if (sp.only.length) s += " (" + t("s_onlyIf") + " " + sp.only.map(function (l) { return partsText(leafParts(l)); }).join(" " + t(sp.oj === "or" ? "s_or" : "s_and") + " ") + ")";
        } else {
          var cw = caseWays(c.cond);
          if (cw) {
            s = cw.rows.map(wayText).join(", " + t("s_or") + " ");
            if (cw.common.length) s += ", " + t("s_each") + " " + cw.common.map(function (x) { return partsText(leafParts(x.l)); }).join(" " + t("s_and") + " ");
            s = ci > 0 ? t("s_else") + ", " + s : cap(s);
          } else s = (ci > 0 ? t("s_else") + ", " + t("s_if").toLowerCase() : t("s_if")) + " …";
        }
        s += ", " + t("s_then") + " ";
      }
      var acts = [];
      if (!hasCmd(c) && !c.blocks.some(function (b) { return b.wait && String(b.wait) !== "0"; })) { out.push(s + t("s_nothing") + "."); return; }
      c.blocks.forEach(function (b, bi) {
        var cm = b.cmds.map(function (x) { return partsText(cmdParts(x)); }).join(", ");
        if (b.wait && String(b.wait) !== "0") acts.push((resetwait() ? t("s_afterIdle", { t: waitWords(b.wait) }) : t("s_after") + " " + waitWords(b.wait)) + " " + (cm || "…"));
        else acts.push(cm || "…");
      });
      var line = s + (acts.join(", ") || t("s_nothing"));
      out.push(/…$/.test(line) ? line : line + ".");
    });
    return out.join(" ");
  }

  /* ------------------------------------------------------- state & undo */

  function studioState() {
    S.sel = null; S.undo = []; S.redo = []; S.last = S.model ? strip(S.model) : ""; S.insp = S.insp || "test";
    S.palQ = ""; S.sheet = null; S.pick = null; S.pickAll = false; S.codeEdit = false; S.liveCode = null; S.pro = false;
  }
  function changed(keepSel) {
    if (S.model) {
      S.undo.push(S.last); if (S.undo.length > 80) S.undo.shift(); S.redo = [];
      S.last = strip(S.model);
    }
    S.dirty = true; S.now = null;
    if (!keepSel && S.sel && !selObj(S.sel)) S.sel = null;
    renderStudio(); scheduleNow(); scheduleCode();
  }
  function undo(back) {
    var from = back ? S.undo : S.redo, to = back ? S.redo : S.undo;
    if (!from.length) return;
    to.push(S.last);
    S.last = from.pop();
    S.model = JSON.parse(S.last);
    S.sel = null; S.dirty = true; S.now = null;
    renderStudio(); scheduleNow(); scheduleCode();
  }
  function selObj(sel) {
    var m = S.model;
    if (!sel || !m || !m.cases) return null;
    var c = m.cases[sel.ci];
    if (!c) return null;
    if (sel.z === "case") return c;
    if (sel.z === "when" || sel.z === "only") { var sp = splitCond(c.cond); return sp.ok ? sp[sel.z][sel.i] || null : null; }
    if (sel.z === "tree") { try { return sel.path.length ? nodeAt(c.cond, sel.path) : c.cond; } catch (e) { return null; } }
    if (sel.z === "then") return c.blocks[sel.bi] ? c.blocks[sel.bi].cmds[sel.k] || null : null;
    if (sel.z === "wait") return c.blocks[sel.bi] || null;
    return null;
  }
  function sameSel(a, b) { return !!a && !!b && JSON.stringify(a) === JSON.stringify(b); }

  var codeTimer = null;
  function scheduleCode() {
    clearTimeout(codeTimer);
    if (S.insp !== "code" || !S.model) return;
    codeTimer = setTimeout(function () {
      getJSON("code " + b64({ model: S.model }), function (data) { S.liveCode = data; if (S.insp === "code" && !S.codeEdit) renderInspector(); });
    }, 400);
  }
  var nowTimer2 = null;
  function scheduleNow() { clearTimeout(nowTimer2); nowTimer2 = setTimeout(checkNow, 700); }
  function checkNow() {
    if (!S.model || S.model.mode !== "fhem" || !S.rule) return;
    getJSON("now " + b64({ model: JSON.parse(strip(S.model)) }), function (data) {
      if (!S.rule || !S.model || !S.model.cases) return;
      S.now = data;
      S.model.cases.forEach(function (c, ci) {
        var res = data.cases && data.cases[ci] ? data.cases[ci].leaves || [] : [], i = 0;
        walkLeaves(c.cond, function (l) { l._live = res[i++] || null; });
      });
      renderCanvas(); if (!S.sel && S.insp === "test") renderInspector();
    });
  }

  /* -------------------------------------------------------------- layout */

  function cssStudio() {
    if ($("#fhempyStudioCss").length) return;
    $("head").append('<style id="fhempyStudioCss">' +
      ".st{--bg:#F3F5F8;--card:#fff;--line:#E2E6EC;--line2:#EDF0F4;--tx:#18202A;--mu:#677180;--mu2:#9AA3AF;--blue:#2F74C0;--blue2:#EAF2FC;" +
      "--amber:#D88700;--amber2:#FFF6E5;--amber3:#F6DDA8;--sky:#2F74C0;--sky2:#ECF4FD;--sky3:#C7DDF5;--green:#17955A;--green2:#E9F7EF;--green3:#BFE5CF;--red:#D2453F;--red2:#FDECEB;--violet:#6B5BD6;--violet2:#F0EEFD;" +
      "position:fixed;inset:0;z-index:9000;background:var(--bg);display:flex;flex-direction:column;font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--tx);font-size:var(--fs-m,14px);line-height:1.4;text-align:left}" +
      ".st *{box-sizing:border-box}.st button{font-family:inherit}" +
      ".st .rg-i{width:18px;height:18px}.st .rg-i.s{width:15px;height:15px}" +
      ".st-top{height:60px;flex:none;background:var(--card,#fff);border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px;padding:0 14px}" +
      ".st-ib{width:36px;height:36px;border-radius:10px;border:0;background:transparent;display:grid;place-items:center;color:var(--mu);cursor:pointer;flex:none}" +
      ".st-ib:hover{background:var(--line2);color:var(--tx)}.st-ib[disabled]{opacity:.35;cursor:default;background:transparent}" +
      ".st-title{display:flex;flex-direction:column;min-width:0;flex:1}" +
      ".st-title input{border:0;font-size:var(--fs-l,18px);font-weight:var(--fw-b,700);color:var(--tx);background:transparent;padding:2px 6px;margin-left:-6px;border-radius:8px;min-width:0;width:100%;max-width:520px;font-family:inherit}" +
      ".st-title input:hover,.st-title input:focus{background:var(--line2);outline:0}" +
      ".st-title .sub{display:flex;gap:8px;align-items:center;color:var(--mu);font-size:var(--fs-s,12px);flex-wrap:wrap}" +
      ".st-rn{border:0;background:transparent;color:inherit;font:inherit;padding:0 2px;cursor:pointer;display:inline-flex;align-items:center;gap:3px;border-radius:4px}.st-rn:hover{color:var(--blue);background:var(--blue2)}.st-rn .rg-i.s{width:12px;height:12px}" +
      ".st-title .sub input{font-size:var(--fs-s,12px);font-weight:500;color:var(--mu);width:auto;padding:0 6px;height:20px;margin:0}" +
      ".st-pill{display:inline-flex;align-items:center;gap:5px;height:22px;padding:0 9px;border-radius:11px;font-size:var(--fs-s,12px);font-weight:600;background:var(--line2);color:var(--mu);white-space:nowrap}" +
      ".st-pill.g{background:var(--green2);color:var(--green)}.st-pill.a{background:var(--amber2);color:var(--amber4,#9A5B00)}.st-pill.r{background:var(--red2);color:var(--red)}" +
      ".st-btn.on{background:var(--inv,#1B2028);border-color:var(--inv,#1B2028);color:var(--oninv,#fff)}.st-canvas .pe-body textarea{min-height:360px}" +
      ".st-btn{height:36px;padding:0 16px;border-radius:18px;display:inline-flex;align-items:center;gap:7px;font-size:var(--fs-m,14px);font-weight:600;border:1px solid var(--line);background:var(--card,#fff);color:var(--tx);cursor:pointer;white-space:nowrap}" +
      ".st-btn.p{background:var(--blue);border-color:var(--blue);color:var(--onblue,#fff)}.st-btn.p:hover{background:var(--bluehover,#2766AB)}.st-btn.sm{height:30px;padding:0 12px;font-size:var(--fs-m,13px)}" +
      ".st-btn.q{border-color:transparent;background:transparent;color:var(--blue)}.st-btn.r{color:var(--red)}" +
      ".st-main{flex:1;display:grid;grid-template-columns:272px minmax(0,1fr) 352px;min-height:0}" +
      ".st-pal{background:var(--card,#fff);border-right:1px solid var(--line);display:flex;flex-direction:column;min-height:0}" +
      ".st-seg{display:flex;background:var(--line2);border-radius:12px;padding:3px;margin:12px 12px 8px}" +
      ".st-seg a{flex:1;text-align:center;height:30px;line-height:30px;border-radius:9px;font-size:var(--fs-m,13px);font-weight:600;color:var(--mu);cursor:pointer;text-decoration:none}" +
      ".st-seg a.on{background:var(--card,#fff);color:var(--tx);box-shadow:0 1px 2px rgba(0,0,0,.1)}" +
      ".st-search{margin:0 12px 6px;position:relative}.st-search input{width:100%;height:36px;border:1px solid var(--line);border-radius:10px;padding:0 10px 0 34px;font-size:var(--fs-m,14px);font-family:inherit;background:var(--soft,#FAFBFC)}" +
      ".st-search .rg-i{position:absolute;left:10px;top:9px;color:var(--mu2)}" +
      ".st-pl{overflow:auto;padding:4px 12px 16px;flex:1}" +
      ".st-gh{font-size:var(--fs-s,11px);font-weight:var(--fw-b,800);letter-spacing:.08em;text-transform:uppercase;color:var(--mu);margin:14px 2px 6px;display:flex;align-items:center;gap:6px}" +
      ".st-gh i{width:8px;height:8px;border-radius:3px;display:inline-block}" +
      ".st-pi{display:flex;align-items:center;gap:10px;padding:7px 8px;border-radius:12px;cursor:grab;border:1px solid transparent;user-select:none;-webkit-user-select:none}" +
      ".st-pi:hover{background:var(--soft,#F6F8FA);border-color:var(--line)}.st-pi:active{cursor:grabbing}" +
      ".st-pi .ic{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;flex:none}" +
      ".st-pi .n{font-weight:600;font-size:var(--fs-m,13.5px)}.st-pi .d{font-size:var(--fs-s,12px);color:var(--mu);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".st-pi .v{margin-left:auto;font-size:var(--fs-s,12px);font-weight:600;color:var(--mu);max-width:84px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".st-pi>div:nth-child(2){min-width:0}" +
      ".k-when .ic{background:var(--amber2);color:var(--amber)}.k-only .ic{background:var(--sky2);color:var(--sky)}.k-then .ic{background:var(--green2);color:var(--green)}.k-flow .ic{background:var(--violet2);color:var(--violet)}.k-dev .ic{background:var(--soft,#F1F3F6);color:var(--mu3,#4F5966)}" +
      ".st-room{font-size:var(--fs-s,11px);font-weight:var(--fw-b,700);color:var(--mu2);text-transform:uppercase;letter-spacing:.06em;margin:12px 2px 4px}" +
      ".st-canvas{overflow:auto;min-height:0;background-color:var(--bg);background-image:radial-gradient(var(--dots,#D6DCE4) 1px,transparent 1px);background-size:18px 18px;padding:22px 28px 120px}" +
      ".st-cw{max-width:760px;margin:0 auto}" +
      ".st-words{background:var(--card,#fff);border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin-bottom:14px;display:flex;gap:10px;align-items:flex-start;font-size:var(--fs-m,14px);color:var(--tx2,#2B3440)}" +
      ".st-words b{font-size:var(--fs-s,11px);letter-spacing:.08em;text-transform:uppercase;color:var(--mu);display:block;margin-bottom:2px}" +
      ".st-guide{display:flex;align-items:center;gap:10px;background:var(--amber2);border:1px solid var(--amber3);border-radius:14px;padding:9px 12px;margin-bottom:14px;color:var(--amber4,#7A4A00);font-weight:600}" +
      ".st-guide.ok{background:var(--green2);border-color:var(--green3);color:var(--green4,#11643D)}" +
      ".st-case{background:var(--card,#fff);border:1px solid var(--line);border-radius:18px;box-shadow:0 1px 3px rgba(16,24,40,.06);overflow:hidden}" +
      ".st-case.act{border-color:var(--green);box-shadow:0 0 0 3px rgba(23,149,90,.14)}.st-case.csel{border-color:var(--blue)}" +
      ".st-ch{display:flex;align-items:center;gap:8px;padding:8px 10px 8px 14px;border-bottom:1px solid var(--line2)}" +
      ".st-ch .no{width:24px;height:24px;border-radius:8px;background:var(--line2);display:grid;place-items:center;font-size:var(--fs-s,12px);font-weight:var(--fw-b,800);color:var(--mu);flex:none}" +
      ".st-ch input{border:0;flex:1;min-width:60px;font-size:var(--fs-m,13.5px);font-weight:600;color:var(--tx);background:transparent;height:28px;font-family:inherit;padding:0 6px;border-radius:7px}" +
      ".st-ch input:hover,.st-ch input:focus{background:var(--line2);outline:0}" +
      ".st-z{padding:10px 14px 12px;position:relative}.st-z+.st-z{border-top:1px solid var(--line2)}" +
      ".st-zl{display:flex;align-items:baseline;gap:8px;margin-bottom:8px}.st-zl b{font-size:var(--fs-s,11.5px);font-weight:var(--fw-b,800);letter-spacing:.09em}.st-zl span{font-size:var(--fs-s,12px);color:var(--mu)}" +
      ".z-when .st-zl b{color:var(--amber)}.z-only .st-zl b{color:var(--sky)}.z-then .st-zl b{color:var(--green)}.z-else .st-zl b{color:var(--violet)}" +
      ".st-b{display:flex;align-items:center;gap:10px;background:var(--card,#fff);border:1px solid var(--line);border-radius:13px;padding:7px 8px 7px 7px;cursor:pointer;position:relative;min-height:48px}" +
      ".st-b:hover{border-color:var(--line3,#C9D1DB)}.st-b.sel{border-color:var(--blue);box-shadow:0 0 0 3px rgba(47,116,192,.16)}" +
      ".st-b.miss{border-style:dashed;border-color:var(--red3,#E3A39F);background:var(--miss,#FFFBFB)}" +
      ".st-b .ic{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;flex:none}" +
      ".z-when .st-b .ic{background:var(--amber2);color:var(--amber)}.z-only .st-b .ic{background:var(--sky2);color:var(--sky)}.z-then .st-b .ic,.z-else .st-b .ic{background:var(--green2);color:var(--green)}" +
      ".st-b .tx{flex:1;min-width:0;line-height:1.55}.st-b .tx::first-letter{text-transform:uppercase}.st-b .grip{color:var(--mu2,#C3CAD3);cursor:grab;display:grid}" +
      ".sx{display:inline}.sx.dev{font-weight:var(--fw-b,700)}.sx.op{color:var(--mu)}.sx.val,.sx.time,.sx.act{font-weight:var(--fw-b,700);color:var(--blue4,#1F5E9E)}.sx.rd{color:var(--violet4,#4C3FB0);font-weight:600}" +
      ".sx.miss{color:var(--red);font-weight:600}.sx.code{font-family:var(--mono,'DejaVu Sans Mono',Menlo,monospace);font-size:var(--fs-s,12.5px);background:#20262E;color:#E6E9EE;padding:2px 6px;border-radius:6px;white-space:pre-wrap;word-break:break-word}" +
      ".st-live{display:flex;align-items:center;gap:6px;font-size:var(--fs-s,12px);color:var(--mu);white-space:nowrap;max-width:140px;overflow:hidden;text-overflow:ellipsis}" +
      ".st-live i{width:8px;height:8px;border-radius:50%;background:var(--off,#C9CFD7);flex:none}.st-live.y i{background:var(--green)}.st-live.n i{background:var(--off,#C9CFD7)}" +
      ".st-join{display:flex;justify-content:flex-start;padding:3px 0 3px 22px}" +
      ".st-join button{height:22px;padding:0 10px;border-radius:11px;border:1px solid var(--line);background:var(--card,#fff);font-size:var(--fs-s,11.5px);font-weight:var(--fw-b,800);color:var(--mu);cursor:pointer;letter-spacing:.05em;text-transform:uppercase}" +
      ".st-join button:hover{border-color:var(--blue);color:var(--blue)}" +
      ".st-add{display:flex;align-items:center;justify-content:center;gap:8px;min-height:42px;border:1.5px dashed var(--line3,#CCD3DC);border-radius:13px;color:var(--mu);font-size:var(--fs-m,13px);cursor:pointer;margin-top:6px;background:var(--cardt,rgba(255,255,255,.6))}" +
      ".st-empty{display:flex;align-items:flex-start;gap:8px;padding:9px 12px;border-radius:11px;background:var(--cardt,rgba(255,255,255,.6));color:var(--mu);font-size:var(--fs-s,12px);line-height:1.4}.st-empty b{color:var(--ink,inherit);font-weight:600}" +
      ".st-tag{margin-left:8px;padding:1px 7px;border-radius:99px;background:var(--violet2,#EEEAFB);color:var(--violet,#6D4AD8);font-size:var(--fs-xs,11px);font-weight:600}" +
      ".st-add:hover{border-color:var(--blue);color:var(--blue);background:var(--blue2)}" +
      ".z-only .st-add{min-height:36px}.st-add.miss{border-color:var(--red3,#E3A39F);color:var(--red)}" +
      ".st-z.over .st-add,.st-z.over{background:var(--blue2)}.st-z.over .st-add{border-color:var(--blue);color:var(--blue)}" +
      ".st-ins{height:3px;border-radius:2px;background:var(--blue);margin:2px 0}" +
      ".st-w.zero{background:transparent;border-color:transparent;color:var(--mu);font-weight:600;font-size:var(--fs-s,12px)}.st-w.zero:hover{border-color:var(--line)}" +
      ".st-steps{position:relative}.st-steps .st-b,.st-steps .st-w{margin-left:0}" +
      ".st-w{display:flex;align-items:center;gap:8px;margin:6px 0 6px 10px;padding:4px 12px 4px 8px;border-radius:16px;background:var(--amber2);border:1px solid var(--amber3);color:var(--amber4,#8A5300);font-weight:var(--fw-b,700);font-size:var(--fs-m,13px);width:max-content;cursor:pointer}" +
      ".st-w.sel{box-shadow:0 0 0 3px rgba(47,116,192,.25);border-color:var(--blue)}" +
      ".st-gap{height:6px}.st-conn{display:flex;align-items:center;gap:10px;margin:10px 0 10px 26px;color:var(--violet);font-size:var(--fs-s,11.5px);font-weight:var(--fw-b,800);letter-spacing:.08em}" +
      ".st-conn:before{content:'';width:2px;height:22px;background:var(--violet3,#D6D0F7);border-radius:1px}" +
      ".st-more{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}" +
      ".st-tree{border-left:3px solid var(--line);padding-left:10px;margin:4px 0}.st-tree.or{border-color:var(--violet3,#E7C8FF)}.st-tree .hd{font-size:var(--fs-s,11px);font-weight:var(--fw-b,800);color:var(--mu);letter-spacing:.06em;margin:4px 0;display:flex;gap:6px;align-items:center}" +
      ".st-tree .hd button{height:22px;padding:0 9px;border-radius:11px;border:1px solid var(--line);background:var(--card,#fff);font-size:var(--fs-s,11px);font-weight:var(--fw-b,800);color:var(--violet);cursor:pointer}" +
      ".st-tree .st-b{margin:5px 0}" +
      ".st-bdel{width:28px;height:28px;opacity:0}.st-b:hover .st-bdel,.st-b.sel .st-bdel{opacity:.7}.st-bdel:hover{opacity:1!important;color:var(--red)}" +
      ".st-lx{display:none;vertical-align:middle;margin-left:3px;color:var(--mu);cursor:pointer}.st-lx svg{width:13px;height:13px}.st-lf:hover .st-lx,.st-lf.sel .st-lx{display:inline-block}.st-lx:hover{color:var(--red)}" +
      "@media (hover:none){.st-bdel{opacity:.6}}" +
      ".st-wplus{width:30px;height:30px;align-self:center;opacity:.55}.st-way .st-wplus:first-of-type{margin-left:auto}.st-way:hover .st-wplus{opacity:1}" +
      ".st-wmenu{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 8px 22px}.st-wmenu button{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px;border-radius:16px;border:1px solid var(--line);background:var(--card,#fff);font-size:var(--fs-m,13px);font-weight:600;color:var(--tx);cursor:pointer}.st-wmenu button:hover{border-color:var(--blue);color:var(--blue)}" +
      ".st-wnew{display:inline-flex;align-items:center;gap:6px;margin:8px 0 0 4px;font-size:var(--fs-m,13px);font-weight:600;color:var(--blue);cursor:pointer}.st-wnew:hover{text-decoration:underline}" +
      ".st-zr{margin-left:auto;font-size:var(--fs-s,12px)}.st-way{cursor:default;align-items:flex-start;line-height:1.55}.st-way .ic{margin-top:1px}.st-way .tx{padding-top:5px}" +
      ".st-lf{cursor:pointer;border-radius:6px;padding:1px 3px;margin:0 -1px}.st-lf:hover{background:var(--line2)}.st-lf.sel{background:var(--blue2,#E3EEFB);box-shadow:0 0 0 1px var(--blue3,#9BC1EC)}.st-lf.miss .sx{color:var(--red)}" +
      ".st-join>span{display:inline-block;height:22px;line-height:22px;padding:0 10px;border-radius:11px;background:var(--line2);font-size:var(--fs-s,11px);font-weight:var(--fw-b,800);color:var(--mu);text-transform:uppercase;letter-spacing:.06em}" +
      ".st-insp{background:var(--card,#fff);border-left:1px solid var(--line);overflow:auto;min-height:0;display:flex;flex-direction:column}" +
      ".st-ih{padding:14px 16px 10px;border-bottom:1px solid var(--line2);display:flex;align-items:center;gap:10px}" +
      ".st-ih h3{margin:0;font-size:var(--fs-m,15px);font-weight:var(--fw-b,700);flex:1}.st-ib2{display:flex;gap:4px}" +
      ".st-ibody{padding:12px 16px 24px;flex:1}" +
      ".st-f{margin:0 0 14px}.st-f>label{display:block;font-size:var(--fs-s,11.5px);font-weight:var(--fw-b,800);letter-spacing:.06em;text-transform:uppercase;color:var(--mu);margin:0 0 6px}" +
      ".st-in,.st select,.st textarea{height:38px;width:100%;border:1px solid var(--line);border-radius:10px;padding:0 10px;font-size:var(--fs-m,14px);background:var(--card,#fff);color:var(--tx);font-family:inherit}" +
      ".st textarea{height:auto;min-height:90px;padding:8px 10px;font-family:var(--mono,'DejaVu Sans Mono',Menlo,monospace);font-size:var(--fs-s,12.5px);line-height:1.45}" +
      ".st-chips{display:flex;flex-wrap:wrap;gap:6px}.st-chip{height:32px;padding:0 12px;border-radius:16px;border:1px solid var(--line);display:inline-flex;align-items:center;gap:6px;font-size:var(--fs-m,13px);font-weight:600;color:var(--tx2,#3B434E);background:var(--card,#fff);cursor:pointer;white-space:nowrap}" +
      ".st-chip:hover{border-color:var(--blue)}.st-chip.on{background:var(--blue);border-color:var(--blue);color:var(--onblue,#fff)}" +
      ".st-sw{display:flex;align-items:center;gap:12px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;margin-bottom:14px;cursor:pointer}" +
      ".st-sw .t{flex:1}.st-sw .t b{display:block;font-size:var(--fs-m,13.5px)}.st-sw .t span{font-size:var(--fs-s,12px);color:var(--mu)}" +
      ".st-tg{width:42px;height:26px;border-radius:13px;background:var(--off,#CBD0D7);position:relative;flex:none;border:0;cursor:pointer}" +
      ".st-tg::after{content:'';position:absolute;width:20px;height:20px;border-radius:50%;background:var(--knob,#fff);top:3px;left:3px;box-shadow:0 1px 2px rgba(0,0,0,.2);transition:left .15s}" +
      ".st-tg.on{background:var(--green)}.st-tg.on::after{left:19px}" +
      ".st-dsel{display:flex;align-items:center;gap:10px;padding:8px 10px;border:1px solid var(--line);border-radius:12px;cursor:pointer}.st-dsel:hover{border-color:var(--blue)}" +
      ".st-dsel .ic{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:var(--soft,#F1F3F6);color:var(--mu3,#4F5966);flex:none}" +
      ".st-dsel .n{font-weight:var(--fw-b,700)}.st-dsel .d{font-size:var(--fs-s,12px);color:var(--mu)}.st-dsel .c{margin-left:auto;color:var(--blue);font-weight:600;font-size:var(--fs-m,13px)}" +
      ".st-dl{border:1px solid var(--line);border-radius:12px;max-height:340px;overflow:auto;margin-top:8px;padding:4px}" +
      ".st-dl .st-pi{cursor:pointer}" +
      ".st-ibody:has(>.st-fpick){display:flex;flex-direction:column}.st-fpick{flex:1 1 auto;display:flex;flex-direction:column;min-height:0}" +
      ".st-ibody>.st-fpick .st-dl{flex:1 1 0;max-height:none;min-height:260px}" +
      ".st-hint{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:12px;background:var(--amber2);border:1px solid var(--amber3);color:var(--amber4,#6E4300);font-size:var(--fs-m,13px);margin-bottom:10px;flex-wrap:wrap}" +
      ".st-hint.info{background:var(--blue2);border-color:var(--sky3);color:var(--blue4,#1F4F80)}.st-hint.ok{background:var(--green2);border-color:var(--green3);color:var(--green4,#11643D)}.st-hint.err{background:var(--red2);border-color:var(--red3,#F2C2BF);color:var(--red4,#8A2420)}" +
      ".st-tabs{display:flex;gap:2px;padding:10px 12px 0;border-bottom:1px solid var(--line2)}" +
      ".st-tabs a{padding:8px 10px;font-size:var(--fs-m,13px);font-weight:600;color:var(--mu);cursor:pointer;border-bottom:2px solid transparent;text-decoration:none}.st-tabs a.on{color:var(--tx);border-color:var(--blue)}" +
      ".st-code{background:#1B2028;color:#D7DCE3;border-radius:12px;padding:12px;font-family:var(--mono,'DejaVu Sans Mono',Menlo,monospace);font-size:var(--fs-s,12px);white-space:pre-wrap;word-break:break-word;line-height:1.5}" +
      ".st-code .k{color:#7FB4FF}.st-code .a{color:#F2C46D}" +
      ".st-q{display:flex;gap:10px;align-items:center;padding:9px 0;border-bottom:1px solid var(--line2);font-size:var(--fs-m,13.5px)}.st-q span{flex:1}" +
      ".st-q .st-in,.st-q select{width:110px;height:32px}" +
      ".st-se{display:flex;gap:8px;padding:6px 0;border-bottom:1px solid var(--line2);font-size:var(--fs-m,13px);flex-wrap:wrap}" +
      ".st-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}" +
      ".st-kb{font-size:var(--fs-s,11.5px);color:var(--mu2);padding:10px 16px;border-top:1px solid var(--line2)}" +
      ".st-sheetdim{display:none}.st-fab{display:none}" +
      ".st-ghost{position:fixed;pointer-events:none;z-index:9500;background:var(--card,#fff);border:1px solid var(--blue);border-radius:12px;padding:8px 12px;font-weight:600;box-shadow:0 12px 30px rgba(0,0,0,.18);font-size:var(--fs-m,13px)}" +
      "@media (max-width:1100px){.st-main{grid-template-columns:240px minmax(0,1fr) 310px}.st-canvas{padding:18px 16px 120px}}" +
      "@media (max-width:820px){.st-main{grid-template-columns:1fr}.st-pal,.st-insp{display:none}" +
      ".st-top{height:56px;padding:0 6px;gap:4px}.st-title input{font-size:var(--fs-l,16px)}.st-top .hide-s{display:none}.st-btn.p{padding:0 14px}" +
      ".st-canvas{padding:12px 10px 110px;background-image:none}.st-z{padding:10px 10px 12px}" +
      ".st-sheetdim{display:block;position:fixed;inset:0;background:rgba(20,26,34,.42);z-index:9200}" +
      ".st-sheet{display:flex!important;position:fixed;left:0;right:0;bottom:0;max-height:82vh;z-index:9300;border-radius:20px 20px 0 0;border:0;box-shadow:0 -10px 40px rgba(0,0,0,.2)}" +
      ".st-sheet:before{content:'';width:40px;height:5px;border-radius:3px;background:var(--off,#D5DAE1);margin:8px auto 0;flex:none}" +
      ".st-pal.st-sheet .st-pl{max-height:60vh}" +
      ".st-fab{display:flex;position:fixed;right:16px;bottom:18px;z-index:9100;height:52px;padding:0 20px;border-radius:26px;background:var(--blue);color:var(--onblue,#fff);border:0;align-items:center;gap:8px;font-weight:var(--fw-b,700);font-size:var(--fs-m,15px);box-shadow:0 8px 24px rgba(47,116,192,.4)}" +
      ".st-live{display:none}.st-b .grip{display:none}.st-title .sub span:not(.st-pill),.st-title .sub input{display:none}}" +
      "</style>");
  }

  /* code editor for power users (doif_editor_pro.js) */
  var proLoading = false;
  function proWatch(root) {
    if (!window.fhempyProEditor) {
      if (!proLoading) {
        proLoading = true;
        jQuery.getScript(FW_root + "/fhempy/doif_editor_pro.js", function () { proWatch(root); });
      }
      return;
    }
    fhempyProEditor.setup({
      lang: function () { return S.lang; },
      devices: function () { return S.catalog || []; },
      attrs: DOIF_ATTRS,
      self: function () { return S.rule ? S.rule.name : ""; },
      check: function (text, mode, full, cb) {
        getJSON("check " + b64({ text: text, mode: mode, type: S.rule ? S.rule.type : "DOIF", name: S.rule ? S.rule.name : "", fhem: full }), cb);
      },
      modeOf: function (ta) {
        var $ta = $(ta), code = $ta.attr("data-code");
        if (code === "def") return { mode: S.rule && S.rule.type === "DOIF" ? "doif" : "fhem", full: true };
        if (code === "attrs") return { mode: "attrs" };
        if ($ta.is("[data-perl]")) return { mode: "perl" };
        if ($ta.attr("data-f") === "code") return { mode: "doif" };
        if ($ta.attr("data-pm")) return { mode: $ta.attr("data-pm") };
        return null;
      }
    });
    fhempyProEditor.watch(root);
  }
  function togglePro() {
    if (!S.model || S.model.mode !== "fhem" || S.model.error) return;
    if (!S.pro) {
      getJSON("code " + b64({ model: S.model }), function (data) {
        if (data.error) { toast(data.error); return; }
        S.code = { def: data.def || "", attrs: data.attrs || {} };
        S.pro = true; S.codeEdit = true; S.sel = null;
        try { localStorage.setItem("fhempyDoifPro", "1"); } catch (e) { /* ignore */ }
        renderStudio();
      });
      return;
    }
    var code = readStudioCode();
    // switching the view alone changes nothing: a saved rule stays saved
    var wasDirty = S.dirty;
    getJSON("parse " + b64({ def: code.def, attrs: code.attrs, name: S.rule.name }), function (data) {
      if (!data.model || data.model.error) { toast((data.model && data.model.error) || data.error || t("error")); return; }
      S.model = data.model; S.code = code; S.pro = false; S.codeEdit = false; S.sel = null;
      try { localStorage.setItem("fhempyDoifPro", "0"); } catch (e) { /* ignore */ }
      changed();
      if (!wasDirty) { S.dirty = false; renderStudio(); }
    });
  }

  function renderStudio() {
    var $st = $("#fhempyStudio");
    if (!S.rule) { $st.remove(); $("html").css("overflow", ""); return; }
    if (!$st.length) {
      $st = $('<div class="st" id="fhempyStudio"></div>');
      $("body").append($st);
      bindStudio($st);
      proWatch($st[0]);
    }
    $("html").css("overflow", "hidden");
    var r = S.rule, miss = missingList();
    var h = '<div class="st-top">' +
      '<button class="st-ib" data-s="close" title="' + attr(t("back")) + '">' + icon("back") + "</button>" +
      '<div class="st-title"><input data-meta="alias" value="' + attr(r.attrs.alias || (r.isNew ? "" : r.name)) + '" placeholder="' + attr(t("newAuto")) + '">' +
      '<div class="sub">' + (r.isNew ? "" : '<span>' + esc(r.type) + ' · <button type="button" class="st-rn" data-s="rename" title="' + attr(t("rename")) + '">' + esc(r.name) + icon("edit", "s") + "</button></span>") +
      '<input data-meta="room" list="stRooms" size="' + Math.max(6, roomOf(r.attrs.room).length + 2) + '" value="' + attr(roomOf(r.attrs.room)) + '" placeholder="' + attr(t("room_")) + '"><datalist id="stRooms">' +
      (S.overview.rooms || []).map(function (x) { return '<option value="' + attr(x) + '">'; }).join("") + "</datalist>" +
      (S.dirty ? '<span class="st-pill a">' + esc(t("unsaved")) + "</span>" : r.isNew ? "" : '<span class="st-pill g">' + esc(t("saved")) + "</span>") + "</div></div>" +
      (S.model && S.model.mode === "fhem" && !S.model.error ? '<button class="st-btn sm hide-s' + (S.pro ? " on" : "") + '" data-s="pro" title="' + attr(t("proHelp")) + ' (Ctrl+E)">' + icon("code", "s") + esc(S.pro ? t("proOff") : t("proOn")) + "</button>" : "") +
      '<button class="st-ib hide-s" data-s="undo" title="' + attr(t("undo")) + ' (Ctrl+Z)"' + (S.undo.length ? "" : " disabled") + ">" + icon("undo") + "</button>" +
      '<button class="st-ib hide-s" data-s="redo" title="' + attr(t("redo")) + ' (Ctrl+Y)"' + (S.redo.length ? "" : " disabled") + ">" + icon("redo") + "</button>" +
      (S.model && S.model.mode === "fhem" && !S.model.error && usedDevices().length ? '<button type="button" class="st-ib" data-s="copydevs" title="' + attr(t("copyDevs")) + '">' + icon("copy") + "</button>" : "") +
      (r.isNew ? "" : pausedUntil(r.name) ? '<span class="st-pill a">' + esc(t("pausedUntil", { t: ago(pausedUntil(r.name)) })) + '</span><button type="button" class="st-btn sm" data-s="resume">' + esc(t("resume")) + "</button>" :
        isDisabled() ? "" : '<button type="button" class="st-ib" data-s="pause" title="' + attr(t("pause")) + '">' + icon("pause") + "</button>") +
      (r.isNew ? "" : '<button class="st-tg' + (isDisabled() ? "" : " on") + '" data-s="enable" title="' + attr(isDisabled() ? t("disabled") : t("enabled")) + '"></button>') +
      '<button class="st-btn p" data-s="save"' + (miss.length && S.model && S.model.mode === "fhem" ? ' title="' + attr(t("missing", { n: miss.length })) + '"' : "") + ">" + icon("check", "s") + esc(t("save")) + "</button></div>" +
      '<div class="st-main"><aside class="st-pal' + (S.sheet ? " st-sheet" : "") + '"></aside><main class="st-canvas"></main><aside class="st-insp' + (S.sel && S.phoneInsp ? " st-sheet" : "") + '"></aside></div>' +
      ((S.sheet || (S.sel && S.phoneInsp)) ? '<div class="st-sheetdim" data-s="sheetclose"></div>' : "") +
      (S.model && S.model.mode === "fhem" && !S.model.error ? '<button class="st-fab" data-s="fab">' + icon("plus") + esc(t("phoneAdd")) + "</button>" : "");
    $st.html(h);
    renderPalette(); renderCanvas(); renderInspector();
  }
  function roomOf(room) { return String(room || "").split(",").filter(function (x) { return x && x !== "Automations"; }).join(","); }
  function isDisabled() {
    var a = S.rule.attrs || {}, rd = S.rule.readings || {};
    return (a.disable && a.disable !== "0") || rd.mode === "disabled";
  }
  function phone() { return window.matchMedia && window.matchMedia("(max-width:820px)").matches; }

  /* ------------------------------------------------------------ palette */

  var PAL = [
    ["when", "cmp", "zap"], ["when", "change", "repeat"], ["when", "time", "clock"], ["when", "sun", "sun"], ["when", "every", "repeat"],
    ["when", "range", "range"], ["when", "event", "code"],
    ["only", "ccmp", "filter"], ["only", "crange", "range"], ["only", "presence", "person"], ["only", "code", "code"],
    ["then", "set", "plug"], ["then", "wait", "clock"], ["then", "afterrun", "hist"], ["then", "notify", "msg"], ["then", "setreading", "edit"], ["then", "fhem", "code"], ["then", "perl", "code"],
    ["flow", "case", "flow"], ["flow", "else", "flow"]
  ];
  function palAllowed(zone) {
    if (!S.sheet || S.sheet.z === "any") return true;
    return S.sheet.z === zone || (S.sheet.z === "tree" && (zone === "when" || zone === "only"));
  }
  function renderPalette() {
    var $p = $("#fhempyStudio .st-pal");
    if (!S.model || S.model.mode !== "fhem" || S.model.error) { $p.html('<div class="st-ibody rg-mu">' + esc(t("codeOnly", { t: S.rule.type })) + "</div>"); return; }
    var side = S.side || "blocks", q = (S.palQ || "").toLowerCase(), h = "";
    h += '<div class="st-seg"><a class="' + (side === "blocks" ? "on" : "") + '" data-side="blocks">' + esc(t("st_blocks")) + '</a><a class="' + (side === "devices" ? "on" : "") + '" data-side="devices">' + esc(t("st_devices")) + "</a></div>";
    h += '<div class="st-search">' + icon("search", "s") + '<input data-palq placeholder="' + attr(t("st_search")) + '" value="' + attr(S.palQ || "") + '"></div><div class="st-pl">';
    if (side === "blocks" && !q) {
      var group = "";
      PAL.forEach(function (p) {
        if (!palAllowed(p[0]) && p[0] !== "flow") return;
        if (S.sheet && p[0] === "flow") return;
        if (p[0] !== group) { group = p[0]; h += '<div class="st-gh"><i style="background:var(--' + { when: "amber", only: "sky", then: "green", flow: "violet" }[group] + ')"></i>' + esc(t("g_" + group)) + "</div>"; }
        h += '<div class="st-pi k-' + p[0] + '" draggable="true" data-pal="' + p[0] + ":" + p[1] + '"><div class="ic">' + icon(p[2]) + '</div><div><div class="n">' + esc(t("pal_" + p[1])) +
          '</div><div class="d">' + esc(t("pald_" + p[1])) + "</div></div></div>";
      });
    } else {
      if (q) {
        PAL.forEach(function (p) {
          if ((t("pal_" + p[1]) + " " + t("pald_" + p[1])).toLowerCase().indexOf(q) < 0 || (!palAllowed(p[0]) || (S.sheet && p[0] === "flow"))) return;
          h += '<div class="st-pi k-' + p[0] + '" draggable="true" data-pal="' + p[0] + ":" + p[1] + '"><div class="ic">' + icon(p[2]) + '</div><div><div class="n">' + esc(t("pal_" + p[1])) + '</div><div class="d">' + esc(t("g_" + p[0])) + "</div></div></div>";
        });
      }
      h += devListHtml(q, S.sheet ? S.sheet.slot : "", 'draggable="true" data-paldev');
    }
    $p.html(h + "</div>");
  }
  function devListHtml(q, slot, attrName) {
    var rooms = {}, h = "", list = S.catalog || [], showAll = !slot || S.pickAll;
    list.forEach(function (d) {
      if (d.rule || d.name === S.device) return;
      if (!showAll && !fitsSlot(d, slot)) return;
      if (q && (d.name + " " + d.alias + " " + d.room + " " + d.type).toLowerCase().indexOf(q) < 0) return;
      var room = (d.room || "").split(",")[0] || t("noRoom");
      (rooms[room] = rooms[room] || []).push(d);
    });
    var roomEntry = !slot && (!S.sheet || S.sheet.z !== "then");
    Object.keys(rooms).sort().forEach(function (room) {
      h += '<div class="st-room">' + esc(room) + "</div>";
      if (roomEntry && room !== t("noRoom") && Object.keys(roomKinds(room)).length)
        h += '<div class="st-pi k-when" draggable="true" data-palroom="' + attr(room) + '"><div class="ic">' + icon("home") + '</div><div><div class="n">' +
          esc(t("wholeRoom")) + '</div><div class="d">' + esc(t("wholeRoomD")) + "</div></div></div>";
      rooms[room].slice(0, 150).forEach(function (d) {
        var k = PRESENCE_TYPES.indexOf(d.type) >= 0 ? "presence" : isNotifier(d) ? "notify" : d.kind;
        h += '<div class="st-pi k-dev" ' + attrName + '="' + attr(d.name) + '"><div class="ic">' + icon(k === "presence" ? "person" : k === "notify" ? "msg" : kindIcon(k)) +
          '</div><div><div class="n">' + esc(d.alias || d.name) + '</div><div class="d">' + esc(d.alias ? d.name : d.type) + '</div></div><div class="v">' + esc(d.state) + "</div></div>";
      });
    });
    if (slot && !S.pickAll) h += '<div class="st-room"></div><span class="st-chip" data-s="pickall">' + esc(t("showAll")) + "</span>";
    if (!S.catalog) return '<div class="rg-mu" style="padding:12px 4px">' + esc(t("loadingDevices")) + "</div>";
    return h || '<div class="rg-mu" style="padding:12px 4px">' + esc(t(q ? "noMatch" : "noDevices")) + "</div>";
  }

  /* ------------------------------------------------------------- canvas */

  function liveHtml(l) {
    var lv = l._live;
    if (!lv || l.t === "code") return "";
    var cur = lv.current !== null && lv.current !== undefined ? String(lv.current) : "";
    if (lv.result === null || lv.result === undefined) return cur ? '<span class="st-live">' + esc(cur) + "</span>" : "";
    return '<span class="st-live ' + (lv.result ? "y" : "n") + '" title="' + attr(lv.result ? t("trueNow") : t("falseNow")) + '"><i></i>' + esc(cur ? vword(cur).slice(0, 24) : "") + "</span>";
  }
  function blockHtml(sel, iconName, P, missing, live) {
    var s = attr(JSON.stringify(sel));
    return '<div class="st-b st-item' + (sameSel(sel, S.sel) ? " sel" : "") + (missing ? " miss" : "") + '" draggable="true" data-sel="' + s + '" data-idx="' + (sel.i !== undefined ? sel.i : sel.flat) + '">' +
      '<div class="ic">' + icon(iconName) + '</div><div class="tx">' + partsHtml(P) + "</div>" + (live || "") +
      '<button class="st-ib st-bdel" data-s="itemdel" data-sel="' + s + '" title="' + attr(t("remove")) + '">' + icon("x", "s") + "</button>" +
      '<span class="grip">' + icon("grip", "s") + "</span></div>";
  }
  function zoneHtml(ci, z, items, join) {
    var h = "";
    items.forEach(function (l, i) {
      if (i > 0) h += '<div class="st-join"><button data-s="join" data-ci="' + ci + '" data-z="' + z + '">' + esc(t(join === "or" ? "s_or" : "s_and")) + "</button></div>";
      h += blockHtml({ ci: ci, z: z, i: i }, leafIcon(l), leafParts(l), leafMissing(l), liveHtml(l));
    });
    return h;
  }
  function treeHtml(ci, node, path) {
    if (!isGroup(node)) return blockHtml({ ci: ci, z: "tree", path: path }, leafIcon(node), leafParts(node), leafMissing(node), liveHtml(node)).replace('data-idx="undefined"', 'data-idx="' + path.join(".") + '"');
    var h = '<div class="st-tree ' + node.t + '"><div class="hd">' + (node.not ? esc(t("not")) + " · " : "") + '<button data-s="treejoin" data-ci="' + ci + '" data-path="' + attr(JSON.stringify(path)) + '">' +
      esc(node.t === "or" ? t("oneOf") : t("allOf")) + "</button>" + (path.length ? '<button data-s="treedel" data-ci="' + ci + '" data-path="' + attr(JSON.stringify(path)) + '">' + icon("x", "s") + "</button>" : "") + "</div>";
    node.items.forEach(function (it, k) { h += treeHtml(ci, it, path.concat([k])); });
    h += '<div class="st-row" style="margin:4px 0"><span class="st-chip" data-s="treeadd" data-ci="' + ci + '" data-path="' + attr(JSON.stringify(path)) + '">' + icon("plus", "s") + esc(t("addLeaf")) +
      '</span><span class="st-chip" data-s="treegroup" data-ci="' + ci + '" data-path="' + attr(JSON.stringify(path)) + '">' + icon("plus", "s") + esc(t("addGroup2")) + "</span></div>";
    return h + "</div>";
  }
  function wayMenuHtml(ci, target) {
    var wm = S.wayMenu;
    if (!wm || wm.ci !== ci || wm.w !== target) return "";
    var kinds = target === "all" ? ["cmp", "range"] : ["time", "sun", "cmp", "range"];
    return '<div class="st-wmenu">' + kinds.map(function (k) {
      return '<button data-s="waypick" data-ci="' + ci + '" data-w="' + target + '" data-k="' + k + '">' + icon(k === "time" ? "clock" : k === "sun" ? "sun" : k === "range" ? "range" : "zap", "s") + esc(t("wk_" + k)) + "</button>";
    }).join("") + "</div>";
  }
  function waysHtml(ci, w) {
    function lk(P) {
      var groups = [];
      P.forEach(function (p) {
        var g = groups[groups.length - 1];
        if (g && g.x && g.x === p.x2) g.p.push(p);
        else groups.push({ x: p.x2, p: [p] });
      });
      return groups.map(function (g) {
        var inner = partsHtml(g.p);
        if (!g.x) return inner;
        var sel = { ci: ci, z: "tree", path: g.x.path };
        return '<span class="st-lf st-item' + (sameSel(sel, S.sel) ? " sel" : "") + (leafMissing(g.x.l) ? " miss" : "") + '" data-sel="' + attr(JSON.stringify(sel)) + '">' + inner +
          '<i class="st-lx" data-s="itemdel" data-sel="' + attr(JSON.stringify(sel)) + '" title="' + attr(t("remove")) + '">' + icon("x", "s") + "</i></span>";
      }).join(" ");
    }
    function leaves(list, join) {
      var P = [];
      list.forEach(function (x, i) {
        if (i) P.push({ c: "op", x: t(join) });
        leafParts(x.l).forEach(function (p) { p.x2 = x; P.push(p); });
      });
      return P;
    }
    var h = '<div class="st-z z-when" data-zone="' + ci + '|tree"><div class="st-zl"><b>' + esc(ci ? t("z_elseif") : t("z_when")) + "</b><span>" +
      esc(w.rows.length > 1 ? t("ways_") : t("z_whenSub")) + '</span><span class="st-chip st-zr" data-s="treeedit" data-ci="' + ci + '">' + icon("edit", "s") + esc(t("editLogic")) + "</span></div>";
    w.rows.forEach(function (r, i) {
      if (i) h += '<div class="st-join"><span>' + esc(t("s_or")) + "</span></div>";
      var first = (r.starts[0] || r.states[0] || {}).l || {}, P = [];
      if (r.starts.length) {
        P = startParts(r.starts);
        if (r.states.length) P = P.concat([{ c: "op", x: "· " + t("s_when") }]).concat(leaves(r.states, "s_and"));
      } else P = [{ c: "op", x: t("s_soon") }].concat(leaves(r.states, "s_and"));
      if (P.length && P[0].c === "op") P[0] = { c: P[0].c, x: cap(P[0].x), x2: P[0].x2 };
      h += '<div class="st-b st-way"><div class="ic">' + icon(leafIcon(first)) + '</div><div class="tx">' + lk(P) + "</div>" +
        '<button class="st-ib st-wplus" data-s="waymenu" data-ci="' + ci + '" data-w="' + i + '" title="' + attr(t("wayAdd")) + '">' + icon("plus", "s") + "</button>" +
        '<button class="st-ib st-wplus" data-s="waydel" data-ci="' + ci + '" data-w="' + i + '" title="' + attr(t("wayDel")) + '">' + icon("trash", "s") + "</button></div>" + wayMenuHtml(ci, String(i));
    });
    h += '<div class="st-add" data-s="waymenu" data-ci="' + ci + '" data-w="new">' + icon("plus", "s") + esc(t("wayNew")) + "</div>" + wayMenuHtml(ci, "new") + "</div>";
    h += '<div class="st-z z-only"><div class="st-zl"><b>' + esc(t("z_only")) + "</b><span>" + esc(t("allCases")) + "</span></div>";
    w.common.forEach(function (x, i) {
      if (i) h += '<div class="st-join"><span>' + esc(t("s_and")) + "</span></div>";
      h += blockHtml({ ci: ci, z: "tree", path: x.path }, leafIcon(x.l), leafParts(x.l), leafMissing(x.l), liveHtml(x.l)).replace(' draggable="true"', "");
    });
    h += '<div class="st-add" data-s="waymenu" data-ci="' + ci + '" data-w="all">' + icon("plus", "s") + esc(t("allAdd")) + "</div>" + wayMenuHtml(ci, "all") + "</div>";
    return h;
  }
  function renderCanvas() {
    var $c = $("#fhempyStudio .st-canvas"), m = S.model, h = '<div class="st-cw">';
    if (!$c.length) return;
    if (S.pro && m && m.mode === "fhem" && !m.error) {
      $c.html(h + '<div class="st-hint info">' + icon("code") + "<span>" + esc(t("proIntro")) + "</span></div>" + codeEditorHtml(true) + "</div>");
      return;
    }
    if (!m || m.mode !== "fhem" || m.error) {
      if (m && m.error) h += '<div class="st-hint err">' + esc(m.error) + "</div>";
      if (m && m.mode === "perl") h += perlHtml();
      else h += codeEditorHtml(true);
      $c.html(h + "</div>");
      return;
    }
    var miss = missingList();
    if (miss.length) h += '<div class="st-guide">' + icon("wand") + "<span style=\"flex:1\">" + esc(t(miss.length === 1 ? "missing1" : "missing", { n: miss.length })) + '</span><button class="st-btn sm" data-s="nextmiss">' + esc(t("next")) + " →</button></div>";
    var words = sentence();
    if (words) h += '<div class="st-words">' + icon("info") + "<div><b>" + esc(t("inWords")) + "</b>" + esc(words) + "</div></div>";
    var now = S.now || {};
    m.cases.forEach(function (c, ci) {
      var isElse = ci > 0 && !c.cond;
      if (ci > 0) h += '<div class="st-conn">' + esc(isElse ? t("z_else") : t("z_elseif")) + "</div>";
      h += '<div class="st-case' + (now.case === ci ? " act" : "") + (S.sel && S.sel.z === "case" && S.sel.ci === ci ? " csel" : "") + '" data-ci="' + ci + '">';
      h += '<div class="st-ch"><span class="no">' + (ci + 1) + '</span><input data-comment="' + ci + '" placeholder="' + attr(t("caseName")) + '" value="' + attr(c.comment || "") + '">' +
        (now.case === ci ? '<span class="st-pill g">' + esc(t("whatNow")) + "</span>" : "") +
        '<button class="st-ib" data-s="casesel" data-ci="' + ci + '" title="' + attr(t("caseOpts")) + '">' + icon("more") + "</button></div>";
      if (isElse) {
        h += '<div class="st-z z-else"><div class="st-zl"><b>' + esc(t("z_else")) + "</b><span>" + esc(t("z_elseSub")) + "</span></div></div>";
      } else {
        var sp = splitCond(c.cond);
        if (sp.ok && !c._tree) {
          h += '<div class="st-z z-when" data-zone="' + ci + '|when"><div class="st-zl"><b>' + esc(ci ? t("z_elseif") : t("z_when")) + "</b><span>" + esc(t("z_whenSub")) + "</span></div>" +
            zoneHtml(ci, "when", sp.when, sp.wj) + '<div class="st-add' + (!sp.when.length && !sp.only.length ? " miss" : "") + '" data-s="add" data-ci="' + ci + '" data-z="when">' + icon("plus", "s") + esc(t((phone() ? "tap_" : "drop_") + "when")) + "</div>" +
            (sp.when.length ? '<div class="st-wnew" data-s="waymenu" data-ci="' + ci + '" data-w="new">' + icon("plus", "s") + esc(t("wayNew")) + "</div>" + wayMenuHtml(ci, "new") : "") + "</div>";
          h += '<div class="st-z z-only" data-zone="' + ci + '|only"><div class="st-zl"><b>' + esc(t("z_only")) + "</b><span>" + esc(t("z_onlySub")) + "</span></div>" +
            zoneHtml(ci, "only", sp.only, sp.oj) + '<div class="st-add" data-s="add" data-ci="' + ci + '" data-z="only">' + icon("plus", "s") + esc(t((phone() ? "tap_" : "drop_") + "only")) + "</div></div>";
        } else {
          var ways = c._treeEdit ? null : caseWays(c.cond);
          if (ways) h += waysHtml(ci, ways);
          else {
            h += '<div class="st-z z-when" data-zone="' + ci + '|tree"><div class="st-zl"><b>' + esc(ci ? t("z_elseif") : t("z_when")) + "</b><span>" + esc(t("logicTree")) + "</span>" +
              (c._treeEdit ? '<span class="st-chip st-zr" data-s="treeedit" data-ci="' + ci + '">' + esc(t("overview_")) + "</span>" : "") + "</div>" +
              treeHtml(ci, isGroup(c.cond) ? c.cond : { t: "and", items: c.cond ? [c.cond] : [] }, []) + "</div>";
          }
        }
      }
      h += '<div class="st-z z-then" data-zone="' + ci + '|then"><div class="st-zl"><b>' + esc(t("z_then")) + "</b></div><div class=\"st-steps\">";
      flatSteps(c).forEach(function (it, flat) {
        if (it.type === "wait") {
          var wsel = { ci: ci, z: "wait", bi: it.bi };
          var w0 = waitWords(c.blocks[it.bi].wait) === t("noWaitLabel");
          h += '<div class="st-w st-item' + (w0 ? " zero" : "") + (sameSel(wsel, S.sel) ? " sel" : "") + '" data-sel="' + attr(JSON.stringify(wsel)) + '" data-idx="' + flat + '">' +
            (w0 ? icon("down", "s") + esc(t("thenDirect")) : icon(resetwait() ? "hist" : "clock", "s") + esc(t("s_wait", { t: waitWords(c.blocks[it.bi].wait) })) + (resetwait() ? '<span class="st-tag">' + esc(t("afterrunTag")) + "</span>" : "")) + "</div>";
        } else {
          var cm = c.blocks[it.bi].cmds[it.k];
          h += blockHtml({ ci: ci, z: "then", bi: it.bi, k: it.k, flat: flat }, cmdIcon(cm), cmdParts(cm), cmdMissing(cm), "");
        }
      });
      if (!hasCmd(c)) h += '<div class="st-empty">' + icon("check", "s") + "<span><b>" + esc(t("emptyThen")) + "</b> " + esc(t(isElse ? "emptyThenElse" : "emptyThenCase")) + "</span></div>";
      h += '</div><div class="st-add" data-s="add" data-ci="' + ci + '" data-z="then">' + icon("plus", "s") + esc(t((phone() ? "tap_" : "drop_") + "then")) + "</div></div></div>";
    });
    var hasElse = m.cases.length > 1 && !m.cases[m.cases.length - 1].cond;
    h += '<div class="st-more"><button class="st-btn sm" data-s="addcase">' + icon("plus", "s") + esc(t("pal_case")) + "</button>" +
      (hasElse ? "" : '<button class="st-btn sm" data-s="addelse">' + icon("plus", "s") + esc(t("pal_else")) + "</button>") +
      (hasElse || !oppositeCmds().length ? "" : '<button class="st-btn sm" data-s="addopposite" title="' + attr(t("oppositeHelp")) + '">' + icon("flow", "s") + esc(t("oppositeBtn", { a: oppositeCmds().map(function (x) { return partsText(cmdParts(x)); }).join(", ") })) + "</button>") + "</div>";
    $c.html(h + "</div>");
  }
  function perlHtml() {
    var h = '<div class="st-hint info">' + icon("info") + "<span>" + esc(t("perlBlocks")) + "</span></div>";
    S.model.blocks.forEach(function (b, i) {
      h += '<div class="st-case" style="margin-bottom:12px"><div class="st-ch"><span class="no">' + (i + 1) + "</span><b>" + esc(b.name || t("block") + " " + (i + 1)) + '</b></div><div class="st-z"><textarea data-perl="' + i + '" rows="7">' + esc(b.code) + "</textarea></div></div>";
    });
    return h;
  }
  function codeAttrsText(attrs, onlyDoif) {
    return Object.keys(attrs || {}).filter(function (k) { return attrs[k] !== null && attrs[k] !== "" && (!onlyDoif || DOIF_ATTRS.indexOf(k) >= 0); })
      .map(function (k) { return k + " " + attrs[k]; }).join("\n");
  }
  function codeEditorHtml(big) {
    var code = S.code || { def: "", attrs: {} };
    return '<div class="st-case"><div class="st-z"><div class="rg-mu rg-small" style="margin-bottom:8px">' + esc(t("codeHelp")) + '</div><textarea data-code="def" rows="' + (big ? 16 : 10) + '">' + esc(code.def) +
      '</textarea><div class="st-f" style="margin-top:10px"><label>' + esc(t("attrsT")) + '</label><textarea data-code="attrs" rows="5">' + esc(codeAttrsText(code.attrs, S.rule.type === "DOIF")) + "</textarea></div>" +
      (S.rule.type === "DOIF" ? '<button class="st-btn sm" data-s="applycode">' + esc(t("applyCode")) + "</button>" : "") + "</div></div>";
  }

  /* ---------------------------------------------------------- inspector */

  function renderInspector() {
    var $i = $("#fhempyStudio .st-insp");
    if (!$i.length) return;
    var o = S.sel ? selObj(S.sel) : null, h = "";
    if (o && S.sel.z === "case") h = caseInspector(S.sel.ci);
    else if (o && S.sel.z === "wait") h = waitInspector(o);
    else if (o && S.sel.z === "then") h = cmdInspector(o);
    else if (o && !isGroup(o)) h = leafInspector(o);
    else {
      S.sel = null;
      var tabs = S.model && S.model.mode === "fhem" && !S.model.error ? (S.pro ? ["test", "settings", "versions"] : ["test", "settings", "code", "versions"]) : ["versions"];
      if (tabs.indexOf(S.insp) < 0) S.insp = tabs[0];
      h = '<div class="st-tabs">' + tabs.map(function (k) { return '<a class="' + (S.insp === k ? "on" : "") + '" data-insp="' + k + '">' + esc(t(k === "test" ? "test" : k === "settings" ? "settings" : k === "code" ? "code_" : "versions_")) + "</a>"; }).join("") + "</div>";
      h += '<div class="st-ibody">' + (S.insp === "test" ? testPanel() : S.insp === "settings" ? settingsPanel() : S.insp === "code" ? codePanel() : versionsPanel()) + "</div>";
      if (!phone()) h += '<div class="st-kb">' + esc(t("keys")) + "</div>";
    }
    $i.html(h);
    if (S.pick && S.pickFocus) { $i.find("[data-pickq]").focus(); S.pickFocus = false; }
  }
  function ihead(title, deletable) {
    return '<div class="st-ih"><h3>' + esc(title) + '</h3><div class="st-ib2">' +
      (deletable ? '<button class="st-ib" data-s="dup" title="' + attr(t("dup")) + ' (Ctrl+D)">' + icon("copy", "s") + '</button><button class="st-ib" data-s="del" title="' + attr(t("remove")) + ' (Del)">' + icon("trash", "s") + "</button>" : "") +
      '<button class="st-ib" data-s="desel" title="' + attr(t("done")) + '">' + icon("x", "s") + "</button></div></div>";
  }
  function devField(dev, slot) {
    if (S.pick || !dev) {
      var q = S.pickQ || "";
      return '<div class="st-f st-fpick"><label>' + esc(slot ? t("slot_" + slot) : t("device")) + '</label><div class="st-search" style="margin:0">' + icon("search", "s") + '<input data-pickq placeholder="' + attr(t("search")) + '" value="' + attr(q) + '"></div>' +
        (slot && !S.pickAll ? '<div class="rg-mu rg-small" style="margin:6px 2px 0">' + esc(t("suitable")) + "</div>" : "") +
        '<div class="st-dl">' + devListHtml(q.toLowerCase(), slot, "data-pickdev") + "</div></div>";
    }
    var d = devInfo(dev), k = devKind(dev);
    return '<div class="st-f"><label>' + esc(t("device")) + '</label><div class="st-dsel" data-s="repick"><div class="ic">' + icon(k === "presence" ? "person" : k === "notify" ? "msg" : kindIcon(k)) + '</div><div><div class="n">' +
      esc(devLabel(dev)) + '</div><div class="d">' + esc(dev + (d ? " · " + d.state : "")) + '</div></div><span class="c">' + esc(t("change_")) + "</span></div></div>";
  }
  function chipsHtml(name, list, current, labels) {
    return '<div class="st-chips">' + list.map(function (v) {
      return '<span class="st-chip' + (String(v) === String(current) ? " on" : "") + '" data-' + name + '="' + attr(v) + '">' + esc(labels ? labels(v) : v) + "</span>";
    }).join("") + "</div>";
  }
  function leafInspector(l) {
    var inWhen = S.sel.z === "when" || (S.sel.z === "tree" && !l.check), h = ihead(inWhen ? t("g_when") : t("g_only"), true) + '<div class="st-ibody">';
    var rvi = roomValue(l.dev, l.reading);
    if (LEAF_DEV.indexOf(l.t) >= 0 && rvi && !S.pick) {
      h += '<div class="st-f"><label>' + esc(t("wholeRoom")) + '</label><div class="st-dsel" data-s="repick"><div class="ic">' + icon("home") + '</div><div><div class="n">' +
        esc(roomTitle(rvi)) + '</div><div class="d">' + esc((rvi.members || []).map(devLabel).join(", ") || t("roomNone")) + '</div></div><span class="c">' + esc(t("change_")) + "</span></div></div>";
    } else if (LEAF_DEV.indexOf(l.t) >= 0) {
      h += devField(l.dev, l._slot);
    }
    if (LEAF_DEV.indexOf(l.t) >= 0) {
      if (!l.dev || S.pick) return h + "</div>";
      var d = devInfo(l.dev), readings = ["state"].concat(Object.keys((d && d.readings) || {}).filter(function (r) { return r !== "state"; }).sort());
      if (l.dev === S.device) readings = readingOptionsList();
      if (l.t !== "event" && !rvi) {
        h += '<div class="st-f"><label>' + esc(t("what")) + '</label><select data-f="reading">' + readings.map(function (r) {
          var cur = d && d.readings ? d.readings[r] : "";
          return '<option value="' + attr(r) + '"' + (r === (l.reading || "state") ? " selected" : "") + ">" + esc(r === "state" ? t("stateR") : r) + (cur !== undefined && cur !== "" ? " · " + esc(String(cur).slice(0, 24)) : "") + "</option>";
        }).join("") + "</select></div>";
      }
      var numeric = l.t === "cmp" ? (l.value && l.value.k === "number") || numericReading(l.dev, l.reading) : false;
      var ops = numeric ? [">", "<", "==", "!=", ">=", "<="] : ["eq", "ne", "=~"];
      var opNow = l.t === "change" ? "change" : l.t === "event" ? "event" : l.op;
      h += '<div class="st-f"><label>' + esc(t("compare")) + "</label>" + chipsHtml("op", ops.concat(["change"]), opNow, function (o) { return o === "change" ? t("s_changes") : OPS[S.lang][o] || o; }) + "</div>";
      if (l.t === "cmp") {
        var vals = knownValues(l.dev, l.reading), vtext = l.value ? (l.value.k === "reading" ? valueRef(l.value) : l.value.v) : "";
        var co = (l.calc && l.calc.op) || "";
        h += '<div class="st-f"><label>' + esc(t("calcQ")) + '</label><div class="st-row"><select class="st-in" data-f="calcop" style="width:auto">' +
          ["", "+", "-", "*", "/"].map(function (o) { return '<option value="' + attr(o) + '"' + (o === co ? " selected" : "") + ">" + esc(o ? CALC_SIGNS[o] : t("calcNone")) + "</option>"; }).join("") +
          '</select><input class="st-in" data-f="calcv" inputmode="decimal" value="' + attr(l.calc ? l.calc.v : "") + '"' + (co ? "" : " disabled") + ' style="flex:1"></div></div>';
        h += '<div class="st-f"><label>' + esc(t("valueQ")) + "</label>" + (vals.length && !numeric ? chipsHtml("val", vals, vtext, vword) + '<div style="height:8px"></div>' : "") +
          '<input class="st-in" data-f="value" value="' + attr(vtext) + '"' + (numeric ? ' inputmode="decimal"' : "") + "></div>";
      }
      if (l.t === "event") h += '<div class="st-f"><label>' + esc(t("valueQ")) + ' (regex)</label><input class="st-in" data-f="regex" value="' + attr(l.regex || "") + '"></div>';
    } else if (l.t === "time") {
      h += timeFields("at", l.at, true) + daysField(l.days);
    } else if (l.t === "range") {
      h += '<div class="st-f"><label>' + esc(t("whenFrom")) + "</label>" + timeFields("from", l.from, false) + '</div><div class="st-f"><label>' + esc(t("whenTo")) + "</label>" + timeFields("to", l.to, false) + "</div>" + daysField(l.days);
    } else if (l.t === "every") {
      var ev = l.every && l.every.k === "clock" ? l.every.v : "";
      h += '<div class="st-f"><label>' + esc(t("every_")) + "</label>" + chipsHtml("every", ["00:05", "00:15", "00:30", "01:00", "02:00"], ev, function (v) { return timeWords({ k: "clock", v: v, _interval: 1 }); }) +
        '<div style="height:8px"></div><input class="st-in" data-f="every" value="' + attr(ev) + '" placeholder="HH:MM"></div>' + daysField(l.days);
    } else {
      h += '<div class="st-f"><label>' + esc(t("k_code")) + '</label><textarea data-f="code" rows="5">' + esc(l.text || "") + "</textarea></div>";
    }
    if (["cmp", "change", "event", "range", "agg"].indexOf(l.t) >= 0 && S.sel.z !== "tree") {
      h += '<div class="st-sw" data-s="trigswitch"><div class="t"><b>' + esc(t("trigOn")) + "</b><span>" + esc(t("trigOnSub")) + '</span></div><button class="st-tg' + (inWhen ? " on" : "") + '"></button></div>';
    } else if (S.sel.z === "tree" && ["cmp", "change", "event", "range", "time", "agg"].indexOf(l.t) >= 0) {
      h += '<div class="st-sw" data-s="trigflip"><div class="t"><b>' + esc(t("trigOn")) + "</b><span>" + esc(t("trigOnSub")) + '</span></div><button class="st-tg' + (!l.check ? " on" : "") + '"></button></div>';
    }
    h += '<div class="st-sw" data-s="negate"><div class="t"><b>' + esc(t("negate")) + '</b></div><button class="st-tg' + (l.not ? " on" : "") + '"></button></div>';
    if (l._live) h += '<div class="st-hint ' + (l._live.result ? "ok" : "info") + '">' + esc(l._live.result ? t("trueNow") : l._live.result === false ? t("falseNow") : t("current")) + (l._live.current !== null && l._live.current !== undefined ? ": " + esc(String(l._live.current)) : "") + "</div>";
    return h + "</div>";
  }
  function readingOptionsList() {
    var names = [];
    (S.overview.values || []).forEach(function (v) { names.push(v.name); });
    (S.overview.inputs || []).forEach(function (v) { names.push(v.name); });
    (S.overview.room_values || []).forEach(function (v) { names.push(v.name); });
    return names.length ? names : ["state"];
  }
  function timeFields(key, tm, withSun) {
    tm = tm || { k: "clock", v: "07:00" };
    var kind = tm.k === "sun" ? tm.event : tm.k;
    var h = (withSun ? '<div class="st-f" style="margin:0"><label>' + esc(t("clock_")) + "</label></div>" : "") + (true ? chipsHtml("tk-" + key, ["clock", "sunrise", "sunset"], kind, function (k) { return t(k + "_"); }) : "") + '<div style="height:8px"></div>';
    if (tm.k === "sun") {
      var off = Math.round((tm.offset || 0) / 60);
      h += '<div class="st-row"><input type="range" min="-120" max="120" step="5" data-off="' + key + '" value="' + off + '" style="flex:1"><b style="width:70px;text-align:right">' + (off > 0 ? "+" : "") + off + " " + esc(t("minShort")) + "</b></div>";
    } else if (tm.k === "clock") h += '<input class="st-in" type="time" data-clock="' + key + '" value="' + attr(tm.v.length === 4 ? "0" + tm.v : tm.v.slice(0, 5)) + '">';
    else h += '<input class="st-in" data-raw="' + key + '" value="' + attr(tm.k === "reading" ? "[" + tm.dev + ":" + tm.reading + "]" : tm.v || "") + '">';
    return h;
  }
  function daysField(days) {
    var set = String(days || "").replace(/[^0-9]/g, "");
    var opts = [1, 2, 3, 4, 5, 6, 0];
    return '<div class="st-f"><label>' + esc(t("days")) + '</label><div class="st-chips">' +
      '<span class="st-chip' + (!set ? " on" : "") + '" data-days="">' + esc(t("anyDay")) + "</span>" +
      '<span class="st-chip' + (set === "8" ? " on" : "") + '" data-days="8">' + esc(t("workday")) + "</span>" +
      '<span class="st-chip' + (set === "7" ? " on" : "") + '" data-days="7">' + esc(t("weekend")) + "</span></div><div style=\"height:6px\"></div><div class=\"st-chips\">" +
      opts.map(function (n) { return '<span class="st-chip' + (set.length && set !== "7" && set !== "8" && set.indexOf(String(n)) >= 0 ? " on" : "") + '" data-day="' + n + '">' + esc(DAYNAMES[S.lang][n]) + "</span>"; }).join("") + "</div></div>";
  }
  function cmdInspector(c) {
    var notify = c.t === "set" && (devKind(c.dev) === "notify" || c._slot === "notify");
    var h = ihead(notify ? t("pal_notify") : c.t === "set" ? t("pal_set") : c.t === "setreading" ? t("pal_setreading") : c.t === "perl" ? t("pal_perl") : t("pal_fhem"), true) + '<div class="st-ibody">';
    if (c.t === "set") {
      h += devField(c.dev, c._slot || (notify ? "notify" : ""));
      if (!c.dev || S.pick) return h + "</div>";
      var d = devInfo(c.dev), sets = d ? d.sets : [];
      if (notify) {
        h += '<div class="st-f"><label>' + esc(t("msgText")) + '</label><textarea data-f="args" rows="3" style="font-family:inherit;font-size:var(--fs-m,14px)">' + esc(c.args || "") + "</textarea></div>";
        var refs = [];
        S.model.cases.forEach(function (cs) { walkLeaves(cs.cond, function (l) { if (l.dev && LEAF_DEV.indexOf(l.t) >= 0) refs.push("[" + l.dev + (l.reading ? ":" + l.reading : "") + "]"); }); });
        refs = refs.filter(function (v, i) { return refs.indexOf(v) === i; }).slice(0, 6);
        if (refs.length) h += '<div class="st-f"><label>' + esc(t("insertValue")) + "</label>" + chipsHtml("ins", refs, "", function (v) { var p = v.slice(1, -1).split(":"); return devLabel(p[0]) + (p[1] ? " · " + p[1] : ""); }) + "</div>";
      } else {
        var main = sets.map(function (s) { return s.cmd; }).filter(function (s) { return ["on", "off", "toggle", "up", "down", "open", "close", "stop"].indexOf(s) >= 0; });
        var rest = sets.map(function (s) { return s.cmd; }).filter(function (s) { return main.indexOf(s) < 0; });
        if (!main.length && !rest.length) main = ["on", "off"];
        h += '<div class="st-f"><label>' + esc(t("cmdQ")) + "</label>" + chipsHtml("cmd", main, c.cmd, function (v) { return cmdWords({ cmd: v }); }) +
          (rest.length ? '<div style="height:8px"></div><select data-f="cmd"><option value="">' + esc(t("custom")) + "…</option>" + rest.map(function (s) { return '<option value="' + attr(s) + '"' + (s === c.cmd ? " selected" : "") + ">" + esc(s) + "</option>"; }).join("") + "</select>" : "") + "</div>";
        var spec = sets.filter(function (s) { return s.cmd === c.cmd; })[0];
        if (spec && spec.options && spec.options !== "noArg") {
          var o = spec.options, sl = o.match(/^slider,(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)/);
          if (sl) h += '<div class="st-f"><label>' + esc(t("argQ")) + '</label><div class="st-row"><input type="range" data-f="argr" min="' + sl[1] + '" max="' + sl[3] + '" step="' + sl[2] + '" value="' + attr(c.args || sl[1]) + '" style="flex:1"><input class="st-in" data-f="args" value="' + attr(c.args) + '" style="width:80px"></div></div>';
          else if (!/^(textField|colorpicker|time|knob)/.test(o)) h += '<div class="st-f"><label>' + esc(t("argQ")) + "</label>" + chipsHtml("arg", o.split(",").slice(0, 24), c.args) + "</div>";
          else h += '<div class="st-f"><label>' + esc(t("argQ")) + '</label><input class="st-in" data-f="args" value="' + attr(c.args) + '"></div>';
        } else if (c.args || (spec && !spec.options)) h += '<div class="st-f"><label>' + esc(t("argQ")) + '</label><input class="st-in" data-f="args" value="' + attr(c.args) + '"></div>';
      }
    } else if (c.t === "setreading") {
      h += '<div class="st-f"><label>' + esc(t("device")) + '</label><input class="st-in" data-f="srdev" value="' + attr(c.dev) + '"></div><div class="st-f"><label>' + esc(t("reading")) + '</label><input class="st-in" data-f="srreading" value="' + attr(c.reading) + '"></div>' +
        '<div class="st-f"><label>' + esc(t("valueQ")) + '</label><input class="st-in" data-f="srvalue" value="' + attr(c.value) + '"></div>';
    } else h += '<div class="st-f"><label>' + esc(c.t === "perl" ? t("k_perl") : t("k_fhem")) + '</label><textarea data-f="text" data-pm="' + (c.t === "perl" ? "perl" : "fhem") + '" rows="6">' + esc(c.text || "") + "</textarea></div>";
    return h + "</div>";
  }
  function waitInspector(b) {
    var w = String(b.wait || ""), h = ihead(t("pal_wait"), true) + '<div class="st-ibody"><div class="st-f"><label>' + esc(t("waitFor")) + "</label>" +
      chipsHtml("wait", ["10", "30", "60", "180", "300", "600", "1800", "3600"], w, waitWords) + "</div>";
    var unit = "min", num = "";
    if (/^\d+$/.test(w)) { var s = parseInt(w, 10); if (s % 3600 === 0 && s) { unit = "h"; num = s / 3600; } else if (s % 60 === 0) { num = s / 60; } else { unit = "s"; num = s; } }
    h += '<div class="st-f"><label>' + esc(t("custom")) + '</label><div class="st-row"><input class="st-in" type="number" min="0" data-f="waitn" value="' + attr(num) + '" style="flex:1"><select data-f="waitu" style="width:100px">' +
      [["s", t("secShort")], ["min", t("minShort")], ["h", t("hShort")]].map(function (u) { return '<option value="' + u[0] + '"' + (u[0] === unit ? " selected" : "") + ">" + esc(u[1]) + "</option>"; }).join("") + "</select></div></div>";
    var vals = (S.overview.values || []).filter(function (v) { return ["min", "h", "s"].indexOf(v.unit) >= 0; });
    if (vals.length) {
      h += '<div class="st-f"><label>' + esc(t("computed")) + '</label><select data-f="waitv"><option value="">–</option>' + vals.map(function (v) {
        var ref = "[" + S.device + ":" + v.name + (v.unit === "s" ? "" : "_s") + "]";
        return '<option value="' + attr(ref) + '"' + (ref === w ? " selected" : "") + ">" + esc(v.title || v.name) + "</option>";
      }).join("") + "</select></div>";
    }
    h += '<div class="st-f"><label>' + esc(t("code")) + '</label><input class="st-in" data-f="waitraw" value="' + attr(/^\d*$/.test(w) ? "" : w) + '" placeholder="[device:reading]"></div>';
    h += '<div class="st-sw" data-s="attrtoggle" data-attr="do" data-on="resetwait"><div class="t"><b>' + esc(t("pal_afterrun")) + "</b><span>" + esc(t("afterrunInfo")) + '</span></div><button class="st-tg' + (resetwait() ? " on" : "") + '"></button></div>';
    return h + "</div>";
  }
  function caseInspector(ci) {
    var m = S.model, c = m.cases[ci], a = c.attrs || {}, h = ihead(t("case_", { n: ci + 1 }), m.cases.length > 1) + '<div class="st-ibody">';
    h += '<div class="st-row" style="margin-bottom:14px">' + (ci > 0 ? '<button class="st-btn sm" data-s="caseup">' + icon("up", "s") + esc(t("moveUp")) + "</button>" : "") +
      (ci < m.cases.length - 1 ? '<button class="st-btn sm" data-s="casedown">' + icon("down", "s") + esc(t("moveDown")) + "</button>" : "") +
      (S.rule.isNew ? "" : '<button class="st-btn sm" data-s="run">' + icon("play", "s") + esc(t("runCase")) + "</button>") + "</div>";
    if (c.cond) {
      var sp = splitCond(c.cond);
      h += '<div class="st-sw" data-s="treeview"><div class="t"><b>' + esc(t("logicTree")) + "</b><span>" + esc(sp.ok ? "" : t("treeHint")) + '</span></div><button class="st-tg' + (c._tree || !sp.ok ? " on" : "") + '"' + (sp.ok ? "" : " disabled") + "></button></div>";
    }
    h += '<div class="st-f"><label>' + esc(t("caseOpts")) + "</label>";
    CASE_Q.forEach(function (k) {
      h += '<div class="st-q"><span>' + esc(t("q_" + k)) + '</span><input class="st-in" data-cattr="' + k + '" value="' + attr(a[k] || "") + '"></div>';
    });
    return h + "</div></div>";
  }
  var CASE_Q = ["repeatsame", "cmdpause", "waitsame", "waitdel", "cmdState"];
  var DOIF_ATTRS = ["do", "checkall", "initialize", "selftrigger", "timerevent", "timerWithWait", "notexist", "checkReadingEvent", "addStateEvent", "startup", "state", "setList",
    "readingList", "uiTable", "uiState", "DOIF_Readings", "event_Readings", "weekdays", "wait", "repeatsame", "repeatcmd", "cmdpause", "waitsame", "waitdel", "cmdState"];
  function testPanel() {
    var now = S.now, h = '<div class="st-f"><label>' + esc(t("nowQ")) + "</label>";
    if (!now) h += '<div class="rg-mu rg-small">' + esc(t("loading")) + "</div>";
    else {
      if (now.disabled) h += '<div class="st-hint">' + esc(t("nowDisabled")) + "</div>";
      if (now.case === "unknown") h += '<div class="st-hint info">' + esc(t("nowUnknown")) + "</div>";
      else if (typeof now.case === "number") h += '<div class="st-hint ' + (now.blocked ? "info" : "ok") + '">' + esc(now.blocked ? t("nowBlocked", { c: caseLabel(now.case) }) : t("nowWould", { c: caseLabel(now.case) })) + "</div>";
      else h += '<div class="st-hint info">' + esc(t("nowNothing")) + "</div>";
      if (now.wait_timer && now.wait_timer !== "no timer") h += '<div class="st-hint">' + icon("clock") + esc(t("waiting", { t: now.wait_timer })) + "</div>";
      if (now.cmd_event) h += '<div class="rg-mu rg-small">' + esc(t("lastTrigger", { t: now.cmd_event })) + "</div>";
      (now.hints || []).forEach(function (p) {
        h += '<div class="st-hint">' + icon("warn") + "<span style=\"flex:1\">" + esc(t("p_" + p.kind, { c: (p["case"] || 0) + 1, d: devLabel(p.device) })) + "</span>" +
          (p.fix === "do_always" ? '<div class="st-row">' + (oppositeCmds().length ? '<button class="st-btn sm" data-s="addopposite">' + esc(t("oppositeBtn", { a: oppositeCmds().map(function (x) { return partsText(cmdParts(x)); }).join(", ") })) + "</button>" : "") + '<button class="st-btn sm" data-s="fixelse">' + esc(t("fixElse")) + '</button><button class="st-btn sm" data-s="fixalways">' + esc(t("fixAlways")) + "</button></div>" : "") + "</div>";
      });
    }
    h += "</div>" + whatIfHtml();
    h += '<div class="st-f"><label>' + esc(t("simulate")) + '</label><div class="st-row"><select data-s2="simdays" style="flex:1">' + [1, 3, 7, 14].map(function (d) {
      return '<option value="' + d + '"' + ((S.simDays || 7) === d ? " selected" : "") + ">" + esc(t("simDays", { n: d })) + "</option>";
    }).join("") + '</select><button class="st-btn sm" data-s="simulate">' + icon("play", "s") + esc(t("test")) + "</button></div>" + simHtml() + "</div>";
    return h;
  }
  // what if: assume other values or another time, see which case applies
  function whatIfInputs() {
    var out = [], seen = {};
    S.model.cases.forEach(function (c) {
      walkLeaves(c.cond, function (l) {
        if (l.t !== "cmp" || !l.dev) return;
        var key = l.dev + "\t" + (l.reading || "state");
        if (seen[key]) return;
        seen[key] = 1;
        out.push({ dev: l.dev, reading: l.reading || "state", key: key });
      });
    });
    return out;
  }
  function hasTimeLeaf() {
    var found = false;
    S.model.cases.forEach(function (c) { walkLeaves(c.cond, function (l) { if (l.t === "time" || l.t === "range" || l.t === "every") found = true; }); });
    return found;
  }
  function whatIfHtml() {
    var W = S.whatIf || {}, vals = W.vals || {}, cur = (S.now && S.now.values) || {}, rows = whatIfInputs(), timed = hasTimeLeaf();
    if (!rows.length && !timed) return "";
    var h = '<div class="st-f st-wi"><label>' + esc(t("whatIf")) + '</label><div class="rg-mu rg-small" style="margin-bottom:8px">' + esc(t("whatIfD")) + "</div>";
    rows.forEach(function (r, i) {
      var now = cur[(r.dev === "$SELF" ? S.rule.name : r.dev) + ":" + r.reading];
      h += '<div class="st-q"><span>' + esc(devLabel(r.dev)) + (r.reading !== "state" ? ' <span class="rg-mu">' + esc(r.reading) + "</span>" : "") + '</span><input class="st-in" data-wi="' + i + '" list="stWi' + i + '" value="' + attr(vals[r.key] !== undefined ? vals[r.key] : "") + '" placeholder="' + attr(now !== undefined ? now : "–") + '" style="width:130px"><datalist id="stWi' + i + '">' +
        valueSuggestions(r.dev, r.reading === "state" ? "" : r.reading) + "</datalist></div>";
    });
    if (timed) h += '<div class="st-q"><span>' + esc(t("whatIfTime")) + '</span><input class="st-in" type="time" data-wit value="' + attr(W.at || "") + '" style="width:130px"></div>';
    h += '<div class="st-row" style="margin-top:8px"><button type="button" class="st-btn sm p" data-s="whatif">' + icon("play", "s") + esc(t("whatIfRun")) + "</button>" +
      (W.res ? '<button type="button" class="st-btn sm" data-s="whatifreset">' + esc(t("whatIfReset")) + "</button>" : "") + "</div>";
    if (W.loading) h += '<div class="rg-mu rg-small" style="margin-top:8px">' + esc(t("loading")) + "</div>";
    else if (W.res) {
      var r = W.res, ok = typeof r.case === "number" && !r.blocked;
      h += '<div class="st-hint ' + (ok ? "ok" : "info") + '" style="margin-top:8px">' + esc(whatIfText(r)) + "</div>";
    }
    return h + "</div>";
  }
  function whatIfText(r) {
    if (r.case === "unknown") return t("nowUnknown");
    if (typeof r.case !== "number") return t("whatIfNothing");
    return t(r.blocked ? "whatIfBlocked" : "whatIfWould", { c: caseLabel(r.case) });
  }
  function runWhatIf() {
    var rows = whatIfInputs(), W = S.whatIf = S.whatIf || {}, assume = [];
    W.vals = {};
    $("#fhempyStudio [data-wi]").each(function () {
      var r = rows[+$(this).attr("data-wi")], v = this.value.trim();
      if (r && v !== "") { W.vals[r.key] = v; assume.push([r.dev, r.reading, v]); }
    });
    W.at = ($("#fhempyStudio [data-wit]").val() || "").trim();
    W.loading = true; renderInspector();
    getJSON("now " + b64({ model: JSON.parse(strip(S.model)), assume: assume, at: W.at }), function (data) {
      W.loading = false; W.res = data; if (S.rule) renderInspector();
    });
  }
  function caseLabel(i) { var c = S.model.cases[i]; return c && c.comment ? "„" + c.comment + "“" : t("caseN", { n: i + 1 }); }
  function simHtml() {
    var sim = S.sim;
    if (!sim) return "";
    if (sim.loading) return '<div class="rg-mu rg-small" style="margin-top:8px">' + esc(t("loading")) + "</div>";
    if (sim.error) return '<div class="st-hint info" style="margin-top:8px">' + esc(sim.error === "no_history" ? t("noHistory") : sim.error) + "</div>";
    var h = '<div class="rg-mu rg-small" style="margin:8px 0">' + esc(sim.count ? t("simCount", { n: sim.count }) : t("simNone")) + "</div>", lastDay = "";
    if (sim.unknown) h += '<div class="st-hint info rg-small">' + esc(t("simUnknown", { n: sim.unknown })) + "</div>";
    sim.executions.slice(-60).reverse().forEach(function (e) {
      var day = dayOf(e.ts);
      if (day !== lastDay) { h += '<div class="st-room">' + esc(day) + "</div>"; lastDay = day; }
      h += '<div class="st-se"><b>' + esc(clockOf(e.ts)) + "</b><span>" + esc(caseLabel(e["case"])) + '</span><span class="rg-mu">' + esc(e.trigger) + "</span></div>";
    });
    return h;
  }
  function settingsPanel() {
    var a = S.model.attrs || {}, doVal = a["do"] || "", h = "";
    h += '<div class="st-sw" data-s="attrtoggle" data-attr="do" data-on="always"><div class="t"><b>' + esc(t("q_do")) + '</b></div><button class="st-tg' + (/always/.test(doVal) ? " on" : "") + '"></button></div>';
    h += '<div class="st-sw" data-s="attrtoggle" data-attr="do" data-on="resetwait"><div class="t"><b>' + esc(t("q_resetwait")) + '</b></div><button class="st-tg' + (/resetwait/.test(doVal) ? " on" : "") + '"></button></div>';
    h += '<div class="st-sw" data-s="attrtoggle" data-attr="timerWithWait" data-on="1"><div class="t"><b>' + esc(t("q_timerWithWait")) + '</b></div><button class="st-tg' + (a.timerWithWait ? " on" : "") + '"></button></div>';
    h += '<div class="st-q"><span>' + esc(t("q_checkall")) + '</span><select data-rattr="checkall">' + ["", "event", "timer", "all"].map(function (v) { return '<option value="' + v + '"' + ((a.checkall || "") === v ? " selected" : "") + ">" + esc(v || "–") + "</option>"; }).join("") + "</select></div>";
    h += '<div class="st-q"><span>' + esc(t("q_selftrigger")) + '</span><select data-rattr="selftrigger">' + ["", "wait", "all"].map(function (v) { return '<option value="' + v + '"' + ((a.selftrigger || "") === v ? " selected" : "") + ">" + esc(v || "–") + "</option>"; }).join("") + "</select></div>";
    ["initialize", "state", "startup"].forEach(function (k) { h += '<div class="st-q"><span>' + esc(t("q_" + k)) + '</span><input class="st-in" data-rattr="' + k + '" value="' + attr(a[k] || "") + '" style="width:150px"></div>'; });
    Object.keys(a).filter(function (k) { return ["do", "checkall", "selftrigger", "timerWithWait", "initialize", "state", "startup"].indexOf(k) < 0; }).forEach(function (k) {
      h += '<div class="st-q"><span><b>' + esc(k) + '</b></span><input class="st-in" data-rattr="' + attr(k) + '" value="' + attr(a[k]) + '" style="width:150px"></div>';
    });
    h += '<div class="st-f" style="margin-top:18px"><button type="button" class="st-btn sm" data-s="savetpl">' + icon("wand", "s") + esc(t("tplSave")) + '</button><div class="rg-mu rg-small" style="margin-top:6px">' + esc(t("tplSaveD")) + "</div></div>";
    return h;
  }
  function hl(code) {
    return esc(code).replace(/\b(DOIF|DOELSEIF|DOELSE)\b/g, '<span class="k">$1</span>').replace(/^(attr .*)$/gm, '<span class="a">$1</span>');
  }
  function codePanel() {
    if (S.codeEdit) return codeEditorHtml(false);
    var lc = S.liveCode;
    if (!lc) { scheduleCode(); return '<div class="rg-mu rg-small">' + esc(t("loading")) + "</div>"; }
    var name = S.rule.name || "di_new", text = "defmod " + name + " DOIF " + (lc.def || "") + "\n" +
      Object.keys(lc.attrs || {}).filter(function (k) { return lc.attrs[k] !== null && lc.attrs[k] !== ""; }).map(function (k) { return "attr " + name + " " + k + " " + lc.attrs[k]; }).join("\n");
    return '<div class="st-f"><label>' + esc(t("liveCode")) + '</label><div class="st-code">' + hl(text) + '</div></div><button class="st-btn sm" data-s="codeedit">' + icon("edit", "s") + esc(t("editCode")) + "</button>";
  }
  function versionsPanel() {
    if (S.rule.isNew) return '<div class="rg-mu">' + esc(t("noVersions")) + "</div>";
    var h = '<div data-vlist><button class="st-btn sm" data-s="versions">' + icon("hist", "s") + esc(t("versions")) + " (" + (S.rule.versions || 0) + ")</button></div>";
    h += '<div style="margin-top:24px"><button class="st-btn sm r" data-s="delrule">' + icon("trash", "s") + esc(t("del")) + "</button></div>";
    return h;
  }

  /* ------------------------------------------------------------ actions */

  function sp4(ci) { return splitCond(S.model.cases[ci].cond); }
  function addLeafTo(ci, z, leaf, at) {
    var c = S.model.cases[ci];
    if (z === "tree" || c._tree) { addNode(c, [], leaf); return { ci: ci, z: "tree", path: isGroup(c.cond) ? [c.cond.items.length - 1] : [] }; }
    var sp = splitCond(c.cond);
    if (!sp.ok) { addNode(c, [], leaf); return null; }
    if (z === "when") { if (leaf.t !== "code" && leaf.t !== "anyevent") leaf.check = false; }
    else if (["cmp", "change", "event", "range", "agg"].indexOf(leaf.t) >= 0) leaf.check = true;
    var list = sp[z];
    if (at === undefined || at > list.length) at = list.length;
    list.splice(at, 0, leaf);
    c.cond = joinCond(sp);
    return { ci: ci, z: z, i: at };
  }
  function addFromPalette(key, ci, z, at) {
    var p = key.split(":"), grp = p[0], kind = p[1], m = S.model, c, sel = null;
    if (grp === "flow") {
      if (kind === "else") { m.cases.push({ kind: "else", cond: null, blocks: [{ cmds: [], wait: "" }], comment: "", attrs: {} }); sel = { ci: m.cases.length - 1, z: "then", add: true }; }
      else {
        var pos = m.cases.length > 1 && !m.cases[m.cases.length - 1].cond ? m.cases.length - 1 : m.cases.length;
        m.cases.splice(pos, 0, { kind: "elseif", cond: { t: "and", items: [] }, blocks: [{ cmds: [], wait: "" }], comment: "", attrs: {} });
        sel = { ci: pos, z: "case" };
      }
      fixKinds(); S.sel = sel && sel.add ? null : sel; changed(true); return;
    }
    if (ci === undefined) ci = S.sel ? S.sel.ci : 0;
    c = m.cases[ci];
    if (!c) return;
    if (grp === "then") {
      if (z !== "then") z = "then";
      var steps = flatSteps(c);
      if (at === undefined) at = steps.length;
      if (kind === "wait") { var bi = insertWait(c, at, "60"); sel = { ci: ci, z: "wait", bi: bi }; }
      else if (kind === "afterrun") { sel = addAfterrun(ci); }
      else { var cm = newPalCmd(kind); insertCmd(c, at, cm); sel = findCmd(c, ci, cm); }
    } else {
      if (ci > 0 && !c.cond) { c = null; for (var i = m.cases.length - 1; i >= 0; i--) if (m.cases[i].cond) { ci = i; c = m.cases[i]; break; } if (!c) return; }
      var targetZ = z && z !== "then" ? z : grp;
      if (["time", "sun", "every", "event"].indexOf(kind) >= 0) targetZ = targetZ === "tree" ? "tree" : "when";
      var leaf = newPalLeaf(kind === "ccmp" ? "cmp" : kind === "crange" ? "range" : kind, targetZ === "only");
      sel = addLeafTo(ci, targetZ, leaf, at);
    }
    S.sel = sel; S.pick = sel && needsPick(selObj(sel)); S.pickQ = ""; S.pickAll = false; S.pickFocus = !!S.pick;
    S.phoneInsp = phone(); S.sheet = null;
    changed(true);
  }
  // run-on (do resetwait): on, wait, off; every new trigger restarts the
  // waiting time, see "on-for-timer" in the DOIF command reference
  function resetwait() { return /(^|\s)resetwait(\s|$)/.test((S.model.attrs || {})["do"] || ""); }
  var OPPOSITE = { on: "off", off: "on", open: "close", close: "open", up: "down", down: "up", lock: "unlock", unlock: "lock", start: "stop", play: "stop" };
  function opposite(dev, cmdName) {
    var o = OPPOSITE[cmdName];
    if (!o) return "";
    var d = devInfo(dev);
    if (!d || !d.sets || !d.sets.length || hasSet(d, o)) return o;
    if (o === "close" && hasSet(d, "closed")) return "closed";
    return "";
  }
  function addAfterrun(ci) {
    var m = S.model, c = m.cases[ci];
    var on = { t: "set", dev: "", cmd: "on", args: "", _slot: "switch" }, off = { t: "set", dev: "", cmd: "off", args: "", _slot: "switch", _after: 1 };
    if (!c.blocks.length) c.blocks.push({ cmds: [], wait: "" });
    c.blocks[c.blocks.length - 1].cmds.push(on);
    c.blocks.push({ cmds: [off], wait: "300" });
    m.attrs = m.attrs || {};
    if (!resetwait()) m.attrs["do"] = ((m.attrs["do"] || "") + " resetwait").trim();
    return findCmd(c, ci, on);
  }
  function needsPick(o) { return !!o && (LEAF_DEV.indexOf(o.t) >= 0 || o.t === "set") && !o.dev; }
  // "else: the opposite": switches the devices of the cases before back
  var OPPOSITE_CMD = { on: "off", off: "on", open: "close", close: "open", up: "down", down: "up", lock: "unlock", unlock: "lock", start: "stop" };
  function oppositeOf(dev, cmdName) {
    var o = OPPOSITE_CMD[cmdName], d = devInfo(dev);
    if (!o) return "";
    if (!d || !d.sets || !d.sets.length || hasSet(d, o)) return o;
    if (o === "close" && hasSet(d, "closed")) return "closed";
    return "";
  }
  function oppositeCmds() {
    var m = S.model, first = {}, seen = {}, out = [];
    if (!m || m.mode !== "fhem" || !m.cases.length) return out;
    m.cases.forEach(function (c) {
      c.blocks.forEach(function (b) {
        b.cmds.forEach(function (cm) {
          if (cm.t !== "set" || !cm.dev || devKind(cm.dev) === "notify") return;
          (seen[cm.dev] = seen[cm.dev] || []).push(cm.cmd);
          if (!first[cm.dev]) first[cm.dev] = cm;
        });
      });
    });
    Object.keys(first).forEach(function (dev) {
      var cm = first[dev], o = oppositeOf(dev, cm.cmd);
      // a device switched both ways already (on, wait, off) has no opposite
      if (!o || seen[dev].indexOf(o) >= 0) return;
      out.push({ t: "set", dev: dev, cmd: o, args: "" });
    });
    return out;
  }
  function addOpposite() {
    var cmds = oppositeCmds();
    if (!cmds.length) return;
    S.model.cases.push({ kind: "else", cond: null, blocks: [{ cmds: cmds, wait: "" }], comment: S.lang === "DE" ? "Sonst zurück" : "Else back", attrs: {} });
    fixKinds(); S.sel = null; changed(true);
  }
  function findCmd(c, ci, cm) {
    for (var bi = 0; bi < c.blocks.length; bi++) for (var k = 0; k < c.blocks[bi].cmds.length; k++) if (c.blocks[bi].cmds[k] === cm) return { ci: ci, z: "then", bi: bi, k: k };
    return null;
  }
  function addDevice(name, ci, z, at) {
    var m = S.model;
    if (ci === undefined) ci = S.sel ? S.sel.ci : 0;
    if (!z) z = isActuator(name) ? "then" : "when";
    var c = m.cases[ci];
    if (z === "then") {
      var cm = smartAction(name);
      insertCmd(c, at === undefined ? flatSteps(c).length : at, cm);
      S.sel = findCmd(c, ci, cm);
    } else {
      if (ci > 0 && !c.cond) return;
      S.sel = addLeafTo(ci, z, smartLeaf(name, z === "only"), at);
    }
    S.pick = false; S.phoneInsp = phone(); S.sheet = null;
    fetchRecent(name, function () { if (S.rule) renderInspector(); });
    changed(true);
  }
  function addRoom(room, ci, z, at) {
    if (ci === undefined) ci = S.sel ? S.sel.ci : 0;
    if (!z || z === "then") z = "when";
    var c = S.model.cases[ci];
    if (!c || (ci > 0 && !c.cond)) return;
    pickRoomLeaf(room, z === "only", function (leaf) {
      if (!S.model || S.model.cases[ci] !== c) return;
      S.sel = addLeafTo(ci, z, leaf, at);
      S.pick = false; S.phoneInsp = phone(); S.sheet = null;
      changed(true);
    });
  }
  function removeSel() {
    var sel = S.sel, c = S.model.cases[sel.ci];
    if (!c) return;
    if (sel.z === "case") { if (S.model.cases.length > 1) { S.model.cases.splice(sel.ci, 1); fixKinds(); } }
    else if (sel.z === "when" || sel.z === "only") { var sp = splitCond(c.cond); sp[sel.z].splice(sel.i, 1); c.cond = joinCond(sp); }
    else if (sel.z === "tree") { if (c._treeEdit || !wayRemove(c, selObj(sel))) removeNode(c, sel.path); }
    else if (sel.z === "then") {
      c.blocks[sel.bi].cmds.splice(sel.k, 1);
      // an emptied step goes away together with its wait
      if (!c.blocks[sel.bi].cmds.length && c.blocks.length > 1) c.blocks.splice(sel.bi, 1);
    }
    else if (sel.z === "wait") removeWait(c, sel.bi);
    S.sel = null; S.phoneInsp = false;
    changed();
  }
  function dupSel() {
    var sel = S.sel, c = S.model.cases[sel.ci], o = selObj(sel);
    if (!o) return;
    if (sel.z === "case") { var cp = clone(o); delete cp.lead; delete cp.cond_raw; delete cp.orig; (cp.blocks || []).forEach(function (b) { delete b.raw; }); S.model.cases.splice(sel.ci + 1, 0, cp); fixKinds(); S.sel = { ci: sel.ci + 1, z: "case" }; }
    else if (sel.z === "when" || sel.z === "only") { var sp = splitCond(c.cond); sp[sel.z].splice(sel.i + 1, 0, clone(o)); c.cond = joinCond(sp); S.sel = { ci: sel.ci, z: sel.z, i: sel.i + 1 }; }
    else if (sel.z === "then") { c.blocks[sel.bi].cmds.splice(sel.k + 1, 0, clone(o)); S.sel = { ci: sel.ci, z: "then", bi: sel.bi, k: sel.k + 1 }; }
    else return;
    changed(true);
  }
  // moves a block to another place (drag and drop on the canvas)
  function moveSel(from, ci, z, at) {
    var m = S.model, o = selObj(from);
    if (!o) return;
    var src = m.cases[from.ci], dst = m.cases[ci];
    if (from.z === "then") {
      if (z !== "then") return;
      var flatFrom = -1;
      flatSteps(src).forEach(function (s, f) { if (s.type === "cmd" && s.bi === from.bi && s.k === from.k) flatFrom = f; });
      src.blocks[from.bi].cmds.splice(from.k, 1);
      if (src === dst && flatFrom >= 0 && flatFrom < at) at--;
      insertCmd(dst, at, o);
      S.sel = findCmd(dst, ci, o);
    } else if (from.z === "when" || from.z === "only") {
      if (z !== "when" && z !== "only") return;
      if (z === "when" && ["cmp", "change", "event", "range", "agg"].indexOf(o.t) < 0 && from.z !== "when") return;
      if (z === "only" && ["time", "every", "anyevent", "sun"].indexOf(o.t) >= 0) return;
      var sp = splitCond(src.cond);
      sp[from.z].splice(from.i, 1);
      src.cond = joinCond(sp);
      if (src === dst && from.z === z && from.i < at) at--;
      S.sel = addLeafTo(ci, z, o, at);
    } else return;
    changed(true);
  }
  function nextMissing() {
    var miss = missingList();
    if (!miss.length) return;
    var cur = JSON.stringify(S.sel), idx = 0;
    for (var i = 0; i < miss.length; i++) if (JSON.stringify(miss[i]) === cur) { idx = (i + 1) % miss.length; break; }
    var x = miss[idx];
    if (x.add) { S.sel = null; S.sheet = { ci: x.ci, z: x.z }; if (!phone()) { S.sheet = null; toast(t("drop_" + x.z)); } renderStudio(); return; }
    S.sel = { ci: x.ci, z: x.z };
    if (x.i !== undefined) S.sel.i = x.i;
    if (x.path) S.sel.path = x.path;
    if (x.bi !== undefined) { S.sel.bi = x.bi; S.sel.k = x.k; }
    var o = selObj(S.sel);
    S.pick = needsPick(o); S.pickQ = ""; S.pickAll = false; S.pickFocus = S.pick; S.phoneInsp = phone();
    renderStudio();
    var $b = $("#fhempyStudio .st-b.sel");
    if ($b.length) $b[0].scrollIntoView({ block: "center", behavior: "smooth" });
  }

  // Ctrl+S saves while the title or room field still has the focus: their
  // change event didn't fire yet, blur fires it
  function readMeta() {
    var a = document.activeElement;
    if (a && $(a).is("#fhempyStudio [data-meta]")) a.blur();
  }
  function renameRule() {
    var r = S.rule;
    if (!r || r.isNew) return;
    readMeta();
    if (S.dirty) { toast(t("renameSaveFirst")); return; }
    var body = '<p class="rg-mu" style="margin:0 0 12px">' + esc(t("renameHelp")) + '</p><input class="rg-input" data-rnname value="' + attr(r.name) + '" style="width:100%">';
    var $dim = modal(t("renameTitle", { r: r.attrs.alias || r.name }), body, function ($b) {
      var v = $.trim($b.find("[data-rnname]").val());
      if (!/^[A-Za-z0-9._]+$/.test(v)) { toast(t("renameBad")); return false; }
      if (v === r.name) return true;
      setCmd("rename_rule " + r.name + " " + v, function (err, data) {
        if (err) { toast(err); return; }
        var name = (data && data.name) || v;
        toast(t("renamedTo", { n: name }));
        S.catalog = null;
        loadOverview(function () { openRule(name, true); });
      });
      return true;
    }, t("rename"));
    $dim.find("[data-rnname]").trigger("focus").trigger("select");
    $dim.on("keydown", "[data-rnname]", function (e) { if (e.key === "Enter") { e.preventDefault(); $dim.find("[data-ok]").trigger("click"); } });
  }

  function saveStudio() {
    readMeta();
    var r = S.rule;
    if (!S.pro && S.model && S.model.mode === "fhem" && !S.model.error) {
      var miss = missingList();
      if (miss.length) { toast(t("missing", { n: miss.length })); nextMissing(); return; }
      cleanBlocks(S.model);
    }
    var data = { name: r.name, type: r.type, "new": !!r.isNew, title: r.attrs.alias || r.name, alias: r.attrs.alias || "", room: r.attrs.room || "", comment: r.isNew ? r.attrs.comment || "" : "", summary: sentence().slice(0, 200) };
    var $code = $("#fhempyStudio [data-code=def]");
    if ($code.length && (!S.model || S.model.mode !== "fhem" || S.model.error || S.codeEdit)) {
      var code = readStudioCode();
      data.def = code.def; data.attrs = code.attrs;
      if (S.model && S.model.mode === "fhem") DOIF_ATTRS.forEach(function (k) { if (!(k in data.attrs)) data.attrs[k] = null; });
    } else data.model = JSON.parse(strip(S.model));
    setData("save", data, function (err, result) {
      if (err) { modal(t("error"), '<div class="rg-hint err" style="white-space:pre-wrap">' + esc(err) + "</div>", null); return; }
      toast(t("saved"));
      S.catalog = null;
      var saved = result && result.name ? result.name : r.name;
      if (r.habit) cmd("set " + r.habit.device + " adopted " + r.habit.n + " " + saved, function () { S.overview = null; });
      openRule(saved, true);
    });
  }
  function readStudioCode() {
    var $r = $("#fhempyStudio"), def = $r.find("[data-code=def]").val(), attrs = {};
    String($r.find("[data-code=attrs]").val() || "").split("\n").forEach(function (line) {
      var m = line.match(/^\s*(\S+)\s+([\s\S]*)$/);
      if (m) attrs[m[1]] = m[2];
    });
    return { def: def, attrs: attrs };
  }

  function openRule(name, keepInsp) {
    withCatalog(function () {
      getJSON("rule " + name, function (data) {
        if (data.error) { toast(data.error); return; }
        S.rule = data;
        S.model = data.model ? clone(data.model) : null;
        S.code = { def: data.def, attrs: data.attrs };
        S.now = null; S.sim = null; S.whatIf = null; S.dirty = false;
        if (!keepInsp) S.insp = "test";
        studioState();
        try { history.replaceState(null, "", "#rule=" + encodeURIComponent(name)); } catch (e) { /* ignore */ }
        renderStudio();
        if (S.model && S.model.mode === "fhem") { checkNow(); prefetchRecent(); }
        var pro = false;
        try { pro = localStorage.getItem("fhempyDoifPro") === "1"; } catch (e) { /* ignore */ }
        if (pro && S.model && S.model.mode === "fhem" && !S.model.error) togglePro();
      });
    });
  }
  function prefetchRecent() {
    var devs = [];
    (S.model.cases || []).forEach(function (c) { walkLeaves(c.cond, function (l) { if (l.dev && devs.indexOf(l.dev) < 0) devs.push(l.dev); }); });
    devs.slice(0, 8).forEach(function (d) { fetchRecent(d); });
  }
  // the same automation for other devices (e.g. for every room): copy of
  // the rule with devices replaced, opened as new unsaved automation
  function usedDevices() {
    var out = [];
    function add(d) { if (d && d !== "$SELF" && d !== S.device && out.indexOf(d) < 0) out.push(d); }
    (S.model.cases || []).forEach(function (c) {
      walkLeaves(c.cond, function (l) { add(l.dev); });
      c.blocks.forEach(function (b) { b.cmds.forEach(function (cm) { add(cm.dev); }); });
    });
    return out;
  }
  // only references to devices are replaced: [dev], [?dev:...], set dev,
  // fhem_set"dev ...", setreading dev; texts and comments stay as they are
  function nameRe(name) { return new RegExp("(\\[\\??|\\bset\\s+|\\bsetreading\\s+|\\bfhem_set\\s*\\(?\\s*[\"'])" + name.replace(/[.$]/g, "\\$&") + "(?![A-Za-z0-9._])", "g"); }
  function replaceDevices(value, map) {
    if (typeof value === "string") {
      Object.keys(map).forEach(function (old) { value = value.replace(nameRe(old), function (m, pre) { return pre + "\u0000" + old + "\u0000"; }); });
      return value.replace(/\u0000([^\u0000]*)\u0000/g, function (m, old) { return map[old]; });
    }
    if (Array.isArray(value)) return value.map(function (v) { return replaceDevices(v, map); });
    if (value && typeof value === "object") {
      var out = {};
      Object.keys(value).forEach(function (k) {
        if (k === "dev" && map[value[k]]) out[k] = map[value[k]];
        else out[k] = k === "orig" ? value[k] : replaceDevices(value[k], map);
      });
      return out;
    }
    return value;
  }
  function copyForDevices() {
    var devs = usedDevices(), map = {};
    if (!devs.length) return;
    var title = (S.rule.attrs.alias || S.rule.name) + " (" + t("copy_") + ")";
    var body = '<p class="rg-mu" style="margin-top:0">' + esc(t("copyDevsHelp")) + '</p><div class="rg-q"><span>' + esc(t("copyName")) + '</span><input class="rg-input" data-cn value="' + attr(title) + '" style="flex:1"></div>' +
      devs.map(function (d, i) {
        return '<div class="rg-q" style="gap:10px"><span style="flex:1"><b>' + esc(devLabel(d)) + '</b> <span class="rg-mu">' + esc(d) + '</span></span>' + icon("flow", "s") +
          '<button type="button" class="rg-btn" data-swap="' + i + '" style="flex:1">' + esc(t("copyKeep")) + "</button></div>";
      }).join("");
    var $m = modal(t("copyDevs"), body, function ($b) {
      if (!Object.keys(map).length) { toast(t("copyNone")); return false; }
      var alias = $b.find("[data-cn]").val().trim() || title, model = replaceDevices(clone(S.model), map);
      model.name = "";
      delete model.def;
      S.rule = { name: "di_" + translit(alias).replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, ""), type: "DOIF", attrs: { alias: alias, room: roomOf(S.rule.attrs.room) }, isNew: true, versions: 0, readings: {} };
      S.model = model; S.code = null; S.now = null; S.sim = null; S.sel = null; S.insp = "test";
      studioState(); S.dirty = true;
      try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { /* ignore */ }
      renderStudio();
      toast(t("copyDone"));
    }, t("copyCreate"));
    $m.on("click", "[data-swap]", function () {
      var $btn = $(this), old = devs[+$btn.attr("data-swap")];
      pickDevice(function (n) {
        if (n === old) delete map[old]; else map[old] = n;
        $btn.text(map[old] ? devLabel(n) + " (" + n + ")" : t("copyKeep")).toggleClass("p", !!map[old]);
      }, { title: t("copyFor", { d: devLabel(old) }) });
    });
  }
  function closeRule() {
    S.rule = null; S.model = null; S.sel = null;
    try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { /* ignore */ }
    renderStudio();
    loadOverview(render);
  }
  function fixKinds() {
    S.model.cases.forEach(function (c, i) {
      if (i === 0 && !c.cond) c.cond = { t: "and", items: [] };
      c.kind = i === 0 ? "if" : c.cond ? "elseif" : "else";
    });
  }
  function removeNode(c, path) {
    if (!path.length) { c.cond = { t: "and", items: [] }; return; }
    var parent = nodeAt(c.cond, path.slice(0, -1));
    parent.items.splice(path[path.length - 1], 1);
    if (parent === c.cond && parent.items.length === 1 && !parent.not) c.cond = parent.items[0];
  }
  function addNode(c, path, node) {
    if (!c.cond) { c.cond = node; return; }
    var target = path.length ? nodeAt(c.cond, path) : c.cond;
    if (isGroup(target)) { target.items.push(node); return; }
    c.cond = { t: "and", items: [c.cond, node] };
  }

  /* -------------------------------------------------------- interaction */

  function bindStudio($st) {
    $st.on("click", "[data-s]", function (e) {
      var $t = $(this), s = $t.data("s"), ci = $t.data("ci"), m = S.model;
      e.stopPropagation();
      switch (s) {
        case "close":
          if (S.dirty && !window.confirm(S.lang === "DE" ? "Änderungen verwerfen?" : "Discard changes?")) return;
          closeRule(); break;
        case "save": saveStudio(); break;
        case "rename": renameRule(); break;
        case "undo": undo(true); break;
        case "redo": undo(false); break;
        case "enable":
          if (S.rule.isNew) return;
          setCmd((isDisabled() ? "enable " : "disable ") + S.rule.name, function (err) { if (err) toast(err); if (S.overview && S.overview.paused) delete S.overview.paused[S.rule.name]; getJSON("rule " + S.rule.name, function (d) { if (d.attrs) { S.rule.attrs.disable = d.attrs.disable; S.rule.readings = d.readings; renderStudio(); } }); });
          break;
        case "pause":
        case "resume":
          if (S.rule.isNew) return;
          var after = function (err) {
            if (err) toast(err);
            loadOverview(function () { getJSON("rule " + S.rule.name, function (d) { if (d.attrs) { S.rule.attrs.disable = d.attrs.disable; S.rule.readings = d.readings; } renderStudio(); }); });
          };
          if (s === "resume") setCmd("resume " + S.rule.name, after);
          else pauseRule(S.rule.name, S.rule.attrs.alias, after);
          break;
        case "add":
          if (phone()) { S.sheet = { ci: ci, z: $t.data("z") }; S.side = "blocks"; S.palQ = ""; renderStudio(); }
          else {
            var z = $t.data("z");
            addFromPalette(z === "then" ? "then:set" : z === "only" ? "only:ccmp" : "when:cmp", ci, z);
          }
          break;
        case "fab": S.sheet = { ci: S.sel ? S.sel.ci : 0, z: "any" }; S.side = "blocks"; renderStudio(); break;
        case "sheetclose": S.sheet = null; S.phoneInsp = false; if (phone()) S.sel = null; renderStudio(); break;
        case "join":
          var sp = sp4(ci), z2 = $t.data("z");
          if (z2 === "when") sp.wj = sp.wj === "or" ? "and" : "or"; else sp.oj = sp.oj === "or" ? "and" : "or";
          m.cases[ci].cond = joinCond(sp); changed(true); break;
        case "treejoin":
          var g = nodeAt(m.cases[ci].cond, JSON.parse($t.attr("data-path"))); if (!isGroup(g)) { m.cases[ci].cond = { t: "and", items: m.cases[ci].cond ? [m.cases[ci].cond] : [] }; g = m.cases[ci].cond; }
          g.t = g.t === "and" ? "or" : "and"; changed(true); break;
        case "treedel": removeNode(m.cases[ci], JSON.parse($t.attr("data-path"))); changed(); break;
        case "treeadd":
          var tp = JSON.parse($t.attr("data-path")), tc = m.cases[ci];
          if (!isGroup(tc.cond)) tc.cond = { t: "and", items: tc.cond ? [tc.cond] : [] };
          var leaf = newPalLeaf("cmp", false); addNode(tc, tp, leaf);
          var grpn = tp.length ? nodeAt(tc.cond, tp) : tc.cond;
          S.sel = { ci: ci, z: "tree", path: tp.concat([grpn.items.length - 1]) }; S.pick = true; S.pickFocus = true; S.phoneInsp = phone(); changed(true); break;
        case "treegroup":
          var gp = JSON.parse($t.attr("data-path")), gc = m.cases[ci];
          if (!isGroup(gc.cond)) gc.cond = { t: "and", items: gc.cond ? [gc.cond] : [] };
          addNode(gc, gp, { t: "or", items: [] }); changed(true); break;
        case "casesel": S.sel = { ci: ci, z: "case" }; S.phoneInsp = phone(); renderStudio(); break;
        case "addcase": addFromPalette("flow:case"); break;
        case "addelse": addFromPalette("flow:else"); break;
        case "savetpl": saveTemplate(); break;
        case "copydevs": copyForDevices(); break;
        case "addopposite": addOpposite(); break;
        case "nextmiss": nextMissing(); break;
        case "desel": S.sel = null; S.pick = false; S.phoneInsp = false; renderStudio(); break;
        case "del": if (S.sel) removeSel(); break;
        case "whatif": runWhatIf(); break;
        case "whatifreset": S.whatIf = null; renderInspector(); break;
        case "dup": if (S.sel) dupSel(); break;
        case "repick": S.pick = true; S.pickQ = ""; S.pickAll = false; S.pickFocus = true; renderInspector(); break;
        case "pickall": S.pickAll = true; if (S.sheet) renderPalette(); else renderInspector(); break;
        case "trigswitch":
          if (S.sel.z === "when" || S.sel.z === "only") moveSel(S.sel, S.sel.ci, S.sel.z === "when" ? "only" : "when", 999);
          break;
        case "trigflip": var lf = selObj(S.sel); lf.check = !lf.check; changed(true); break;
        case "negate": var ln = selObj(S.sel); if (ln.not) delete ln.not; else ln.not = true; changed(true); break;
        case "waymenu":
          var wk = String($t.data("w")), wm = S.wayMenu;
          S.wayMenu = wm && wm.ci === ci && wm.w === wk ? null : { ci: ci, w: wk }; renderCanvas(); break;
        case "itemdel":
          var dsel = JSON.parse($t.attr("data-sel")); delete dsel.flat; S.sel = dsel; removeSel(); break;
        case "waydel":
          var wc = m.cases[ci], ww = waysOf(wc);
          if (ww) { ww.rows.splice(+$t.data("w"), 1); wc.cond = waysToCond(ww); S.sel = null; S.wayMenu = null; changed(); }
          break;
        case "waypick": wayAdd(ci, String($t.data("w")), String($t.data("k"))); break;
        case "treeedit": var te = m.cases[ci]; if (te._treeEdit) delete te._treeEdit; else te._treeEdit = true; renderStudio(); break;
        case "treeview": var tc2 = m.cases[S.sel.ci]; if (splitCond(tc2.cond).ok) { tc2._tree = !tc2._tree; renderStudio(); } break;
        case "caseup": case "casedown":
          var from = S.sel.ci, to = s === "caseup" ? from - 1 : from + 1, moved = m.cases.splice(from, 1)[0];
          m.cases.splice(to, 0, moved); fixKinds(); S.sel = { ci: to, z: "case" }; changed(true); break;
        case "run":
          if (S.rule.isNew || S.dirty) { toast(t("saveFirst")); return; }
          setCmd("run " + S.rule.name + " " + (S.sel.ci + 1), function (err) { toast(err || "cmd_" + (S.sel.ci + 1)); setTimeout(checkNow, 800); }); break;
        case "fixelse": addFromPalette("flow:else"); break;
        case "fixalways": m.attrs = m.attrs || {}; m.attrs["do"] = "always"; changed(true); break;
        case "simulate":
          S.sim = { loading: true }; renderInspector();
          getJSON("simulate " + b64({ model: JSON.parse(strip(S.model)), days: S.simDays || 7 }), function (data) { S.sim = data; renderInspector(); }); break;
        case "attrtoggle":
          var a = S.model.attrs = S.model.attrs || {}, an = $t.data("attr"), on = String($t.data("on"));
          if (an === "do") {
            var had = (a["do"] || "").split(/\s+/).indexOf(on) >= 0;
            var parts = (a["do"] || "").split(/\s+/).filter(function (x) { return x && x !== on; });
            if (!had) parts.push(on);
            if (parts.length) a["do"] = parts.join(" "); else delete a["do"];
          } else if (a[an]) delete a[an]; else a[an] = on;
          changed(true); break;
        case "pro": togglePro(); break;
        case "codeedit":
          S.code = { def: S.liveCode ? S.liveCode.def : S.code.def, attrs: S.liveCode ? S.liveCode.attrs : S.code.attrs }; S.codeEdit = true; renderInspector(); break;
        case "applycode":
          var code = readStudioCode();
          getJSON("parse " + b64({ def: code.def, attrs: code.attrs, name: S.rule.name }), function (data) {
            if (data.model) { S.model = data.model; S.code = code; S.codeEdit = false; S.sel = null; changed(); }
          }); break;
        case "versions": showVersions(); break;
        case "delrule":
          if (!window.confirm(t("confirmDelete", { n: S.rule.name }))) return;
          setCmd("delete_rule " + S.rule.name, function (err) { if (err) toast(err); else { toast(t("deleted")); S.dirty = false; closeRule(); } }); break;
      }
    });
    $st.on("click", "[data-side]", function () { S.side = $(this).data("side"); renderPalette(); });
    $st.on("click", "[data-insp]", function () { S.insp = $(this).data("insp"); S.codeEdit = false; renderInspector(); if (S.insp === "code") scheduleCode(); });
    $st.on("click", "[data-pal]", function () {
      var key = $(this).data("pal");
      if (S.sheet && S.sheet.z !== "any") addFromPalette(key, S.sheet.ci, S.sheet.z === "tree" ? "tree" : key.split(":")[0] === "then" ? "then" : S.sheet.z);
      else addFromPalette(key, S.sheet ? S.sheet.ci : undefined);
    });
    $st.on("click", "[data-paldev]", function () {
      var name = $(this).attr("data-paldev");
      var o = S.sel ? selObj(S.sel) : null;
      if (o && needsPick(o)) { pickInto(name); return; }
      if (S.sheet && S.sheet.z !== "any") addDevice(name, S.sheet.ci, S.sheet.z === "tree" ? "when" : S.sheet.z);
      else addDevice(name, S.sheet ? S.sheet.ci : undefined);
    });
    $st.on("click", "[data-palroom]", function () {
      var z = S.sheet && S.sheet.z !== "any" ? (S.sheet.z === "tree" ? "tree" : S.sheet.z) : "when";
      addRoom($(this).attr("data-palroom"), S.sheet ? S.sheet.ci : undefined, z);
    });
    $st.on("click", "[data-pickdev]", function () { pickInto($(this).attr("data-pickdev")); });
    $st.on("input", "[data-pickq]", function () {
      S.pickQ = this.value; var pos = this.selectionStart;
      renderInspector(); var el = $("#fhempyStudio [data-pickq]")[0]; if (el) { el.focus(); el.setSelectionRange(pos, pos); }
    });
    $st.on("keydown", "[data-pickq]", function (e) { if (e.key === "Enter") { var first = $("#fhempyStudio [data-pickdev]").first().attr("data-pickdev"); if (first) pickInto(first); } });
    $st.on("input", "[data-palq]", function () {
      S.palQ = this.value; var pos = this.selectionStart;
      renderPalette(); var el = $("#fhempyStudio [data-palq]")[0]; if (el) { el.focus(); el.setSelectionRange(pos, pos); }
    });
    $st.on("keydown", "[data-palq]", function (e) {
      if (e.key === "Enter") { var $f = $("#fhempyStudio .st-pl [data-pal],#fhempyStudio .st-pl [data-paldev]").first(); if ($f.length) { $f.trigger("click"); S.palQ = ""; } }
      if (e.key === "Escape") { this.blur(); }
    });
    $st.on("click", ".st-item", function (e) {
      if ($(e.target).closest("[data-s]").length) return;
      var sel = JSON.parse($(this).attr("data-sel"));
      delete sel.flat;
      S.sel = sel; S.pick = needsPick(selObj(sel)); S.pickQ = ""; S.pickAll = false; S.pickFocus = S.pick; S.phoneInsp = phone();
      var o = selObj(sel); if (o && o.dev) fetchRecent(o.dev, function () { if (S.rule) renderInspector(); });
      renderStudio();
    });
    $st.on("click", ".st-canvas", function (e) { if (e.target === this || $(e.target).hasClass("st-cw")) { S.sel = null; S.pick = false; renderStudio(); } });
    // inspector fields
    $st.on("click", "[data-op]", function () {
      var l = selObj(S.sel), op = String($(this).data("op"));
      if (op === "change") { l.t = "change"; delete l.op; delete l.value; }
      else {
        if (l.t !== "cmp") { l.t = "cmp"; l.value = { k: "text", v: "" }; }
        l.op = op;
        var num = ["==", "!=", "<", ">", "<=", ">="].indexOf(op) >= 0;
        if (num && l.value && l.value.k === "text") { l.value = { k: "number", v: isNumberText(l.value.v) ? l.value.v : "0" }; if (!l.reading && !numericReading(l.dev, "")) l.fmt = "d"; }
        if (!num && l.value && l.value.k === "number") l.value = { k: "text", v: l.value.v };
      }
      changed(true);
    });
    $st.on("click", "[data-val]", function () {
      var l = selObj(S.sel), v = String($(this).data("val"));
      l.value = isNumberText(v) && ["==", "!=", "<", ">", "<=", ">="].indexOf(l.op) >= 0 ? { k: "number", v: v } : { k: "text", v: v };
      changed(true);
    });
    $st.on("click", "[data-cmd]", function () { var c = selObj(S.sel); c.cmd = String($(this).data("cmd")); c.args = ""; changed(true); });
    $st.on("click", "[data-arg]", function () { var c = selObj(S.sel); c.args = String($(this).data("arg")); changed(true); });
    $st.on("click", "[data-wait]", function () { var b = selObj(S.sel); b.wait = String($(this).data("wait")); changed(true); });
    $st.on("click", "[data-every]", function () { var l = selObj(S.sel); l.every = { k: "clock", v: String($(this).data("every")) }; changed(true); });
    $st.on("click", "[data-ins]", function () { var c = selObj(S.sel); c.args = ((c.args || "") + " " + $(this).data("ins")).trim(); changed(true); });
    $st.on("click", "[data-days]", function () { var l = selObj(S.sel), v = String($(this).data("days")); if (v) l.days = v; else delete l.days; changed(true); });
    $st.on("click", "[data-day]", function () {
      var l = selObj(S.sel), d = String($(this).data("day")), set = String(l.days || "").replace(/[^0-9]/g, "");
      if (set === "7" || set === "8") set = "";
      set = set.indexOf(d) >= 0 ? set.replace(d, "") : set + d;
      if (set) l.days = set.split("").sort().join(""); else delete l.days;
      changed(true);
    });
    $st.on("click", "[data-tk-at],[data-tk-from],[data-tk-to]", function () {
      var key = this.hasAttribute("data-tk-at") ? "at" : this.hasAttribute("data-tk-from") ? "from" : "to", kind = $(this).attr("data-tk-" + key), l = selObj(S.sel);
      l[key] = kind === "clock" ? { k: "clock", v: key === "to" ? "06:00" : "07:00" } : { k: "sun", event: kind, offset: 0, raw: "{" + kind + "()}" };
      changed(true);
    });
    $st.on("change", "[data-off]", function () { var l = selObj(S.sel), key = $(this).data("off"), off = parseInt(this.value, 10) * 60; l[key].offset = off; l[key].raw = "{" + l[key].event + "(" + (off || "") + ")}"; changed(true); });
    $st.on("change", "[data-clock]", function () { var l = selObj(S.sel); l[$(this).data("clock")] = { k: "clock", v: this.value || "00:00" }; changed(true); });
    $st.on("change", "[data-raw]", function () {
      var l = selObj(S.sel), v = $.trim(this.value), mm = v.match(/^\[([^:\]]+):([^\]]+)\]$/);
      l[$(this).data("raw")] = mm ? { k: "reading", dev: mm[1], reading: mm[2] } : { k: "clock", v: v };
      changed(true);
    });
    $st.on("input", "[data-f=argr]", function () { $(this).siblings("[data-f=args]").val(this.value); });
    $st.on("change", "[data-f]", function () {
      var f = $(this).data("f"), o = selObj(S.sel), v = $(this).val();
      if (!o) return;
      switch (f) {
        case "reading": o.reading = v === "state" ? "" : v; o.fmt = ""; if (o.t === "cmp") o.value = numericReading(o.dev, o.reading) ? { k: "number", v: String(Math.round(parseFloat((devInfo(o.dev).readings || {})[v]) || 0)) } : { k: "text", v: "" }; if (o.t === "cmp") o.op = o.value.k === "number" ? ">" : "eq"; break;
        case "value":
          var ref = $.trim(v).match(/^\(?\s*\[(\??)([^:\]]+)(?::([^:\]]+))?\]\s*(?:([-+*\/])\s*(\d+(?:\.\d+)?))?\s*\)?$/);
          var oldV = o.value || {};
          o.value = ref ? { k: "reading", dev: ref[2], reading: ref[3] || "", fmt: "", check: ref[1] === "?" || (oldV.k !== "reading" || oldV.dev !== ref[2] ? true : !!oldV.check) } : isNumberText(v) && ["==", "!=", "<", ">", "<=", ">="].indexOf(o.op) >= 0 ? { k: "number", v: v.trim() } : { k: "text", v: v };
          if (ref && ref[4]) { o.value.calc = { op: ref[4], v: ref[5], sp: false }; o.value.paren = /^\(/.test($.trim(v)); }
          break;
        case "calcop":
          if (v) { o.calc = { op: v, v: (o.calc && o.calc.v) || "1", sp: false }; o.paren = true; if (["==", "!=", "<", ">", "<=", ">="].indexOf(o.op) < 0) o.op = ">"; }
          else { delete o.calc; delete o.paren; }
          break;
        case "calcv":
          if (o.calc && isNumberText(v)) o.calc.v = $.trim(v);
          break;
        case "regex": o.regex = v; break;
        case "every": o.every = { k: "clock", v: v }; break;
        case "code": o.text = v; break;
        case "cmd": if (v) { o.cmd = v; o.args = ""; } break;
        case "args": case "argr": o.args = $.trim(v); break;
        case "srdev": o.dev = v; break;
        case "srreading": o.reading = v; break;
        case "srvalue": o.value = v; break;
        case "text": o.text = v; break;
        case "waitn": case "waitu":
          var n = parseFloat($("#fhempyStudio [data-f=waitn]").val()), u = $("#fhempyStudio [data-f=waitu]").val();
          o.wait = n > 0 ? String(Math.round(n * { s: 1, min: 60, h: 3600 }[u])) : ""; break;
        case "waitv": if (v) o.wait = v; break;
        case "waitraw": if (v) o.wait = $.trim(v); break;
      }
      changed(true);
    });
    $st.on("change", "[data-comment]", function () { S.model.cases[$(this).data("comment")].comment = this.value; changed(true); });
    $st.on("change", "[data-cattr]", function () {
      var c = S.model.cases[S.sel.ci]; c.attrs = c.attrs || {};
      if (this.value) c.attrs[$(this).data("cattr")] = this.value; else delete c.attrs[$(this).data("cattr")];
      changed(true);
    });
    $st.on("change", "[data-rattr]", function () {
      S.model.attrs = S.model.attrs || {};
      if (this.value) S.model.attrs[$(this).data("rattr")] = this.value; else delete S.model.attrs[$(this).data("rattr")];
      changed(true);
    });
    $st.on("change", "[data-s2=simdays]", function () { S.simDays = parseInt(this.value, 10); });
    $st.on("change", "[data-perl]", function () { var b = S.model.blocks[$(this).data("perl")]; b.code = this.value; b.visual = null; S.dirty = true; });
    $st.on("input", "[data-code]", function () { S.dirty = true; });
    $st.on("change", "[data-meta]", function () {
      var k = $(this).data("meta");
      if (k === "alias") {
        S.rule.attrs.alias = this.value;
        if (S.rule.isNew) S.rule.name = "di_" + translit(this.value).replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "");
      } else S.rule.attrs.room = this.value;
      S.dirty = true;
      $("#fhempyStudio .st-title .st-pill").removeClass("g").addClass("a").text(t("unsaved"));
    });

    // drag and drop
    $st.on("dragstart", "[data-pal],[data-paldev],[data-palroom],.st-item", function (e) {
      var $t = $(this), dt = e.originalEvent.dataTransfer;
      if ($t.is("[data-pal]")) S.drag = { pal: $t.data("pal") };
      else if ($t.is("[data-paldev]")) S.drag = { dev: $t.attr("data-paldev") };
      else if ($t.is("[data-palroom]")) S.drag = { room: $t.attr("data-palroom") };
      else { var sel = JSON.parse($t.attr("data-sel")); delete sel.flat; if (sel.z === "wait" || sel.z === "tree") { e.preventDefault(); return; } S.drag = { sel: sel }; }
      try { dt.setData("text/plain", "fhempy"); dt.effectAllowed = "copyMove"; } catch (err) { /* old browsers */ }
      $st.addClass("dragging");
    });
    $st.on("dragend", function () { S.drag = null; $st.removeClass("dragging"); $st.find(".over").removeClass("over"); $st.find(".st-ins").remove(); });
    $st.on("dragover", "[data-zone]", function (e) {
      if (!S.drag || !dropAllowed(S.drag, $(this).data("zone").split("|")[1])) return;
      e.preventDefault();
      var $z = $(this), at = dropIndex($z, e.originalEvent.clientY);
      $st.find(".over").not($z).removeClass("over"); $z.addClass("over");
      $st.find(".st-ins").remove();
      var $items = $z.find(".st-item").filter(function () { return $(this).closest("[data-zone]")[0] === $z[0]; });
      if (at < $items.length) $items.eq(at).before('<div class="st-ins"></div>'); else if ($items.length) $items.last().after('<div class="st-ins"></div>');
    });
    $st.on("dragleave", "[data-zone]", function (e) { if (!$.contains(this, e.originalEvent.relatedTarget)) { $(this).removeClass("over"); } });
    $st.on("drop", "[data-zone]", function (e) {
      e.preventDefault();
      var zone = $(this).data("zone").split("|"), ci = parseInt(zone[0], 10), z = zone[1], at = dropIndex($(this), e.originalEvent.clientY), d = S.drag;
      $st.find(".st-ins").remove(); S.drag = null;
      if (!d || !dropAllowed(d, z)) return;
      if (d.pal) {
        if (d.pal.indexOf("flow:") === 0) addFromPalette(d.pal);
        else addFromPalette(d.pal, ci, z, at);
      } else if (d.dev) {
        var o = S.sel ? selObj(S.sel) : null;
        addDevice(d.dev, ci, z === "tree" ? "when" : z, at);
        if (o) { /* selection replaced by the new block */ }
      } else if (d.room) addRoom(d.room, ci, z, at);
      else if (d.sel) moveSel(d.sel, ci, z, at);
    });
    $st.on("dragover", ".st-canvas", function (e) { if (S.drag && S.drag.pal && S.drag.pal.indexOf("flow:") === 0) e.preventDefault(); });
    $st.on("drop", ".st-canvas", function (e) { if (S.drag && S.drag.pal && S.drag.pal.indexOf("flow:") === 0) { e.preventDefault(); var p = S.drag.pal; S.drag = null; addFromPalette(p); } });

    $(document).off("keydown.fhempyStudio").on("keydown.fhempyStudio", function (e) {
      if (!S.rule || !$("#fhempyStudio").length) return;
      var inField = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName), mod = e.ctrlKey || e.metaKey;
      if (mod && e.key === "s") { e.preventDefault(); saveStudio(); return; }
      if (mod && (e.key === "e" || e.key === "E")) { e.preventDefault(); togglePro(); return; }
      if (inField) return;
      if (mod && (e.key === "z" || e.key === "Z")) { e.preventDefault(); undo(!e.shiftKey); return; }
      if (mod && e.key === "y") { e.preventDefault(); undo(false); return; }
      if (mod && e.key === "d" && S.sel) { e.preventDefault(); dupSel(); return; }
      if ((e.key === "Delete" || e.key === "Backspace") && S.sel) { e.preventDefault(); removeSel(); return; }
      if (e.key === "Escape") { S.sel = null; S.pick = false; S.sheet = null; renderStudio(); return; }
      if (e.key === "/") { e.preventDefault(); $("#fhempyStudio [data-palq]").focus(); }
    });
  }
  function dropAllowed(d, z) {
    if (z === "tree") z = "when";
    if (d.dev) return true;
    if (d.room) return z !== "then";
    if (d.pal) {
      var g = d.pal.split(":")[0], k = d.pal.split(":")[1];
      if (g === "flow") return true;
      if (g === "then") return z === "then";
      if (z === "then") return false;
      if (z === "only" && ["time", "sun", "every", "event"].indexOf(k) >= 0) return false;
      return true;
    }
    if (d.sel) return d.sel.z === "then" ? z === "then" : z !== "then";
    return false;
  }
  function dropIndex($z, y) {
    var $items = $z.find(".st-item").filter(function () { return $(this).closest("[data-zone]")[0] === $z[0]; }), at = $items.length;
    $items.each(function (i) {
      var r = this.getBoundingClientRect();
      if (y < r.top + r.height / 2) { at = parseInt($(this).attr("data-idx"), 10); if (isNaN(at)) at = i; return false; }
    });
    return at;
  }
  function pickInto(name) {
    var o = selObj(S.sel);
    if (!o) return;
    if (o.t === "set") {
      var fresh = smartAction(name);
      o.dev = name;
      if (o._slot === "notify" || devKind(name) === "notify") { o.cmd = fresh.cmd; }
      else if (!hasSet(devInfo(name), o.cmd)) { o.cmd = fresh.cmd; o.args = fresh.args; }
      if (o.cmd === "desired-temp" && !o.args) o.args = fresh.args;
    } else if (o.t === "cmp") {
      var smart = smartLeaf(name, o.check);
      var keepValue = o.value && (o.value.v !== "" || o.value.k === "reading") && o._slot !== undefined;
      o.dev = name;
      if (!keepValue) { o.reading = smart.reading; o.fmt = smart.fmt; o.op = smart.op; o.value = smart.value; }
      if (o._slot === "power") { var pr = powerReading(devInfo(name)); if (pr) { o.reading = pr; o.fmt = ""; } }
    } else o.dev = name;
    // a recipe uses the same device in several places (light on, light off)
    if (o._slot) {
      S.model.cases.forEach(function (c) {
        walkLeaves(c.cond, function (l) { if (l !== o && l._slot === o._slot && (l._tpl || 0) === (o._tpl || 0) && !l.dev && l.t === o.t) { l.dev = name; if (o.t === "cmp" && o.reading && !l.reading) l.reading = o.reading; } });
        c.blocks.forEach(function (b) {
          b.cmds.forEach(function (cm) {
            if (cm === o || cm._slot !== o._slot || (cm._tpl || 0) !== (o._tpl || 0) || cm.dev || cm.t !== "set") return;
            cm.dev = name;
            if (cm._after && opposite(name, o.cmd)) { cm.cmd = opposite(name, o.cmd); cm.args = ""; return; }
            if (!hasSet(devInfo(name), cm.cmd) && cm._slot !== "notify") { var f = smartAction(name); cm.cmd = f.cmd; cm.args = cm.args || f.args; }
          });
        });
      });
    }
    S.pick = false; S.pickAll = false;
    fetchRecent(name, function () { if (S.rule) renderInspector(); });
    changed(true);
    var miss = missingList();
    if (miss.length && !leafMissing(o) && !cmdMissing(o) && miss.some(function (x) { return !x.add; })) setTimeout(nextMissing, 250);
  }

  function showVersions() {
    getJSON("versions " + S.rule.name, function (data) {
      var list = data.versions || [];
      var h = list.length ? "" : '<div class="rg-mu">' + esc(t("noVersions")) + "</div>";
      list.slice().reverse().forEach(function (v, i) {
        var idx = list.length - 1 - i;
        h += '<details class="rg-card" style="padding:8px 12px"><summary class="rg-flex" style="cursor:pointer"><b>' + esc(ago(v.ts)) + "</b> <span class=\"rg-mu rg-small\">" + esc(v.note || "") +
          '</span></summary><pre style="white-space:pre-wrap;font-size:var(--fs-s,12px);background:var(--soft,#F6F7F9);padding:8px;border-radius:8px">' + esc(v.def) + "\n" +
          esc(Object.keys(v.attrs || {}).map(function (k) { return "attr " + k + " " + v.attrs[k]; }).join("\n")) + '</pre><button class="rg-btn sm" data-restore="' + idx + '">' + esc(t("restore")) + "</button></details>";
      });
      var $m = modal(t("versions") + " · " + S.rule.name, h, null);
      $m.css("z-index", 9600);
      $m.on("click", "[data-restore]", function () {
        var idx = $(this).data("restore");
        $m.remove();
        setCmd("restore " + S.rule.name + " " + idx, function (err) { if (err) toast(err); else { toast(t("saved")); openRule(S.rule.name); } });
      });
    });
  }

  /* ------------------------------------------------------------ recipes */

  function L2(slot, op, value, check, reading) {
    var num = isNumberText(value) && ["==", "!=", "<", ">", "<=", ">="].indexOf(op) >= 0;
    return { t: "cmp", check: !!check, dev: "", reading: reading || "", fmt: "", op: op, value: num ? { k: "number", v: value } : { k: "text", v: value }, _slot: slot };
  }
  function SET2(slot, c, args) { return { t: "set", dev: "", cmd: c, args: args || "", _slot: slot }; }
  function MSG(text) {
    var n = (S.catalog || []).filter(isNotifier)[0];
    return { t: "set", dev: n ? n.name : "", cmd: n && hasSet(n, "msg") && !hasSet(n, "message") ? "msg" : "message", args: text, _slot: "notify" };
  }
  function CASE(kind, cond, blocks, comment) {
    return { kind: kind, cond: cond, blocks: blocks.map(function (b) { return { cmds: b.cmds, wait: b.wait || "" }; }), comment: comment || "", attrs: {} };
  }
  var RECIPES = ["motion", "schedule", "dusk", "window", "appliance", "door", "leave", "empty"];
  var RECIPE_ICON = { motion: "light", schedule: "clock", dusk: "sun", window: "temp", appliance: "plug", door: "door", leave: "home", empty: "plus" };
  function recipe(name) {
    var de = S.lang === "DE";
    switch (name) {
      case "motion": return { cases: [
        CASE("if", L2("motion", "eq", "motion"), [{ cmds: [SET2("light", "on")] }], de ? "Bewegung" : "Motion"),
        CASE("else", null, [{ cmds: [SET2("light", "off")], wait: "180" }], de ? "Keine Bewegung mehr" : "No more motion")] };
      case "schedule": return { cases: [
        CASE("if", { t: "time", at: { k: "clock", v: "07:00" }, days: "8" }, [{ cmds: [SET2("switch", "on")] }], de ? "Morgens" : "Morning"),
        CASE("elseif", { t: "time", at: { k: "clock", v: "22:00" } }, [{ cmds: [SET2("switch", "off")] }], de ? "Abends" : "Evening")] };
      case "dusk": return { cases: [
        CASE("if", { t: "time", at: { k: "sun", event: "sunset", offset: 0, raw: "{sunset()}" } }, [{ cmds: [SET2("light", "on")] }], de ? "Abenddämmerung" : "Dusk"),
        CASE("elseif", { t: "time", at: { k: "clock", v: "23:00" } }, [{ cmds: [SET2("light", "off")] }], de ? "Nachtruhe" : "Night")] };
      case "window": return { cases: [
        CASE("if", L2("contact", "eq", "open"), [{ cmds: [SET2("thermostat", "desired-temp", "5")], wait: "60" }], de ? "Fenster offen" : "Window open"),
        CASE("else", null, [{ cmds: [SET2("thermostat", "desired-temp", "21")] }], de ? "Fenster zu" : "Window closed")] };
      case "appliance": return { cases: [
        CASE("if", L2("power", "<", "5", false, "power"), [{ cmds: [MSG(t("msgDone"))], wait: "180" }], de ? "Fertig" : "Done")] };
      case "door": return { cases: [CASE("if", L2("contact", "eq", "open"), [{ cmds: [MSG(t("msgDoor"))] }])], attrs: { "do": "always" } };
      case "leave": return { cases: [CASE("if", L2("presence", "eq", "absent"), [{ cmds: [SET2("light", "off")] }], de ? "Alle weg" : "Everybody left")] };
      default: return { cases: [CASE("if", { t: "and", items: [] }, [{ cmds: [] }])] };
    }
  }
  function newFromRecipe(name) {
    withCatalog(function () {
      var tpl = recipe(name), title = name === "empty" ? "" : t("r_" + name);
      S.rule = { name: "di_" + translit(title || "Automation").replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, ""), type: "DOIF", attrs: { alias: title, room: "" }, isNew: true, versions: 0, readings: {} };
      S.model = { mode: "fhem", def: "", error: "", cases: tpl.cases, attrs: tpl.attrs || {}, tail: "", name: "" };
      S.now = null; S.sim = null; S.whatIf = null; S.insp = "test";
      studioState();
      S.dirty = true;
      renderStudio();
      if (name !== "empty") setTimeout(nextMissing, 50);
    });
  }

  // own templates: the automation without its devices, every device gets a
  // slot of its kind, places of the same device are filled together
  var TPL_SLOTS = { light: "light", dimmer: "light", switch: "switch", fan: "switch", blind: "switch", contact: "contact", motion: "motion", thermostat: "thermostat", presence: "presence", notify: "notify" };
  function templateModel() {
    var ids = {}, n = 0;
    function blank(o) {
      if (!o.dev || o.dev === "$SELF" || o.dev === S.device) return;
      if (!ids[o.dev]) ids[o.dev] = ++n;
      var slot = TPL_SLOTS[devKind(o.dev)] || (o.t === "set" ? "switch" : "any");
      if (o.t === "cmp" && o.reading && powerReading(devInfo(o.dev)) === o.reading) slot = "power";
      o._slot = slot; o._tpl = ids[o.dev]; o.dev = "";
    }
    var m = clone({ cases: S.model.cases, attrs: S.model.attrs || {} });
    m.cases.forEach(function (c) {
      delete c.orig; delete c.cond_raw;
      walkLeaves(c.cond, blank);
      c.blocks.forEach(function (b) { delete b.raw; b.cmds.forEach(blank); });
    });
    return m;
  }
  function saveTemplate() {
    var body = '<div class="st-f"><label>' + esc(t("tplTitle")) + '</label><input class="rg-input" data-tt value="' + attr(S.rule.attrs.alias || "") + '" style="width:100%"></div>' +
      '<div class="st-f"><label>' + esc(t("tplDesc")) + '</label><input class="rg-input" data-td style="width:100%"></div>' +
      '<p class="rg-mu rg-small">' + esc(t("tplSaveD")) + " " + esc(t("tplCode")) + "</p>";
    modal(t("tplSave"), body, function ($b) {
      var title = $b.find("[data-tt]").val().trim();
      if (!title) { $b.find("[data-tt]").focus(); return false; }
      setData("template_save", { title: title, desc: $b.find("[data-td]").val().trim(), model: templateModel() }, function (err, res) {
        if (err) { toast(err); return; }
        var list = (S.overview.templates || []).filter(function (x) { return x.id !== res.id; });
        list.push({ id: res.id, title: title, desc: $b.find("[data-td]").val().trim(), model: templateModel() });
        S.overview.templates = list;
        toast(t("tplSaved"));
      });
    }, t("save"));
  }
  function newFromTemplate(id) {
    var tp = (S.overview.templates || []).filter(function (x) { return x.id === id; })[0];
    if (!tp) return;
    withCatalog(function () {
      var model = clone(tp.model);
      S.rule = { name: "di_" + translit(tp.title).replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, ""), type: "DOIF", attrs: { alias: tp.title, room: "" }, isNew: true, versions: 0, readings: {} };
      S.model = { mode: "fhem", def: "", error: "", cases: model.cases, attrs: model.attrs || {}, tail: "", name: "" };
      S.now = null; S.sim = null; S.insp = "test";
      studioState(); S.dirty = true;
      renderStudio();
      setTimeout(nextMissing, 50);
    });
  }

  // a suggestion of habits as new automation: changed here and saved, then
  // habits counts it as accepted (set <habits> adopted <n> <name>)
  function newFromHabit(dev, n) {
    cmd("get " + dev + " draft " + n, function (r) {
      var draft;
      try { draft = JSON.parse(r); } catch (e) { draft = { error: String(r || "") }; }
      if (draft.error) { toast(draft.error); return; }
      if (!draft.editable) { toast(t("habitModel")); return; }
      withCatalog(function () {
        getJSON("parse " + b64({ def: draft.def, attrs: draft.attrs || {}, name: "" }), function (data) {
          if (!data.model) { toast(data.error || t("error")); return; }
          var title = draft.title || "Habit";
          S.rule = { name: "di_" + translit(title).replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, ""), type: "DOIF", attrs: { alias: title, room: "", comment: draft.comment || "" }, isNew: true, versions: 0, readings: {}, habit: { device: dev, n: n } };
          S.model = data.model;
          S.now = null; S.sim = null; S.whatIf = null; S.insp = "test";
          studioState();
          S.dirty = true;
          renderStudio();
        });
      });
    });
  }

  /* ---------------------------------------------------------- start page */

  function renderHome($body) {
    var rules = S.overview.rules || [], words = plain(S.filter).split(/\s+/).filter(Boolean), byDevice = storageGet("group") === "device", health = S.overview.health || [], h = "", f = S.listFilter || "all";
    h += '<div class="hm-sec"><div class="hm-h"><b>' + esc(t("quick")) + "</b><span>" + esc(t("quickSub")) + '</span></div><div class="hm-rec">' + RECIPES.map(function (r) {
      return '<div class="hm-r" data-recipe="' + r + '"><div class="ic">' + icon(RECIPE_ICON[r]) + '</div><div class="n">' + esc(t("r_" + r)) + '</div><div class="d">' + esc(t("r_" + r + "D")) + "</div></div>";
    }).join("") + (S.overview.templates || []).map(function (tp) {
      return '<div class="hm-r hm-tpl" data-tpl="' + attr(tp.id) + '"><button type="button" class="rg-x" data-tpldel="' + attr(tp.id) + '" title="' + attr(t("del")) + '">' + icon("x", "s") + '</button><div class="ic">' + icon("wand") + '</div><div class="n">' + esc(tp.title) + '</div><div class="d">' + esc(tp.desc || t("tplOwn")) + "</div></div>";
    }).join("") + "</div></div>";
    var sugg = S.overview.habits || [];
    if (sugg.length) {
      h += '<div class="hm-sec"><div class="hm-h"><b>' + icon("wand", "s") + " " + esc(t("suggestions")) + "</b></div>" + sugg.slice(0, 4).map(function (s) {
        return '<div class="hm-sg"><div style="flex:1;min-width:200px">' + esc(s.text) + '</div><button class="st-btn sm" data-habit-edit data-dev="' + attr(s.device) + '" data-n="' + s.n + '">' + esc(t("edit")) +
          '</button><button class="st-btn sm p" data-habit="accept" data-dev="' + attr(s.device) + '" data-n="' + s.n + '">' + esc(t("accept")) +
          '</button><button class="st-btn sm" data-habit="reject" data-dev="' + attr(s.device) + '" data-n="' + s.n + '">' + esc(t("reject")) + "</button></div>";
      }).join("") + "</div>";
    }
    var warn = health.filter(function (x) { return x.severity !== "info"; });
    if (warn.length) h += '<div class="rg-hint" data-act="tab" data-tab="health" style="cursor:pointer">' + icon("warn") + "<span>" + esc(t("health")) + ": " + esc(t("hints", { n: warn.length })) + "</span></div>";
    h += '<div class="hm-h" style="margin-top:6px"><b>' + esc(t("allAuto")) + '</b></div><div class="hm-bar"><div class="st-search" style="margin:0;flex:1;max-width:380px">' + icon("search", "s") + '<input data-filter placeholder="' + attr(t("findAuto")) + '" value="' + attr(S.filter) + '"></div>' +
      '<div class="st-chips">' + ["all", "on", "off"].concat(Object.keys((S.overview && S.overview.paused) || {}).length ? ["paused"] : []).concat(["hint"]).map(function (k) { return '<span class="st-chip' + (f === k ? " on" : "") + '" data-lf="' + k + '">' + esc(t("f_" + k)) + "</span>"; }).join("") + "</div>" +
      '<div class="st-chips hm-by">' + ["room", "device"].map(function (k) { var on = byDevice === (k === "device"); return '<button type="button" class="st-chip' + (on ? " on" : "") + '" aria-pressed="' + on + '" data-by="' + k + '">' + esc(t(k === "room" ? "byRoom" : "byDevice")) + "</button>"; }).join("") + "</div>" + (window.freshUiViewSwitch ? window.freshUiViewSwitch() : "") + "</div>";
    if (!rules.length) h += '<div class="rg-card rg-mu">' + esc(t("nothingYet")) + "</div>";
    var shown = rules.filter(function (r) {
      if (words.length && !found(ruleText(r), words)) return false;
      r._problems = health.filter(function (x) { return x.rules.indexOf(r.name) >= 0 && x.severity !== "info"; }).length;
      return f === "on" ? !r.disabled : f === "off" ? r.disabled : f === "paused" ? pausedUntil(r.name) : f === "hint" ? r._problems : true;
    });
    if (rules.length && !shown.length) h += '<div class="rg-card rg-mu">' + esc(t("noHit")) + "</div>";
    (byDevice ? deviceGroups(shown, words) : roomGroups(shown, words, S.filter.trim())).forEach(function (g) {
      h += '<div class="rg-sh' + (g.main ? " hm-main" : "") + '">' + esc(g.title) + '</div><div class="hm-grid">' +
        g.rules.map(function (r) { return ruleCard(r, words, g.device); }).join("") + "</div>";
    });
    $body.html(h);
    $body.find("[data-filter]").on("input", function () {
      S.filter = this.value; var pos = this.selectionStart;
      renderHome($body); var el = $body.find("[data-filter]")[0]; el.focus(); el.setSelectionRange(pos, pos);
    });
  }

  /* search: all words have to be there, in any order; "kueche" finds "Küche" */
  function plain(text) { return translit(text).toLowerCase(); }
  function found(text, words) { return words.every(function (w) { return text.indexOf(w) >= 0; }); }
  function deviceText(name) { return plain(devLabel(name) + " " + name); }
  function ruleText(r) {
    return plain([r.name, r.alias, r.comment, r.room].join(" ")) + " " + r.reads.concat(r.writes).map(deviceText).join(" ");
  }
  function switchedHits(r, words) {
    return words.length ? r.writes.filter(function (d) { return found(deviceText(d), words); }) : [];
  }
  function byTitle(x, y) { return x.title.localeCompare(y.title, undefined, { sensitivity: "base", numeric: true }); }
  /* one group for each switched device: an automation that switches several
     devices stands in each of them, a search shows the devices found first */
  function deviceGroups(rules, words) {
    var groups = {}, none = [], any = rules.some(function (r) { return switchedHits(r, words).length; });
    rules.forEach(function (r) {
      var list = any ? switchedHits(r, words) : r.writes;
      if (!list.length) none.push(r);
      list.forEach(function (d) { (groups["_" + d] = groups["_" + d] || { title: devLabel(d), device: d, rules: [] }).rules.push(r); });
    });
    var out = Object.keys(groups).map(function (k) { return groups[k]; }).sort(byTitle);
    return none.length ? out.concat({ title: t(any ? "otherHits" : "switchesNone"), rules: none }) : out;
  }
  /* groups by room; a search shows the automations that switch a device of
     this name first */
  function roomGroups(rules, words, text) {
    var groups = {}, main = [];
    rules.forEach(function (r) {
      if (switchedHits(r, words).length) { main.push(r); return; }
      var room = (r.room || "").split(",").filter(function (x) { return x && x !== "Automations" && x !== "Regeln" && x !== "fhempy"; })[0] || t("noRoom");
      (groups["_" + room] = groups["_" + room] || { title: room, rules: [] }).rules.push(r);
    });
    var out = Object.keys(groups).map(function (k) { return groups[k]; }).sort(byTitle);
    if (!main.length) return out;
    var rest = out.reduce(function (all, g) { return all.concat(g.rules); }, []);
    return [{ title: t("switches_", { q: text }), main: true, rules: main }].concat(rest.length ? { title: t("otherHits"), rules: rest } : []);
  }
  function ruleCard(r, words, device) {
    var share = r.type === "DOIF" ? (r.visual === r.total ? "" : '<span class="rg-badge">' + esc(t("codeParts", { n: r.total - r.visual })) + "</span>") : '<span class="rg-badge v">' + esc(r.type) + "</span>";
    // the device looked for comes first, it may be the tenth of the automation
    var hits = device ? [device] : switchedHits(r, words);
    var switched = hits.concat(r.writes.filter(function (d) { return hits.indexOf(d) < 0; }));
    var writes = switched.slice(0, 3).map(function (d) { return hits.indexOf(d) >= 0 ? "<b>" + esc(devLabel(d)) + "</b>" : esc(devLabel(d)); }).join(", ") + (switched.length > 3 ? " +" + (switched.length - 3) : "");
    var reads = r.reads.slice(0, 3).map(devLabel).join(", ") + (r.reads.length > 3 ? " +" + (r.reads.length - 3) : "");
    return '<div class="hm-card' + (r.disabled ? " off" : "") + '" data-act="open" data-rule="' + attr(r.name) + '"><div class="t"><div class="n">' + esc(r.alias || r.name) + '</div>' + (r.disabled ? "" : '<button type="button" class="hm-pz" data-act="pause" data-rule="' + attr(r.name) + '" title="' + attr(t("pause")) + '">' + icon("pause", "s") + "</button>") + '<button class="rg-toggle' + (r.disabled ? "" : " on") + '" data-act="toggle" data-rule="' + attr(r.name) + '"></button></div>' +
      (pausedUntil(r.name) ? '<div><span class="rg-badge v hm-pzb">' + icon("pause", "s") + esc(t("pausedUntil", { t: ago(pausedUntil(r.name)) })) + '</span> <button type="button" class="st-btn sm" data-act="resume" data-rule="' + attr(r.name) + '">' + esc(t("resume")) + "</button></div>" : "") +
      '<div class="flow">' + (reads ? '<span class="a" title="' + attr(r.reads.map(devLabel).join(", ")) + '">' + icon("bolt", "s") + esc(reads) + "</span>" : "") + (writes ? '<span class="b" title="' + attr(switched.map(devLabel).join(", ")) + '">' + icon("play", "s") + "<i>" + writes + "</i></span>" : "") + "</div>" +
      (r.comment ? '<div class="d">' + esc(r.comment) + "</div>" : "") +
      '<div class="f">' + (r._problems ? '<span class="rg-badge a">' + icon("warn", "s") + r._problems + "</span>" : "") + share + '<span class="rg-mu rg-small rg-ml">' + esc(t("lastRun", { t: ago(r.last) })) + "</span></div></div>";
  }
  function cssHome() {
    if ($("#fhempyHomeCss").length) return;
    $("head").append('<style id="fhempyHomeCss">' +
      ".rg .st-search{position:relative}.rg .st-search input{width:100%;height:36px;border:1px solid var(--line);border-radius:10px;padding:0 10px 0 34px;font-size:var(--fs-m,14px);font-family:inherit;background:var(--card,#fff)}" +
      ".rg .st-search .rg-i{position:absolute;left:10px;top:9px;color:var(--mu2)}" +
      ".rg .st-chips{display:flex;flex-wrap:wrap;gap:6px}.rg .st-chip{height:30px;padding:0 12px;border-radius:15px;border:1px solid var(--line);display:inline-flex;align-items:center;font-size:var(--fs-m,13px);font-weight:600;color:var(--tx2,#3B434E);background:var(--card,#fff);cursor:pointer}" +
      ".rg .st-chip.on{background:var(--blue);border-color:var(--blue);color:var(--onblue,#fff)}" +
      ".rg .st-btn{height:30px;padding:0 12px;border-radius:15px;display:inline-flex;align-items:center;gap:6px;font-size:var(--fs-m,13px);font-weight:600;border:1px solid var(--line);background:var(--card,#fff);color:var(--tx);cursor:pointer;font-family:inherit}" +
      ".rg .st-btn.p{background:var(--blue);border-color:var(--blue);color:var(--onblue,#fff)}" +
      ".hm-sec{margin-bottom:18px}.hm-h{display:flex;align-items:baseline;gap:10px;margin:4px 0 10px;flex-wrap:wrap}.hm-h b{font-size:var(--fs-l,16px);display:inline-flex;gap:6px;align-items:center}.hm-h span{color:var(--mu);font-size:var(--fs-m,13px)}" +
      ".hm-tpl{position:relative}.hm-tpl .rg-x{position:absolute;top:6px;right:6px;opacity:.55}.hm-tpl .rg-x:hover{opacity:1}" +
      ".hm-rec{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}.hm-r[data-recipe=empty]{border-style:dashed;background:transparent}" +
      ".hm-r{background:var(--card,#fff);border:1px solid var(--line);border-radius:16px;padding:12px;cursor:pointer;transition:transform .08s,box-shadow .12s}" +
      ".hm-r:hover{transform:translateY(-1px);box-shadow:0 6px 18px rgba(16,24,40,.08);border-color:var(--blue3)}" +
      ".hm-r .ic{width:36px;height:36px;border-radius:11px;background:var(--blue2);color:var(--blue);display:grid;place-items:center;margin-bottom:8px}" +
      ".hm-r .n{font-weight:var(--fw-b,700)}.hm-r .d{color:var(--mu);font-size:var(--fs-s,12.5px);margin-top:2px}" +
      ".hm-sg{display:flex;gap:8px;align-items:center;background:var(--card,#fff);border:1px solid var(--violet2);border-left:4px solid var(--violet);border-radius:12px;padding:10px 12px;margin-bottom:8px;flex-wrap:wrap}" +
      ".hm-bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:4px}" +
      ".hm-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:10px}" +
      ".hm-card{background:var(--card,#fff);border:1px solid var(--line);border-radius:16px;padding:12px 14px;cursor:pointer;display:flex;flex-direction:column;gap:6px}" +
      ".hm-card:hover{border-color:var(--blue3);box-shadow:0 6px 18px rgba(16,24,40,.07)}.hm-card.off{opacity:.62}" +
      ".hm-pz{border:0;background:transparent;color:var(--mu2);cursor:pointer;padding:4px;border-radius:8px;display:inline-flex}.hm-pz:hover{background:var(--line2);color:var(--tx)}" +
      ".hm-pzb{display:inline-flex;gap:4px;align-items:center}" +
      ".hm-card .t{display:flex;align-items:center;gap:10px}.hm-card .n{font-weight:var(--fw-b,700);flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis}" +
      ".hm-card .flow{display:flex;gap:6px;flex-wrap:wrap;font-size:var(--fs-s,12.5px)}.hm-card .flow span{display:inline-flex;gap:4px;align-items:center;padding:2px 8px;border-radius:8px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".hm-card .flow .a{background:var(--amber2,#FFF6E5);color:var(--amber4,#8A5300)}.hm-card .flow .b{background:var(--green2,#E9F7EF);color:var(--green4,#11643D)}" +
      ".hm-card .flow i{font-style:normal;min-width:0;overflow:hidden;text-overflow:ellipsis}.hm-by .st-chip{font-family:inherit}" +
      ".hm-card .d{color:var(--mu);font-size:var(--fs-s,12.5px)}.hm-card .f{display:flex;gap:6px;align-items:center;margin-top:auto}" +
      "@media (max-width:820px){.hm-rec{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:44%;overflow-x:auto;padding-bottom:6px;scroll-snap-type:x mandatory}.hm-r{scroll-snap-align:start}.hm-grid{grid-template-columns:1fr}}" +
      "</style>");
  }

  /* --------------------------------------------------------------- values */

  function renderValues($body) {
    var vals = S.overview.values || [], res = S.overview.results || {}, h = '<div class="rg-hint info">' + icon("info") + "<span>" + esc(t("valuesHelp")) + "</span></div>";
    h += '<div class="rg-card rg-list" style="padding:0">';
    if (!vals.length) h += '<div class="rg-item rg-mu">' + esc(t("noValues")) + "</div>";
    vals.forEach(function (v) {
      h += '<div class="rg-item" data-act="openvalue" data-name="' + attr(v.name) + '"><div class="ic" style="color:var(--violet)">' + icon("temp") + '</div><div style="flex:1"><div class="n">' + esc(v.title || v.name) +
        '</div><div class="d">[' + esc(S.device + ":" + v.name) + "]</div></div><b>" + esc(res[v.name] !== undefined ? res[v.name] : "?") + " " + esc(v.unit || "") + "</b></div>";
    });
    h += '</div><div class="rg-flex" style="margin:16px 0 8px"><div class="rg-sh" style="margin:0">' + esc(t("inputsT")) + '</div><button class="rg-btn sm rg-ml" data-act="newinput">' + icon("plus", "s") + esc(t("newInput")) + "</button></div>";
    h += '<div class="rg-card">';
    (S.overview.inputs || []).forEach(function (inp) {
      var cur = res[inp.name] !== undefined ? res[inp.name] : inp["default"] || "";
      var control = inp.kind === "choice" ? '<select data-input="' + attr(inp.name) + '">' + String(inp.options || "").split(",").map(function (o) {
        return '<option' + (o === cur ? " selected" : "") + ">" + esc(o) + "</option>";
      }).join("") + "</select>" : '<input class="rg-input" data-input="' + attr(inp.name) + '" value="' + attr(cur) + '" style="width:120px">';
      h += '<div class="rg-q"><span><b>' + esc(inp.title || inp.name) + '</b> <span class="rg-mu rg-small">[' + esc(S.device + ":" + inp.name) + "]</span></span>" + control +
        '<button class="rg-x" data-act="delinput" data-name="' + attr(inp.name) + '">' + icon("trash", "s") + "</button></div>";
    });
    if (!(S.overview.inputs || []).length) h += '<div class="rg-mu">–</div>';
    h += '</div><div class="rg-sh" style="margin:16px 0 8px">' + esc(t("roomValuesT")) + '</div><div class="rg-hint info">' + icon("info") + "<span>" + esc(t("roomValuesHelp", { d: S.device })) + '</span></div><div class="rg-card rg-list" style="padding:0">';
    (S.overview.room_values || []).forEach(function (rv) {
      h += '<div class="rg-item"><div class="ic" style="color:var(--amber)">' + icon("home") + '</div><div style="flex:1"><div class="n">' + esc(roomTitle(rv)) +
        '</div><div class="d">[' + esc(S.device + ":" + rv.name) + "] · " + esc((rv.members || []).map(devLabel).join(", ") || "–") + "</div></div><b>" +
        esc(res[rv.name] !== undefined && res[rv.name] !== "" ? res[rv.name] : "?") + '</b><button class="rg-x" data-act="delroom" data-name="' + attr(rv.name) + '">' + icon("trash", "s") + "</button></div>";
    });
    if (!(S.overview.room_values || []).length) h += '<div class="rg-item rg-mu">–</div>';
    $body.html(h + "</div>");
  }

  function openValue(name) {
    var v = (S.overview.values || []).filter(function (x) { return x.name === name; })[0];
    S.value = v ? clone(v) : { title: "", name: "", unit: "min", rows: [{ op: "start", amount: { k: "fixed", v: 10 } }], min: "", max: "", round: "" };
    S.valueOld = v ? v.name : "";
    withCatalog(function () { renderValueEditor(); });
  }

  function amountHtml(row, ri) {
    var a = row.amount || { k: "fixed", v: 0 }, h = '<select data-vf="kind" data-row="' + ri + '"><option value="fixed"' + (a.k === "fixed" ? " selected" : "") + ">" + esc(t("fixed")) +
      '</option><option value="source"' + (a.k === "source" ? " selected" : "") + ">" + esc(t("dependsOn")) + "</option></select>";
    if (a.k === "fixed") return h + '<input class="rg-input" data-vf="fixed" data-row="' + ri + '" value="' + attr(a.v) + '" style="width:90px">';
    var s = a.source || { k: "reading" }, mp = a.map || { mode: "direct" };
    h += '<select data-vf="src" data-row="' + ri + '">' + ["reading", "history", "time", "input", "value"].map(function (k) {
      return '<option value="' + k + '"' + (s.k === k ? " selected" : "") + ">" + esc(t("src_" + k)) + "</option>";
    }).join("") + "</select>";
    if (s.k === "reading" || s.k === "history") {
      h += '<span class="rg-tok ' + (s.dev ? "dev" : "miss") + '" data-vf="dev" data-row="' + ri + '">' + esc(devLabel(s.dev)) + '</span><select data-vf="reading" data-row="' + ri + '">' + readingOptions(s.dev, s.reading || "state") + "</select>";
      if (s.k === "history") {
        h += '<select data-vf="func" data-row="' + ri + '">' + ["sum", "min", "max", "avg", "count", "since"].map(function (f) {
          return '<option value="' + f + '"' + (s.func === f ? " selected" : "") + ">" + esc(t("f_" + f)) + "</option>";
        }).join("") + '</select><input class="rg-input" data-vf="hours" data-row="' + ri + '" value="' + attr(s.hours || 24) + '" style="width:70px"><span class="rg-mu rg-small">' + esc(t("hours")) + "</span>";
      }
    } else if (s.k === "time") {
      h += '<select data-vf="part" data-row="' + ri + '">' + ["hour", "weekday", "month"].map(function (p) {
        return '<option value="' + p + '"' + (s.part === p ? " selected" : "") + ">" + esc(t(p)) + "</option>";
      }).join("") + "</select>";
    } else {
      var list = s.k === "input" ? (S.overview.inputs || []) : (S.overview.values || []).filter(function (x) { return x.name !== S.value.name; });
      h += '<select data-vf="sname" data-row="' + ri + '"><option value=""></option>' + list.map(function (x) {
        return '<option value="' + attr(x.name) + '"' + (s.name === x.name ? " selected" : "") + ">" + esc(x.title || x.name) + "</option>";
      }).join("") + "</select>";
    }
    h += '<select data-vf="mode" data-row="' + ri + '">' + ["direct", "per", "steps", "values", "linear"].map(function (k) {
      return '<option value="' + k + '"' + (mp.mode === k ? " selected" : "") + ">" + esc(t("m_" + k)) + "</option>";
    }).join("") + "</select>";
    if (mp.mode === "per") h += '<span class="rg-op">×</span><input class="rg-input" data-vf="per" data-row="' + ri + '" value="' + attr(mp.v || "") + '" style="width:80px">';
    if (mp.mode === "steps" || mp.mode === "values" || mp.mode === "linear") {
      var items = mp.mode === "steps" ? mp.steps || [] : mp.mode === "values" ? mp.values || [] : (mp.points || []).map(function (p) { return { x: p[0], v: p[1] }; });
      h += '<div style="flex-basis:100%;padding-left:20px">';
      items.forEach(function (it, k) {
        h += '<div class="rg-flex" style="margin:4px 0">';
        if (mp.mode === "steps") h += '<span class="rg-mu rg-small">' + esc(t("from")) + '</span><input class="rg-input" data-vm="from" data-row="' + ri + '" data-k="' + k + '" value="' + attr(it.from) + '" style="width:70px"><span class="rg-mu rg-small">' + esc(t("to")) + '</span><input class="rg-input" data-vm="to" data-row="' + ri + '" data-k="' + k + '" value="' + attr(it.to) + '" style="width:70px">';
        else if (mp.mode === "values") h += '<input class="rg-input" data-vm="value" data-row="' + ri + '" data-k="' + k + '" value="' + attr(it.value) + '" style="width:140px">';
        else h += '<input class="rg-input" data-vm="x" data-row="' + ri + '" data-k="' + k + '" value="' + attr(it.x) + '" style="width:70px">';
        h += '<span class="rg-op">→</span><input class="rg-input" data-vm="v" data-row="' + ri + '" data-k="' + k + '" value="' + attr(it.v) + '" style="width:80px"><button class="rg-x" data-vact="delitem" data-row="' + ri + '" data-k="' + k + '">' + icon("x", "s") + "</button></div>";
      });
      h += '<div class="rg-flex"><span class="rg-tok add" data-vact="additem" data-row="' + ri + '">' + icon("plus", "s") + "</span>";
      if (mp.mode !== "linear") h += '<span class="rg-mu rg-small">' + esc(t("otherwise")) + '</span><input class="rg-input" data-vf="else" data-row="' + ri + '" value="' + attr(mp["else"] === undefined ? "" : mp["else"]) + '" style="width:80px">';
      h += "</div></div>";
    }
    return h;
  }

  function onlyIfText(tree) {
    if (!tree) return "";
    var parts = [];
    (function walk(n) {
      if (!n) return;
      if (isGroup(n)) { n.items.forEach(walk); return; }
      if (n.t === "cmp") parts.push(devLabel(n.dev) + (n.reading ? ":" + n.reading : "") + " " + (OPS[S.lang][n.op] || n.op) + " " + valueLabel(n.value));
      else if (n.t === "range") parts.push(t("between") + " " + timeLabel(n.from) + "–" + timeLabel(n.to));
      else parts.push(n.t);
    })(tree);
    return parts.join(" " + t("and").toLowerCase() + " ");
  }

  function renderValueEditor(receipt) {
    var v = S.value, $root = $("#fhempyRegeln");
    var h = '<div class="rg"><div class="rg-head"><button class="rg-btn q" data-vact="back">' + icon("back") + esc(t("back")) + "</button><h2>" + esc(v.title || t("newValue")) +
      '</h2><button class="rg-btn p rg-ml" data-vact="save">' + esc(t("save")) + "</button></div><div class=\"rg-grid\"><div>";
    h += '<div class="rg-card rg-flex"><label class="rg-mu rg-small">' + esc(t("valueTitle")) + '</label><input class="rg-input" data-vf="title" value="' + attr(v.title) + '" style="flex:1;min-width:160px">' +
      '<label class="rg-mu rg-small">' + esc(t("unit")) + '</label><select data-vf="unit">' + ["", "s", "min", "h", "%", "°C", "mm", "kWh"].map(function (u) {
        return '<option value="' + attr(u) + '"' + ((v.unit || "") === u ? " selected" : "") + ">" + esc(u || "–") + "</option>";
      }).join("") + "</select></div>";
    h += '<div class="rg-card rg-receipt">';
    v.rows.forEach(function (row, ri) {
      var step = receipt && receipt.steps ? receipt.steps[ri] : null;
      h += '<div class="rr"><select data-vf="op" data-row="' + ri + '">' + ["start", "mul", "add", "sub", "set"].map(function (o) {
        return '<option value="' + o + '"' + (row.op === o ? " selected" : "") + ">" + esc(t(o)) + "</option>";
      }).join("") + "</select>" + amountHtml(row, ri) +
        '<span class="rg-tok add rg-small" data-vact="onlyif" data-row="' + ri + '">' + esc(t("onlyIf")) + (row.only_if ? ": " + esc(onlyIfText(row.only_if)) : "") + "</span>" +
        (row.only_if ? '<button class="rg-x" data-vact="delonlyif" data-row="' + ri + '">' + icon("x", "s") + "</button>" : "") +
        '<span class="sum">' + (step ? (step.error ? '<span class="rg-badge r">' + esc(t("unknown")) + "</span>" : step.skipped ? '<span class="rg-mu">–</span>' :
          esc((step.raw !== null && step.raw !== undefined && row.amount.k === "source" ? "(" + String(step.raw).slice(0, 16) + ") " : "") + fmt(step.result))) : "") + "</span>" +
        (v.rows.length > 1 ? '<button class="rg-x" data-vact="delrow" data-row="' + ri + '">' + icon("trash", "s") + "</button>" : "") + "</div>";
    });
    h += '<div class="rg-flex" style="margin-top:8px"><span class="rg-tok add" data-vact="addrow">' + icon("plus", "s") + esc(t("addRow")) + "</span></div>";
    h += '<div class="rg-flex" style="margin-top:12px"><span class="rg-mu rg-small">' + esc(t("limits")) + ": " + esc(t("min")) + '</span><input class="rg-input" data-vf="min" value="' + attr(v.min || "") + '" style="width:70px">' +
      '<span class="rg-mu rg-small">' + esc(t("max")) + '</span><input class="rg-input" data-vf="max" value="' + attr(v.max || "") + '" style="width:70px"><span class="rg-mu rg-small">' + esc(t("round")) +
      '</span><input class="rg-input" data-vf="round" value="' + attr(v.round || "") + '" style="width:70px"></div>';
    h += '<div class="tot"><span>' + esc(t("result")) + "</span><span>" + esc(receipt ? (receipt.result === null ? t("unknown") : receipt.text + " " + (v.unit || "")) : "…") + "</span></div></div>";
    var name = v.name || (v.title ? v.title.replace(/[äöüÄÖÜß]/g, function (c) { return { "ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss" }[c]; }).replace(/[^A-Za-z0-9_]+/g, "_").replace(/^_|_$/g, "") : "Name");
    h += '<div class="rg-hint info rg-small">' + esc(t("useIn", { a: "[" + S.device + ":" + name + "]", b: "[" + S.device + ":" + name + (["min", "h"].indexOf(v.unit) >= 0 ? "_s" : "") + "]" })) + "</div>";
    h += "</div><div class=\"rg-side\">" + (S.valueOld ? '<div class="rg-card"><button class="rg-btn sm r" data-vact="delete">' + icon("trash", "s") + esc(t("del")) + "</button></div>" : "") + "</div></div></div>";
    $root.html(h);
    if (!receipt) previewValue();
  }
  function fmt(n) { return n === null || n === undefined ? "" : Math.round(n * 100) / 100; }
  var previewTimer = null;
  function previewValue() {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(function () {
      getJSON("value_preview " + b64({ value: S.value }), function (data) { if (S.value) renderValueEditor(data); });
    }, 300);
  }

  function bindValues($root) {
    $root.on("change", "[data-vf]", function () {
      if (!S.value) return;
      var f = $(this).data("vf"), ri = $(this).data("row"), v = S.value, row = typeof ri === "number" ? v.rows[ri] : null, val = $(this).val();
      var src = row && row.amount && row.amount.source;
      switch (f) {
        case "title": case "unit": case "min": case "max": case "round": v[f] = val; break;
        case "op": row.op = val; break;
        case "kind": row.amount = val === "fixed" ? { k: "fixed", v: 0 } : { k: "source", source: { k: "reading", dev: "", reading: "state" }, map: { mode: "direct" } }; break;
        case "fixed": row.amount.v = parseFloat(String(val).replace(",", ".")) || 0; break;
        case "src": row.amount.source = { k: val, dev: src.dev || "", reading: src.reading || "state", func: "sum", hours: 24, part: "hour", name: "" }; break;
        case "reading": src.reading = val; break;
        case "func": src.func = val; break;
        case "hours": src.hours = parseFloat(val) || 24; break;
        case "part": src.part = val; break;
        case "sname": src.name = val; break;
        case "mode":
          row.amount.map = { mode: val, v: 1, steps: [{ from: "", to: "", v: 0 }], values: [{ value: "", v: 100 }], points: [[0, 0], [10, 10]], "else": "" }; break;
        case "per": row.amount.map.v = parseFloat(val) || 0; break;
        case "else": row.amount.map["else"] = val; break;
      }
      renderValueEditor();
    });
    $root.on("change", "[data-vm]", function () {
      var ri = $(this).data("row"), k = $(this).data("k"), f = $(this).data("vm"), mp = S.value.rows[ri].amount.map, val = $(this).val();
      if (mp.mode === "linear") { mp.points[k][f === "x" ? 0 : 1] = parseFloat(val) || 0; }
      else { var list = mp.mode === "steps" ? mp.steps : mp.values; list[k][f] = f === "v" ? parseFloat(val) || 0 : val; }
      renderValueEditor();
    });
    $root.on("click", "[data-vact],[data-vf=dev]", function (e) {
      if (!S.value) return;
      e.stopPropagation();
      var act = $(this).data("vact") || "dev", ri = $(this).data("row"), v = S.value, row = typeof ri === "number" ? v.rows[ri] : null;
      switch (act) {
        case "back": S.value = null; loadOverview(render); break;
        case "save":
          setData("value_save", { value: v, old_name: S.valueOld }, function (err) {
            if (err) { toast(err); return; }
            toast(t("saved")); S.value = null; loadOverview(render);
          }); break;
        case "delete":
          if (!window.confirm(t("confirmDelete", { n: v.title || v.name }))) return;
          setCmd("value_delete " + S.valueOld, function () { S.value = null; loadOverview(render); }); break;
        case "dev": pickDevice(function (name) { row.amount.source.dev = name; row.amount.source.reading = "state"; renderValueEditor(); }); break;
        case "addrow": v.rows.push({ op: "add", amount: { k: "fixed", v: 0 } }); renderValueEditor(); break;
        case "delrow": v.rows.splice(ri, 1); renderValueEditor(); break;
        case "additem":
          var mp = row.amount.map;
          if (mp.mode === "steps") mp.steps.push({ from: "", to: "", v: 0 });
          else if (mp.mode === "values") mp.values.push({ value: "", v: 0 });
          else mp.points.push([0, 0]);
          renderValueEditor(); break;
        case "delitem":
          var m2 = row.amount.map, list = m2.mode === "steps" ? m2.steps : m2.mode === "values" ? m2.values : m2.points;
          list.splice($(this).data("k"), 1); renderValueEditor(); break;
        case "onlyif":
          var tree = row.only_if ? (isGroup(row.only_if) ? row.only_if.items[0] : row.only_if) : newLeaf("cmp");
          editLeaf(clone(tree), function (leaf) { leaf.check = true; row.only_if = leaf; renderValueEditor(); }, !row.only_if); break;
        case "delonlyif": delete row.only_if; renderValueEditor(); break;
      }
    });
  }

  function newInput() {
    var body = "<label>" + esc(t("valueTitle")) + '</label><input class="rg-input" data-f="title"><label>' + esc(t("inputKind")) + '</label><select data-f="kind"><option value="number">' +
      esc(t("number")) + '</option><option value="choice">' + esc(t("choice")) + "</option></select><label>" + esc(t("options")) + '</label><input class="rg-input" data-f="options" placeholder="S,M,L">' +
      "<label>" + esc(t("current")) + '</label><input class="rg-input" data-f="default">';
    modal(t("newInput"), body, function ($b) {
      var item = { title: $b.find('[data-f="title"]').val(), kind: $b.find('[data-f="kind"]').val(), options: $b.find('[data-f="options"]').val(), "default": $b.find('[data-f="default"]').val() };
      setData("input_save", { input: item }, function (err) { if (err) toast(err); loadOverview(render); });
    });
  }

  /* ------------------------------------------------------------------ map */

  function renderMap($body) {
    var h = '<div class="rg-card"><div class="rg-flex" style="margin-bottom:8px"><b>' + esc(t("focus")) + '</b><select data-focus>' +
      '<option value="house:">' + esc(t("house")) + "</option>" + (S.overview.rooms || []).map(function (r) {
        return '<option value="room:' + attr(r) + '"' + (S.focus.kind === "room" && S.focus.id === r ? " selected" : "") + ">" + esc(t("room") + ": " + r) + "</option>";
      }).join("") + (S.focus.kind === "device" || S.focus.kind === "rule" ? '<option selected value="' + attr(S.focus.kind + ":" + S.focus.id) + '">' + esc(devLabel(S.focus.id)) + "</option>" : "") +
      '</select><button class="rg-btn sm" data-act="focusdev">' + icon("search", "s") + esc(t("device")) + '</button>' +
      '<span class="rg-mu rg-small rg-ml">' + esc(t("zoomHint")) + '</span></div>' +
      '<div class="rg-map" data-map><div class="rg-mu" style="padding:12px">' + esc(t("loading")) + "</div></div></div>" +
      '<div class="rg-card"><b>' + esc(t("whyQ")) + '</b><div class="rg-flex" style="margin-top:8px"><button class="rg-btn sm" data-act="why">' + icon("search", "s") + esc(t("chooseDevice")) + '</button></div><div data-why></div></div>';
    $body.html(h);
    getJSONReady("graph " + S.focus.kind + (S.focus.id ? " " + S.focus.id : ""), function (data) {
      var $m = $body.find("[data-map]");
      $m.html(graphSvg(data));
      panZoom($m);
    });
  }

  function renderHealth($body) {
    $body.html('<div class="rg-card"><b>' + esc(t("health")) + "</b>" + healthView(S.overview.health || []) + "</div>");
  }

  // the relation map: mouse wheel or pinch zooms at the pointer, dragging
  // moves it, the buttons zoom, "fit" shows everything. The view box of the
  // SVG is changed, so lines and text stay sharp.
  function panZoom($m) {
    var svg = $m.find("svg")[0];
    if (!svg) return;
    var full = svg.viewBox.baseVal, base = { x: full.x, y: full.y, w: full.width, h: full.height };
    var v = { x: base.x, y: base.y, w: base.w, h: base.h }, pointers = {}, drag = null, moved = false, pinch = null;
    function apply() { svg.setAttribute("viewBox", v.x + " " + v.y + " " + v.w + " " + v.h); }
    function fit() {
      var box = svg.getBoundingClientRect(), ratio = box.height ? box.width / box.height : 1, w = base.w, h = base.h;
      if (w / h < ratio) w = h * ratio; else h = w / ratio;
      v = { x: base.x - (w - base.w) / 2, y: base.y - (h - base.h) / 2, w: w, h: h };
      apply();
    }
    function point(cx, cy) {
      var box = svg.getBoundingClientRect();
      return { x: v.x + (cx - box.left) / box.width * v.w, y: v.y + (cy - box.top) / box.height * v.h, box: box };
    }
    function zoom(factor, cx, cy) {
      var p = point(cx, cy), w = Math.min(Math.max(v.w * factor, base.w / 12), base.w * 6), f = w / v.w;
      v = { x: p.x - (p.x - v.x) * f, y: p.y - (p.y - v.y) * f, w: w, h: v.h * f };
      apply();
    }
    function center() { var b = svg.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }
    $m.append('<div class="rg-zoom"><button type="button" data-z="in" title="+">+</button><button type="button" data-z="out" title="−">−</button>' +
      '<button type="button" data-z="fit" title="' + attr(t("zoomFit")) + '">' + icon("maximize", "s") + "</button></div>");
    $m.find("[data-z]").on("click", function (e) {
      e.stopPropagation();
      var z = $(this).data("z"), c = center();
      if (z === "fit") fit(); else zoom(z === "in" ? 0.8 : 1.25, c[0], c[1]);
    });
    svg.addEventListener("wheel", function (e) {
      e.preventDefault();
      zoom(Math.pow(1.0015, e.deltaY * (e.deltaMode === 1 ? 30 : 1)), e.clientX, e.clientY);
    }, { passive: false });
    svg.addEventListener("pointerdown", function (e) {
      if (e.button !== undefined && e.button > 0) return;
      pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
      var ids = Object.keys(pointers);
      if (ids.length === 1) { drag = { x: e.clientX, y: e.clientY, vx: v.x, vy: v.y }; moved = false; }
      else if (ids.length === 2) {
        var a = pointers[ids[0]], b = pointers[ids[1]];
        pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, w: v.w };
        drag = null;
      }
    });
    svg.addEventListener("pointermove", function (e) {
      if (!pointers[e.pointerId]) return;
      pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
      var ids = Object.keys(pointers);
      if (pinch && ids.length === 2) {
        var a = pointers[ids[0]], b = pointers[ids[1]], d = Math.hypot(a.x - b.x, a.y - b.y) || 1;
        zoom(pinch.w * pinch.d / d / v.w, (a.x + b.x) / 2, (a.y + b.y) / 2);
        moved = true;
        return;
      }
      if (!drag) return;
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;
      if (!moved) { moved = true; try { svg.setPointerCapture(e.pointerId); } catch (err) { /* old browsers */ } $m.addClass("grab"); }
      var box = svg.getBoundingClientRect();
      v.x = drag.vx - dx / box.width * v.w;
      v.y = drag.vy - dy / box.height * v.h;
      apply();
    });
    function up(e) {
      delete pointers[e.pointerId];
      if (Object.keys(pointers).length < 2) pinch = null;
      if (!Object.keys(pointers).length) { drag = null; $m.removeClass("grab"); }
    }
    svg.addEventListener("pointerup", up);
    svg.addEventListener("pointercancel", up);
    // a drag isn't a click on the device or rule under the pointer
    svg.addEventListener("click", function (e) { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
    fit();
  }

  function healthView(list) {
    if (!list.length) return '<div class="rg-hint ok" style="margin-top:8px">' + icon("check") + esc(t("healthOk")) + "</div>";
    return list.map(function (f, i) {
      var cls = f.severity === "error" ? "err" : f.severity === "warn" ? "" : "info", text = "";
      switch (f.kind) {
        case "conflict": text = t("h_conflict", { d: devLabel(f.devices[0]) }) + (f.params.flaps ? " " + t("h_flaps", { n: f.params.flaps }) : ""); break;
        case "loop": text = f.rules.length > 1 ? t("h_loop") : t("h_selfloop"); break;
        case "missing": text = t("h_missing", { d: f.devices.join(", ") }); break;
        case "dead": text = f.params.last ? t("h_dead", { n: f.params.days }) : t("h_deadNever"); break;
        case "duplicate": text = t("h_duplicate"); break;
        case "error": text = t("h_error", { t: f.params.text }); break;
        case "unused_value": text = t("h_unused_value", { t: f.params.title }); break;
        default: text = f.kind;
      }
      var h = '<div class="rg-hint ' + cls + '" style="margin-top:8px;flex-direction:column;align-items:stretch">' + "<span>" + esc(text) + '</span><div class="rg-chips">' +
        f.rules.map(function (r) { return '<span class="rg-chip" data-act="open" data-rule="' + attr(r) + '">' + esc(devLabel(r)) + "</span>"; }).join("") + "</div>";
      if (f.fix === "precedence") {
        h += '<div class="rg-chips">' + (f.params.doifs || f.rules).map(function (r) {
          return '<button class="rg-btn sm" data-act="precedence" data-winner="' + attr(r) + '" data-f="' + i + '">' + esc(t("wins", { r: devLabel(r) })) + "</button>";
        }).join("") + "</div>";
      }
      if (f.fix === "disable") h += '<div><button class="rg-btn sm" data-act="toggle" data-rule="' + attr(f.rules[0]) + '">' + esc(t("disableRule")) + "</button></div>";
      return h + "</div>";
    }).join("");
  }

  function graphSvg(data) {
    var nodes = data.nodes || [], edges = data.edges || [];
    if (!nodes.length) return '<div class="rg-mu">–</div>';
    var written = {}, read = {};
    edges.forEach(function (e) { if (e.from.indexOf("rule:") === 0) written[e.to] = true; else read[e.from] = true; });
    var cols = [[], [], []];
    nodes.forEach(function (n) {
      if (n.kind === "rule") cols[1].push(n);
      else if (written[n.id]) cols[2].push(n);
      else cols[0].push(n);
    });
    cols.forEach(function (c) { c.sort(function (a, b) { return (a.alias || a.name).localeCompare(b.alias || b.name); }); });
    var rowH = 38, width = 760, colX = [4, 274, 544], boxW = 212;
    var height = Math.max(cols[0].length, cols[1].length, cols[2].length) * rowH + 40;
    var pos = {};
    cols.forEach(function (c, ci) {
      var offset = (height - 30 - c.length * rowH) / 2 + 30;
      c.forEach(function (n, k) { pos[n.id] = { x: colX[ci], y: offset + k * rowH, col: ci }; });
    });
    var svg = '<svg viewBox="0 0 ' + width + " " + height + '" style="min-height:' + Math.min(height, 200) + 'px">';
    [t("inputs"), t("rules"), t("outputs")].forEach(function (label, ci) {
      svg += '<text x="' + (colX[ci] + 4) + '" y="16" font-size="12" font-weight="700" style="fill:var(--mu)">' + esc(label.toUpperCase()) + "</text>";
    });
    edges.forEach(function (e) {
      var a = pos[e.from], b = pos[e.to];
      if (!a || !b) return;
      var x1 = a.x + boxW, y1 = a.y + 15, x2 = b.x, y2 = b.y + 15, back = a.col >= b.col;
      if (back) { x1 = a.x; x2 = b.x + boxW; }
      var mx = (x1 + x2) / 2, d = back ? "M" + x1 + "," + y1 + " C" + (x1 - 60) + "," + y1 + " " + (x2 + 60) + "," + y2 + " " + x2 + "," + y2 : "M" + x1 + "," + y1 + " C" + mx + "," + y1 + " " + mx + "," + y2 + " " + x2 + "," + y2;
      var color = e.from.indexOf("rule:") === 0 ? "var(--blue)" : e.trigger ? "var(--amber)" : "var(--mu2)";
      svg += '<path d="' + d + '" fill="none" style="stroke:' + color + '" stroke-width="1.6"' + (e.trigger || e.from.indexOf("rule:") === 0 ? "" : ' stroke-dasharray="4 4"') + ' opacity=".8"><title>' +
        esc((e.readings || []).join(", ") + (e.values || []).join(", ")) + "</title></path>";
    });
    nodes.forEach(function (n) {
      var p = pos[n.id], fill = n.kind === "rule" ? (n.disabled ? "var(--soft,#EDEFF2)" : "var(--violet2)") : n.missing ? "var(--red2)" : n.kind === "time" ? "var(--amber2)" : "var(--blue2)";
      var label = n.kind === "time" ? t("time") : (n.alias || n.name);
      var act = n.kind === "rule" ? "maprule" : n.kind === "time" ? "" : "mapdev";
      svg += '<g class="node" data-act="' + act + '" data-id="' + attr(n.name) + '"><rect x="' + p.x + '" y="' + p.y + '" width="' + boxW + '" height="30" rx="9" style="fill:' + fill + ';stroke:var(--line)"/>' +
        '<text x="' + (p.x + 10) + '" y="' + (p.y + 19) + '" font-size="12.5" font-weight="600" style="fill:var(--tx)">' + esc(label.length > 26 ? label.slice(0, 25) + "…" : label) + "</text>" +
        (n.state !== undefined && n.kind !== "rule" ? '<text x="' + (p.x + boxW - 8) + '" y="' + (p.y + 19) + '" font-size="11" text-anchor="end" style="fill:var(--mu)">' + esc(String(n.state).slice(0, 10)) + "</text>" : "") + "</g>";
    });
    return svg + "</svg>";
  }

  function showWhy($target, device) {
    $target.html('<div class="rg-mu">' + esc(t("loading")) + "</div>");
    getJSON("why " + device, function (w) {
      var h = '<div style="margin-top:8px"><b>' + esc(devLabel(device)) + "</b>: " + esc(w.value || "?") + ' <span class="rg-mu rg-small">' + esc(ago(w.ts)) + "</span></div>";
      if (w.causes && w.causes.length) {
        w.causes.forEach(function (c) {
          h += '<div class="rg-hint ok" style="margin-top:6px;flex-direction:column;align-items:stretch"><span>' + esc(t("whyCause", { r: devLabel(c.rule), t: ago(c.ts) })) + (c.cmd ? " (" + esc(c.cmd) + ")" : "") + "</span>" +
            (c.trigger ? '<span class="rg-small">' + esc(t("whyTrigger", { t: c.trigger })) + "</span>" : "") + '<div><span class="rg-chip" data-act="open" data-rule="' + attr(c.rule) + '">' + esc(t("open")) + "</span></div></div>";
        });
      } else if (w.manual) h += '<div class="rg-hint info" style="margin-top:6px">' + esc(t("whyManual")) + "</div>";
      else h += '<div class="rg-hint info" style="margin-top:6px">' + esc(t("whyNoChange")) + "</div>";
      if (w.candidates && w.candidates.length) {
        h += '<div class="rg-small rg-mu" style="margin-top:8px">' + esc(t("candidates")) + '</div><div class="rg-chips">' + w.candidates.map(function (c) {
          return '<span class="rg-chip" data-act="open" data-rule="' + attr(c.rule) + '">' + esc(devLabel(c.rule)) + " → " + esc(c.values.join(" / ")) + "</span>";
        }).join("") + "</div>";
      }
      $target.html(h);
    });
  }

  /* ----------------------------------------------------------------- plan */

  function renderPlan($body) {
    $body.html('<div class="rg-card rg-mu">' + esc(t("loading")) + "</div>");
    getJSON("plan", function (data) {
      var list = data.plan || [], now = data.now, h = '<div class="rg-card rg-plan"><div class="rg-sh" style="margin-top:0">' + esc(t("today")) + "</div>", drawn = false;
      list.forEach(function (e) {
        if (!drawn && e.ts >= now) { h += '<div class="nowl"><span>' + esc(t("nowLine") + " " + clockOf(now)) + "</span></div>"; drawn = true; }
        var kind = e.kind === "done" ? t("planDone") : e.kind === "wait" ? t("planWait") : e.kind === "at" ? t("planAt") : t("planTimer");
        h += '<div class="pe' + (e.ts < now ? " past" : "") + '"><span class="tm">' + esc(clockOf(e.ts)) + '</span><span class="rg-chip" data-act="open" data-rule="' + attr(e.rule) + '">' + esc(e.alias || e.rule) +
          '</span><span class="rg-badge ' + (e.kind === "done" ? "g" : e.kind === "wait" ? "a" : "v") + '">' + esc(kind) + "</span>" + (e["case"] !== null && e["case"] !== undefined ? '<span class="rg-mu rg-small">' + esc(t("caseN", { n: e["case"] + 1 })) + "</span>" : "") +
          '<span class="rg-small" style="color:var(--blue4,#1F5E9E)">' + esc((e.writes || []).join("; ")) + "</span>" + (e.days ? '<span class="rg-mu rg-small">' + esc(daysLabel(e.days)) + "</span>" : "") + "</div>";
      });
      if (!drawn) h += '<div class="nowl"><span>' + esc(t("nowLine") + " " + clockOf(now)) + "</span></div>";
      if (!list.filter(function (e) { return e.ts >= now; }).length) h += '<div class="rg-mu" style="margin-top:12px">' + esc(t("planEmpty")) + "</div>";
      $body.html(h + "</div>");
    });
  }

  function renderChanges($body) {
    getJSON("changes", function (data) {
      var list = data.changes || [], h = '<div class="rg-card rg-list" style="padding:0">';
      if (!list.length) h += '<div class="rg-item rg-mu">' + esc(t("noChanges")) + "</div>";
      list.forEach(function (c) {
        h += '<div class="rg-item" data-act="open" data-rule="' + attr(c.rule) + '"><span class="rg-mu rg-small" style="width:110px">' + esc(ago(c.ts)) + '</span><b>' + esc(devLabel(c.rule)) +
          '</b><span class="rg-badge">' + esc(t("c_" + c.action)) + '</span><span class="rg-mu rg-small">' + esc(c.detail || "") + "</span></div>";
      });
      $body.html(h + "</div>");
    });
  }

  /* --------------------------------------------------------------- global */

  /* ---------------------------------------------------------- page shell */

  function render() {
    var $root = $("#fhempyRegeln");
    renderStudio();
    var tabs = ["rules", "values", "map", "health", "plan", "changes"];
    var health = (S.overview.health || []).filter(function (f) { return f.severity !== "info"; }).length;
    var html = '<div class="rg"><div class="rg-head"><h2>' + esc(t("title")) + '</h2><div class="rg-tabs">' + tabs.map(function (tab) {
      return '<a class="' + (S.tab === tab ? "on" : "") + '" data-tab="' + tab + '">' + esc(t(tab)) + (tab === "health" && health ? ' <span class="rg-badge a">' + health + "</span>" : "") + "</a>";
    }).join("") + '</div>' + (S.tab === "rules" ? '<button class="rg-btn p rg-ml" data-recipe="empty">' + icon("plus", "s") + esc(t("newAuto")) + "</button>" : "") +
      (S.tab === "values" ? '<button class="rg-btn p rg-ml" data-act="newvalue">' + icon("plus", "s") + esc(t("newValue")) + "</button>" : "") +
      '</div><div data-body></div></div>';
    $root.html(html);
    var $body = $root.find("[data-body]");
    if (S.tab === "rules") renderHome($body);
    else if (S.tab === "values") renderValues($body);
    else if (S.tab === "map") renderMap($body);
    else if (S.tab === "health") renderHealth($body);
    else if (S.tab === "plan") renderPlan($body);
    else renderChanges($body);
  }

  function bindList($root) {
    $root.on("click", "[data-tab]", function () { S.tab = $(this).data("tab"); storageSet("tab", S.tab); render(); });
    $root.on("click", "[data-recipe]", function () { newFromRecipe($(this).data("recipe")); });
    $root.on("click", "[data-tpl]", function () { newFromTemplate($(this).attr("data-tpl")); });
    $root.on("click", "[data-tpldel]", function (e) {
      e.stopPropagation();
      var id = $(this).attr("data-tpldel"), tp = (S.overview.templates || []).filter(function (x) { return x.id === id; })[0];
      if (!tp) return;
      modal(t("del"), '<p style="margin:0">' + esc(t("tplDelQ", { t: tp.title })) + "</p>", function () {
        setCmd("template_delete " + id, function (err) {
          if (err) { toast(err); return; }
          S.overview.templates = S.overview.templates.filter(function (x) { return x.id !== id; });
          render();
        });
      }, t("del"));
    });
    $root.on("click", "[data-lf]", function () { S.listFilter = $(this).data("lf"); render(); });
    $root.on("click", "[data-by]", function () { storageSet("group", $(this).data("by")); render(); });
    $root.on("click", "[data-habit-edit]", function (e) {
      e.stopPropagation();
      newFromHabit($(this).attr("data-dev"), $(this).data("n"));
    });
    $root.on("click", "[data-habit]", function (e) {
      e.stopPropagation();
      var $t = $(this);
      cmd("set " + $t.attr("data-dev") + " " + $t.data("habit") + " " + $t.data("n"), function (r) {
        if (r && String(r).trim()) toast(String(r).trim()); else toast(t("saved"));
        loadOverview(render);
      });
    });
    $root.on("click", "[data-act]", function (e) {
      if (S.value) return;
      var $t = $(this), act = $t.data("act");
      switch (act) {
        case "open":
          if ($t.data("rule") === S.device) { S.tab = "values"; render(); return; }
          e.stopPropagation(); openRule($t.attr("data-rule")); break;
        case "toggle":
          e.stopPropagation();
          var r = (S.overview.rules || []).filter(function (x) { return x.name === $t.attr("data-rule"); })[0];
          setCmd((r && r.disabled ? "enable " : "disable ") + $t.attr("data-rule"), function (err) { if (err) toast(err); loadOverview(render); }); break;
        case "pause":
          e.stopPropagation();
          var pr = (S.overview.rules || []).filter(function (x) { return x.name === $t.attr("data-rule"); })[0];
          pauseRule($t.attr("data-rule"), pr && pr.alias, function () { loadOverview(render); }); break;
        case "resume":
          e.stopPropagation(); setCmd("resume " + $t.attr("data-rule"), function (err) { if (err) toast(err); loadOverview(render); }); break;
        case "newvalue": openValue(""); break;
        case "openvalue": openValue($t.attr("data-name")); break;
        case "newinput": newInput(); break;
        case "delroom":
          e.stopPropagation(); setCmd("room_value_delete " + $t.attr("data-name"), function (err) { if (err) toast(err); loadOverview(render); }); break;
        case "delinput":
          e.stopPropagation(); setCmd("input_delete " + $t.attr("data-name"), function () { loadOverview(render); }); break;
        case "focusdev":
          pickDevice(function (name) { var info = devInfo(name); S.focus = { kind: info && info.rule ? "rule" : "device", id: name }; render(); }); break;
        case "maprule": S.focus = { kind: "rule", id: $t.attr("data-id") }; render(); break;
        case "mapdev": S.focus = { kind: "device", id: $t.attr("data-id") }; render(); break;
        case "why": pickDevice(function (name) { showWhy($root.find("[data-why]"), name); }); break;
        case "precedence":
          e.stopPropagation();
          var f = (S.overview.health || [])[$t.data("f")], winner = $t.attr("data-winner");
          var losers = (f.params.doifs || f.rules).filter(function (x) { return x !== winner; });
          (function next() {
            if (!losers.length) { toast(t("saved")); loadOverview(render); return; }
            setData("precedence", { winner: winner, loser: losers.shift(), device: f.devices[0] }, function (err) { if (err) toast(err); next(); });
          })(); break;
      }
    });
    $root.on("change", "[data-focus]", function () {
      var v = $(this).val().split(":"), kind = v.shift();
      S.focus = { kind: kind, id: v.join(":") }; render();
    });
    $root.on("change", "[data-input]", function () {
      setCmd("input " + $(this).data("input") + " " + String($(this).val()).replace(/\s+/g, "_"), function (err) { if (err) toast(err); else toast(t("saved")); });
    });
  }

  // FHEMWEB puts the page of a room into a form: buttons without a type
  // would submit it (the browser leaves the page), so all buttons of the
  // editor are plain buttons, and Enter in its fields doesn't submit either
  var OWN = "#fhempyRegeln, #fhempyStudio, .rg-modal, .rg-modal-dim";
  function guardForms() {
    if (window.fhempyRegelnGuard) return;
    window.fhempyRegelnGuard = true;
    document.addEventListener("click", function (e) {
      var b = e.target && e.target.closest ? e.target.closest("button") : null;
      if (b && !b.getAttribute("type") && b.closest(OWN)) b.type = "button";
    }, true);
    document.addEventListener("keydown", function (e) {
      var el = e.target;
      if (e.key === "Enter" && el && el.tagName === "INPUT" && el.form && el.closest && el.closest(OWN)) e.preventDefault();
    }, true);
  }

  window.fhempyRegeln = function (device) {
    guardForms();
    S.device = device;
    S.recent = {};
    // opened again without a page load: not with the rule of the last visit
    S.rule = S.model = S.sel = S.value = null;
    S.tab = storageGet("tab") || "rules";
    css(); cssStudio(); cssHome();
    var $root = $("#fhempyRegeln");
    $root.off();
    bindList($root);
    bindValues($root);
    // the detail page shows a skeleton until both answers are there, they
    // are asked at the same time, then the page fades in
    var pending = 2;
    function ready() {
      if (--pending) return;
      var m = location.hash.match(/^#rule=(.+)$/), n = location.hash.match(/^#new=(.+)$/), hb = location.hash.match(/^#habit=([^:]+):(\d+)$/);
      render();
      $root.children(".rg").addClass("rg-in");
      if (m) openRule(decodeURIComponent(m[1]));
      else if (n) newFromRecipe(decodeURIComponent(n[1]));
      else if (hb) newFromHabit(decodeURIComponent(hb[1]), parseInt(hb[2], 10));
    }
    loadOverview(ready);
    withCatalog(ready);
  };
})();
