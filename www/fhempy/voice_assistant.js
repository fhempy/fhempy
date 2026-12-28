/* Voice assistant (fhempy voice_assistant): talk to FHEM.
   FHEMWEB loads this script on every page as extension (va=<device> in the
   script url): a microphone button opens a small chat window. On the detail
   page of the device fhempyVoiceSetup(<device>) shows the setup assistant.
   Questions go with "set <device> chat <data>", the answer is fetched with
   "get <device> reply <id>" (the AI needs seconds, FHEM must not wait). */
/* global FW_root, $ */
(function () {
  "use strict";
  if (window.fhempyVoice) return;
  var V = window.fhempyVoice = {};

  var TX = {
    DE: {
      title: "Assistent", placeholder: "Frag etwas oder sag, was passieren soll …", send: "Senden",
      listen: "Ich höre zu …", stop: "Tippen zum Beenden", think: "Denke nach …", yes: "Ja", no: "Nein",
      open: "Im Editor ansehen", activate: "Aktivieren", activated: "Aktiv", speak: "Antworten vorlesen",
      noMic: "Das Mikrofon geht nur über HTTPS (z. B. mit remote_access). Tippen geht immer.",
      noMicBrowser: "Dieser Browser erkennt keine Sprache. Bitte tippen oder Chrome, Edge oder Safari nutzen.",
      micDenied: "Kein Zugriff auf das Mikrofon. Bitte im Browser erlauben.",
      examples: ["Ist irgendwo ein Fenster offen?", "Wie warm ist es im Wohnzimmer?", "Mach alle Lichter aus", "Wenn nach 22 Uhr die Haustür aufgeht, Flurlicht auf 30 %"],
      hello: "Hallo! Frag mich etwas über dein Zuhause oder sag mir, was ich tun soll.",
      error: "Keine Antwort von FHEM.", voice: "🎤 Sprachnachricht", setup: "Einrichten", newChat: "Neues Gespräch",
      // setup assistant
      s_title: "Sprachassistent einrichten", s_lead: "Sprich mit deinem FHEM. In drei Schritten fertig.", s_title_ok: "Sprachassistent", s_lead_ok: "Fertig eingerichtet. Tippe unten rechts aufs Mikrofon, auf jeder Seite.",
      s_step1: "Welche KI soll antworten?", s_step2: "Schlüssel holen", s_step3: "Probier's aus", s_step4: "Was darf der Assistent?",
      p_gemini: "Gemini", p_gemini_by: "Google", p_gemini_d: "Kostenlos starten, versteht Sprache direkt. Am einfachsten.",
      p_gemini_note: "Im kostenlosen Kontingent darf Google deine Fragen zur Verbesserung nutzen.",
      p_claude: "Claude", p_claude_by: "Anthropic", p_claude_d: "Sehr zuverlässig. Zahlung nach Verbrauch, mit Haiku ca. 0,1 Cent pro Frage.",
      p_claude_note: "Guthaben in der Claude Console aufladen (ab 5 $). Getrennt vom Claude-Abo.",
      p_ollama: "Ollama", p_ollama_by: "im eigenen Netz", p_ollama_d: "Alles bleibt im Haus. Braucht einen PC oder Mini-PC mit Ollama.",
      p_ollama_note: "Für Bastler. Auf dem Pi selbst läuft kein Sprachmodell.",
      chosen: "Gewählt", change: "Ändern",
      k_gemini: ["Auf „Schlüssel erstellen“ tippen und mit deinem Google-Konto anmelden.", "„API-Schlüssel erstellen“ wählen.", "Schlüssel kopieren und unten einfügen."],
      k_claude: ["Auf „Schlüssel erstellen“ tippen und in der Claude Console anmelden.", "Unter Billing etwas Guthaben aufladen.", "„Create Key“, Schlüssel kopieren und unten einfügen."],
      k_create: "Schlüssel erstellen", k_paste: "Schlüssel hier einfügen", k_save: "Speichern und testen", k_saved: "Schlüssel gespeichert", k_new: "Neuen Schlüssel eingeben",
      o_search: "Suche Ollama im Netzwerk …", o_found: "Ollama gefunden: {url}", o_none: "Kein Ollama gefunden.", o_again: "Nochmal suchen",
      o_addr: "Oder Adresse eingeben, z. B. 192.168.1.20", o_use: "Verwenden", o_model: "Modell",
      o_howto: "So geht's: Ollama von ollama.com auf dem PC installieren, im Terminal „ollama pull qwen3:8b“ ausführen und Ollama für das Netzwerk freigeben (OLLAMA_HOST=0.0.0.0).",
      t_run: "Probier's aus", t_running: "Frage die KI …", t_ok: "Klappt! Die KI antwortet:", t_fail: "Das hat noch nicht geklappt:",
      t_try: "Jetzt frag etwas, mit dem Mikrofon oder getippt:",
      r_control: "Geräte schalten", r_control_d: "Licht, Rollläden, Heizung …",
      r_auto: "Automationen anlegen", r_auto_d: "Als Entwurf, aktiv erst nach deinem Ja",
      r_ask: "Vor jedem Schalten fragen", r_ask_d: "Schlösser, Türen, Alarm und Löschen fragen immer",
      r_button: "Mikrofon-Knopf auf jeder Seite", r_button_d: "Unten rechts in FHEMWEB",
      r_speech: "Spracherkennung", sp_auto: "Automatisch", sp_browser: "Im Browser", sp_whisper: "Auf diesem Gerät (Whisper)",
      sp_hint_gemini: "Gemini hört selbst zu.", sp_hint_browser: "Chrome, Edge und Safari erkennen die Sprache.", sp_hint_whisper: "Die Aufnahme verlässt das Haus nie. Braucht einen Raspberry Pi 5 oder schneller.",
      sp_installing: "Wird installiert …",
      r_speaker: "Lautsprecher für „set … ask“", r_speaker_d: "z. B. ein googlecast- oder Bose-Gerät, leer: keiner",
      u_title: "Diesen Monat", u_q: "{n} Fragen", u_tok: "{n} Tokens", u_cost: "ca. {n} $", u_free: "kostenlos",
      drafts: "Entwürfe warten auf dein Ja", ready: "Bereit", notReady: "Noch nicht eingerichtet",
      https: "Tipp: Das Mikrofon funktioniert nur über HTTPS, z. B. mit dem Modul remote_access. Tippen geht immer."
    },
    EN: {
      title: "Assistant", placeholder: "Ask something or say what should happen …", send: "Send",
      listen: "Listening …", stop: "Tap to stop", think: "Thinking …", yes: "Yes", no: "No",
      open: "Show in editor", activate: "Activate", activated: "Active", speak: "Read answers aloud",
      noMic: "The microphone only works over HTTPS (e.g. with remote_access). Typing always works.",
      noMicBrowser: "This browser doesn't recognize speech. Please type or use Chrome, Edge or Safari.",
      micDenied: "No access to the microphone. Please allow it in the browser.",
      examples: ["Is a window open somewhere?", "How warm is it in the living room?", "Switch off all lights", "When the front door opens after 10 pm, hall light to 30 %"],
      hello: "Hi! Ask me something about your home or tell me what to do.",
      error: "No answer from FHEM.", voice: "🎤 Voice message", setup: "Set up", newChat: "New conversation",
      s_title: "Set up the voice assistant", s_lead: "Talk to your FHEM. Done in three steps.", s_title_ok: "Voice assistant", s_lead_ok: "All set. Tap the microphone at the bottom right, on every page.",
      s_step1: "Which AI should answer?", s_step2: "Get a key", s_step3: "Try it", s_step4: "What may the assistant do?",
      p_gemini: "Gemini", p_gemini_by: "Google", p_gemini_d: "Free to start, understands speech directly. The easiest.",
      p_gemini_note: "In the free quota Google may use your questions to improve its products.",
      p_claude: "Claude", p_claude_by: "Anthropic", p_claude_d: "Very reliable. Pay per use, with Haiku about 0.1 cent per question.",
      p_claude_note: "Add credit in the Claude Console (from $5). Separate from a Claude subscription.",
      p_ollama: "Ollama", p_ollama_by: "in your network", p_ollama_d: "Everything stays at home. Needs a PC or mini PC running Ollama.",
      p_ollama_note: "For tinkerers. No language model runs on the Pi itself.",
      chosen: "Chosen", change: "Change",
      k_gemini: ["Tap “Create key” and sign in with your Google account.", "Choose “Create API key”.", "Copy the key and paste it below."],
      k_claude: ["Tap “Create key” and sign in to the Claude Console.", "Add some credit under Billing.", "“Create Key”, copy the key and paste it below."],
      k_create: "Create key", k_paste: "Paste the key here", k_save: "Save and test", k_saved: "Key saved", k_new: "Enter a new key",
      o_search: "Searching Ollama in the network …", o_found: "Ollama found: {url}", o_none: "No Ollama found.", o_again: "Search again",
      o_addr: "Or enter its address, e.g. 192.168.1.20", o_use: "Use", o_model: "Model",
      o_howto: "How to: install Ollama from ollama.com on the PC, run “ollama pull qwen3:8b” in a terminal and allow network access (OLLAMA_HOST=0.0.0.0).",
      t_run: "Try it", t_running: "Asking the AI …", t_ok: "It works! The AI answers:", t_fail: "That didn't work yet:",
      t_try: "Now ask something, with the microphone or typed:",
      r_control: "Switch devices", r_control_d: "Lights, blinds, heating …",
      r_auto: "Create automations", r_auto_d: "As draft, active only after your yes",
      r_ask: "Ask before every switching", r_ask_d: "Locks, doors, alarm and deleting always ask",
      r_button: "Microphone button on every page", r_button_d: "Bottom right in FHEMWEB",
      r_speech: "Speech recognition", sp_auto: "Automatic", sp_browser: "In the browser", sp_whisper: "On this computer (Whisper)",
      sp_hint_gemini: "Gemini listens itself.", sp_hint_browser: "Chrome, Edge and Safari recognize the speech.", sp_hint_whisper: "The recording never leaves the house. Needs a Raspberry Pi 5 or faster.",
      sp_installing: "Installing …",
      r_speaker: "Speaker for “set … ask”", r_speaker_d: "e.g. a googlecast or Bose device, empty: none",
      u_title: "This month", u_q: "{n} questions", u_tok: "{n} tokens", u_cost: "about ${n}", u_free: "free",
      drafts: "Drafts wait for your yes", ready: "Ready", notReady: "Not set up yet",
      https: "Tip: the microphone only works over HTTPS, e.g. with the module remote_access. Typing always works."
    }
  };

  var ICON = {
    mic: '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8"/></svg>',
    send: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/></svg>',
    close: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    speaker: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4zM16.5 8.5a5 5 0 0 1 0 7"/></svg>',
    mute: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4zM17 9l5 6M22 9l-5 6"/></svg>',
    reset: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5"/></svg>',
    check: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5L20 7"/></svg>'
  };

  function esc(v) { return String(v === undefined || v === null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fmt(s, v) { return String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] !== undefined ? v[k] : m; }); }
  function rid() { return Math.random().toString(36).slice(2, 10) + Date.now().toString(36); }
  function b64url(text) {
    var bytes = unescape(encodeURIComponent(text));
    return btoa(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function b64bytes(buf) {
    var bin = "", u8 = new Uint8Array(buf), step = 0x8000;
    for (var i = 0; i < u8.length; i += step) { bin += String.fromCharCode.apply(null, u8.subarray(i, i + step)); }
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function csrf() { return document.body ? document.body.getAttribute("fwcsrf") || "" : ""; }
  function root() { return typeof FW_root !== "undefined" ? FW_root : "/fhem"; }
  // POST: recordings are too long for an url
  function fhemCmd(cmd, cb) {
    var data = { cmd: cmd, XHR: 1 };
    if (csrf()) data.fwcsrf = csrf();
    $.ajax({ type: "POST", url: root(), data: data, dataType: "text", timeout: 20000,
      success: function (r) { if (cb) cb(r, null); },
      error: function (x, s) { if (cb) cb("", s || "error"); } });
  }
  function clientId() {
    var id = "";
    try { id = localStorage.getItem("fhempyVoiceClient") || ""; } catch (e) { /* private mode */ }
    if (!id) { id = rid(); try { localStorage.setItem("fhempyVoiceClient", id); } catch (e) { /* ignore */ } }
    return id;
  }
  function pref(key, def) { try { var v = localStorage.getItem("fhempyVoice_" + key); return v === null ? def : v === "1"; } catch (e) { return def; } }
  function setPref(key, v) { try { localStorage.setItem("fhempyVoice_" + key, v ? "1" : "0"); } catch (e) { /* ignore */ } }

  function css() {
    if (document.getElementById("fhempyVoiceCss")) return;
    var c = [
      ".fva-fab{position:fixed;right:20px;bottom:20px;z-index:9990;width:58px;height:58px;border-radius:50%;border:0;background:linear-gradient(135deg,#3B82F6,#6D4AE8);color:#fff;display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 8px 24px rgba(59,70,200,.35),0 2px 6px rgba(0,0,0,.2);transition:transform .15s}",
      ".fva-fab:hover{transform:scale(1.06)}.fva-fab svg{width:26px;height:26px}",
      ".fva-panel{position:fixed;right:20px;bottom:90px;z-index:9991;width:380px;max-width:calc(100vw - 24px);height:560px;max-height:calc(100vh - 120px);display:flex;flex-direction:column;background:#fff;color:#1C2128;border-radius:20px;box-shadow:0 24px 64px rgba(0,0,0,.28);overflow:hidden;font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);font-size:var(--fs-m,14px);text-align:left}",
      ".fva-inline{position:static;width:auto;max-width:none;height:460px;max-height:none;box-shadow:none;border:1px solid #E3E6EB;border-radius:16px;z-index:auto}",
      ".fva-h{display:flex;align-items:center;gap:10px;padding:14px 14px 12px 18px;border-bottom:1px solid #EEF0F3}",
      ".fva-h b{flex:1;font-size:var(--fs-l,16px)}.fva-h .dot{width:8px;height:8px;border-radius:50%;background:#22A55B}",
      ".fva-ib{border:0;background:transparent;color:#69717D;cursor:pointer;padding:6px;border-radius:8px;display:flex}.fva-ib:hover{background:#EEF0F3}.fva-ib.on{color:#3B6FE0}",
      ".fva-list{flex:1;overflow:auto;padding:14px 14px 6px;display:flex;flex-direction:column;gap:8px}",
      ".fva-m{max-width:85%;padding:9px 13px;border-radius:16px;line-height:1.4;white-space:pre-wrap;word-wrap:break-word}",
      ".fva-m.u{align-self:flex-end;background:#3B6FE0;color:#fff;border-bottom-right-radius:5px}",
      ".fva-m.a{align-self:flex-start;background:#F1F3F6;border-bottom-left-radius:5px}.fva-m.err{background:#FDECEC;color:#8A1F1F}",
      ".fva-m.t{align-self:flex-start;background:transparent;color:#69717D;padding:4px 6px}",
      ".fva-dots span{display:inline-block;width:6px;height:6px;margin:0 2px;border-radius:50%;background:#9AA1AC;animation:fvab 1s infinite}.fva-dots span:nth-child(2){animation-delay:.15s}.fva-dots span:nth-child(3){animation-delay:.3s}",
      "@keyframes fvab{0%,80%,100%{opacity:.3;transform:translateY(0)}40%{opacity:1;transform:translateY(-3px)}}",
      ".fva-acts{display:flex;gap:6px;flex-wrap:wrap;align-self:flex-start}",
      ".fva-b{border:1px solid #D5DAE1;background:#fff;color:#1C2128;border-radius:999px;padding:7px 14px;font:inherit;font-weight:600;cursor:pointer}.fva-b:hover{background:#F6F7F9}",
      ".fva-b.p{background:#3B6FE0;border-color:#3B6FE0;color:#fff}.fva-b.p:hover{filter:brightness(1.08)}.fva-b[disabled]{opacity:.5;cursor:default}",
      ".fva-ex{display:flex;flex-direction:column;gap:6px;margin-top:4px}.fva-ex button{text-align:left;border:1px solid #E3E6EB;background:#fff;color:#3D4450;border-radius:12px;padding:8px 12px;font:inherit;cursor:pointer}.fva-ex button:hover{background:#F6F7F9}",
      ".fva-in{display:flex;align-items:center;gap:8px;padding:10px 12px 12px;border-top:1px solid #EEF0F3}",
      ".fva-in input{flex:1;min-width:0;border:1px solid #D5DAE1;border-radius:999px;padding:10px 14px;font:inherit;font-size:var(--fs-m,15px);outline:0;background:#fff;color:#1C2128}.fva-in input:focus{border-color:#3B6FE0}",
      ".fva-mic{width:46px;height:46px;flex:none;border-radius:50%;border:0;background:#3B6FE0;color:#fff;display:flex;align-items:center;justify-content:center;cursor:pointer;position:relative}",
      ".fva-mic.rec{background:#E5484D}.fva-mic.rec:before{content:'';position:absolute;inset:-6px;border-radius:50%;border:3px solid rgba(229,72,77,.35);transform:scale(var(--lvl,1));transition:transform .08s}",
      ".fva-mic.off{background:#C9CED6}.fva-send{border:0;background:transparent;color:#3B6FE0;cursor:pointer;padding:6px;display:flex}",
      ".fva-note{font-size:var(--fs-s,12px);color:#69717D;padding:0 14px 8px}",
      "@media (max-width:560px){.fva-panel:not(.fva-inline){right:0;left:0;bottom:0;width:100%;max-width:100%;height:85vh;max-height:85vh;border-radius:20px 20px 0 0}.fva-fab{right:16px;bottom:16px}}",
      "@media (prefers-color-scheme:dark){.fva-panel{background:#1F2329;color:#E6E8EB}.fva-h,.fva-in{border-color:#343A42}.fva-m.a{background:#2A3038}.fva-in input,.fva-ex button,.fva-b{background:#1F2329;color:#E6E8EB;border-color:#3A414B}.fva-ib:hover{background:#2A3038}}",
      /* setup assistant */
      "#fhempyVoiceSetup{max-width:880px;margin:8px 0 18px;font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:#1C2128;text-align:left}",
      ".fvs-card{background:#fff;border:1px solid #E3E6EB;border-radius:18px;padding:20px 22px;margin-bottom:14px}",
      ".fvs-top{display:flex;align-items:center;gap:14px}.fvs-logo{width:48px;height:48px;border-radius:14px;background:linear-gradient(135deg,#3B82F6,#6D4AE8);color:#fff;display:flex;align-items:center;justify-content:center;flex:none}",
      ".fvs-top h2{margin:0;font-size:var(--fs-xl,20px)}.fvs-top p{margin:2px 0 0;color:#69717D}",
      ".fvs-st{display:flex;align-items:center;gap:10px;margin:2px 0 12px}.fvs-n{width:26px;height:26px;border-radius:50%;background:#EEF3FB;color:#3B6FE0;font-weight:var(--fw-b,700);display:flex;align-items:center;justify-content:center;font-size:var(--fs-m,13px)}.fvs-n.ok{background:#22A55B;color:#fff}",
      ".fvs-st b{font-size:var(--fs-l,16px)}.fvs-st .sp{flex:1}",
      ".fvs-tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}@media (max-width:700px){.fvs-tiles{grid-template-columns:1fr}}",
      ".fvs-t{border:2px solid #E3E6EB;border-radius:14px;padding:14px;cursor:pointer;background:#fff;text-align:left;font:inherit;color:inherit;display:flex;flex-direction:column;gap:4px}.fvs-t:hover{border-color:#B9C7E6}",
      ".fvs-t.sel{border-color:#3B6FE0;background:#F4F7FE}.fvs-t b{font-size:var(--fs-l,16px)}.fvs-t i{font-style:normal;color:#69717D;font-size:var(--fs-s,12px)}.fvs-t span{font-size:var(--fs-m,13px);line-height:1.4}",
      ".fvs-t em{font-style:normal;font-size:var(--fs-s,11px);font-weight:var(--fw-b,700);color:#1E6B34;background:#E3F5E9;border-radius:6px;padding:2px 6px;align-self:flex-start}",
      ".fvs-note{font-size:var(--fs-s,12px);color:#69717D;margin-top:10px}",
      ".fvs-steps{margin:0 0 12px;padding-left:20px;line-height:1.7}",
      ".fvs-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.fvs-row input[type=text],.fvs-row input[type=password],.fvs-row select{flex:1;min-width:200px;border:1px solid #D5DAE1;border-radius:10px;padding:10px 12px;font:inherit;font-size:var(--fs-m,14px);background:#fff;color:#1C2128}",
      ".fvs-ok{color:#1E6B34;font-weight:600;display:flex;align-items:center;gap:6px}.fvs-bad{color:#B42318;font-weight:600}",
      ".fvs-bubble{background:#F1F3F6;border-radius:14px;padding:10px 14px;margin-top:8px;display:inline-block}",
      ".fvs-sw{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid #EEF0F3}.fvs-sw:first-child{border-top:0}.fvs-sw div{flex:1}.fvs-sw b{display:block}.fvs-sw i{font-style:normal;color:#69717D;font-size:var(--fs-s,12px)}",
      ".fvs-tg{width:46px;height:26px;border-radius:13px;background:#C9CED6;border:0;position:relative;cursor:pointer;flex:none}.fvs-tg:after{content:'';position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:#fff;transition:left .15s}.fvs-tg.on{background:#22A55B}.fvs-tg.on:after{left:23px}",
      ".fvs-sw select,.fvs-sw input{border:1px solid #D5DAE1;border-radius:10px;padding:8px 10px;font:inherit;background:#fff;color:#1C2128;max-width:230px}",
      ".fvs-usage{display:flex;gap:18px;flex-wrap:wrap;color:#3D4450}.fvs-usage b{font-size:var(--fs-l,18px);display:block;color:#1C2128}",
      ".fvs-pill{display:inline-flex;align-items:center;gap:6px;font-size:var(--fs-s,12px);font-weight:var(--fw-b,700);border-radius:999px;padding:4px 10px;background:#E3F5E9;color:#1E6B34}.fvs-pill.no{background:#FFF1D6;color:#8A5A00}",
      ".fvs-hint{font-size:var(--fs-s,12px);color:#8A5A00;background:#FFF8E6;border-radius:10px;padding:8px 12px;margin-top:10px}",
      "@media (prefers-color-scheme:dark){#fhempyVoiceSetup{color:#E6E8EB}.fvs-card,.fvs-t{background:#1F2329;border-color:#343A42}.fvs-t.sel{background:#232B3A}.fvs-bubble{background:#2A3038}.fvs-row input,.fvs-row select,.fvs-sw select,.fvs-sw input{background:#1F2329;color:#E6E8EB;border-color:#3A414B}.fvs-usage b{color:#E6E8EB}}"
    ].join("");
    $("head").append('<style id="fhempyVoiceCss">' + c + "</style>");
  }

  /* ---------------------------------------------------------- recording */

  // 16 kHz mono WAV, understood by Gemini and Whisper
  function Recorder(onLevel, onSilence) {
    var self = this, ctx, src, proc, stream, chunks = [], rate = 44100, started = 0, voiced = false, quiet = 0;
    self.start = function (ok, fail) {
      navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }).then(function (s) {
        stream = s;
        var AC = window.AudioContext || window.webkitAudioContext;
        ctx = new AC();
        rate = ctx.sampleRate;
        src = ctx.createMediaStreamSource(s);
        proc = ctx.createScriptProcessor(4096, 1, 1);
        proc.onaudioprocess = function (e) {
          var d = e.inputBuffer.getChannelData(0), sum = 0;
          chunks.push(new Float32Array(d));
          for (var i = 0; i < d.length; i += 8) sum += d[i] * d[i];
          var rms = Math.sqrt(sum / (d.length / 8));
          onLevel(rms);
          var t = Date.now() - started;
          if (rms > 0.02) { voiced = true; quiet = 0; } else if (voiced) { quiet += d.length / rate; }
          if ((voiced && quiet > 1.4) || t > 20000 || (!voiced && t > 7000)) onSilence();
        };
        src.connect(proc); proc.connect(ctx.destination);
        started = Date.now();
        ok();
      }, fail);
    };
    self.stop = function () {
      try { proc.disconnect(); src.disconnect(); } catch (e) { /* ignore */ }
      if (stream) stream.getTracks().forEach(function (tr) { tr.stop(); });
      if (ctx && ctx.close) ctx.close();
      if (!voiced) return null;
      return wav(chunks, rate);
    };
  }
  function wav(chunks, rate) {
    var len = 0, i, j;
    for (i = 0; i < chunks.length; i++) len += chunks[i].length;
    var ratio = rate / 16000, out = Math.floor(len / ratio), pcm = new Int16Array(out), all = new Float32Array(len), pos = 0;
    for (i = 0; i < chunks.length; i++) { all.set(chunks[i], pos); pos += chunks[i].length; }
    for (i = 0; i < out; i++) {
      var a = Math.floor(i * ratio), b = Math.min(len, Math.floor((i + 1) * ratio)), s = 0;
      for (j = a; j < b; j++) s += all[j];
      var v = b > a ? s / (b - a) : 0;
      pcm[i] = Math.max(-1, Math.min(1, v)) * 0x7fff;
    }
    var buf = new ArrayBuffer(44 + pcm.length * 2), dv = new DataView(buf);
    function str(o, s) { for (var k = 0; k < s.length; k++) dv.setUint8(o + k, s.charCodeAt(k)); }
    str(0, "RIFF"); dv.setUint32(4, 36 + pcm.length * 2, true); str(8, "WAVE"); str(12, "fmt ");
    dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true); dv.setUint32(24, 16000, true);
    dv.setUint32(28, 32000, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); str(36, "data");
    dv.setUint32(40, pcm.length * 2, true);
    for (i = 0; i < pcm.length; i++) dv.setInt16(44 + i * 2, pcm[i], true);
    return buf;
  }

  /* ---------------------------------------------------------- chat */

  // opts: device, lang, inline (element) or floating
  function Chat(opts) {
    var self = this, T = TX[opts.lang] || TX.EN, dev = opts.device, status = null, busy = false, rec = null, recog = null, lastVoice = false;
    var speakOn = pref("speak", true);
    var $p = $('<div class="fva-panel' + (opts.inline ? " fva-inline" : "") + '" role="dialog" aria-label="' + esc(T.title) + '"></div>');
    $p.html('<div class="fva-h"><span class="dot"></span><b>' + esc(T.title) + '</b>' +
      '<button class="fva-ib" data-a="reset" title="' + esc(T.newChat) + '">' + ICON.reset + "</button>" +
      '<button class="fva-ib' + (speakOn ? " on" : "") + '" data-a="speak" title="' + esc(T.speak) + '">' + (speakOn ? ICON.speaker : ICON.mute) + "</button>" +
      (opts.inline ? "" : '<button class="fva-ib" data-a="close" title="✕">' + ICON.close + "</button>") + "</div>" +
      '<div class="fva-list"></div><div class="fva-note" style="display:none"></div>' +
      '<div class="fva-in"><input type="text" maxlength="1000" placeholder="' + esc(T.placeholder) + '" enterkeyhint="send">' +
      '<button class="fva-send" data-a="send" title="' + esc(T.send) + '">' + ICON.send + '</button><button class="fva-mic" data-a="mic" title="🎤">' + ICON.mic + "</button></div>");
    var $list = $p.find(".fva-list"), $in = $p.find("input"), $mic = $p.find(".fva-mic"), $note = $p.find(".fva-note");
    self.el = $p;

    function scroll() { $list.scrollTop($list[0].scrollHeight); }
    function add(cls, html) { var $m = $('<div class="fva-m ' + cls + '"></div>').html(html); $list.append($m); scroll(); return $m; }
    function welcome() {
      $list.empty();
      add("a", esc(T.hello));
      var $ex = $('<div class="fva-ex"></div>');
      T.examples.forEach(function (e) { $ex.append($("<button></button>").text(e).on("click", function () { ask({ text: e }); })); });
      $list.append($ex);
    }
    function note(text) { if (text) { $note.text(text).show(); } else { $note.hide(); } }
    function micMode() {
      if (!status) return "none";
      if (status.speech === "browser") return (window.SpeechRecognition || window.webkitSpeechRecognition) ? "browser" : "nobrowser";
      if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return "nohttps";
      return "record";
    }
    function updateMic() {
      var m = micMode();
      $mic.toggleClass("off", m !== "record" && m !== "browser");
    }
    self.load = function (cb) {
      fhemCmd("get " + dev + " status", function (r) {
        try { status = JSON.parse(r); } catch (e) { status = null; }
        updateMic();
        if (cb) cb(status);
      });
    };
    function say(text) {
      if (!speakOn || !window.speechSynthesis || !text) return;
      try {
        window.speechSynthesis.cancel();
        var u = new SpeechSynthesisUtterance(text);
        u.lang = opts.lang === "DE" ? "de-DE" : "en-US";
        window.speechSynthesis.speak(u);
      } catch (e) { /* no voice */ }
    }
    function editorUrl(name) { return status && status.editor ? root() + "?detail=" + encodeURIComponent(status.editor) + "#rule=" + encodeURIComponent(name) : root() + "?detail=" + encodeURIComponent(name); }
    function showReply(r, voice) {
      if (r.heard && voice) $list.find(".fva-m.u.voice").last().text(r.heard).removeClass("voice");
      add("a" + (r.error ? " err" : ""), esc(r.text || "…"));
      if (voice || lastVoice) say(r.text);
      if (r.question) {
        var $a = $('<div class="fva-acts"></div>');
        $a.append($('<button class="fva-b p"></button>').text(T.yes).on("click", function () { $a.find("button").prop("disabled", true); ask({ confirm: true, text: T.yes }); }));
        $a.append($('<button class="fva-b"></button>').text(T.no).on("click", function () { $a.find("button").prop("disabled", true); ask({ confirm: false, text: T.no }); }));
        $list.append($a); scroll();
      }
      (r.drafts || []).forEach(function (name) {
        var $d = $('<div class="fva-acts"></div>');
        $d.append($('<button class="fva-b p"></button>').text(T.activate).on("click", function () { $d.find("button").first().prop("disabled", true); ask({ activate: name, text: T.activate }); }));
        $d.append($('<a class="fva-b" target="_self"></a>').attr("href", editorUrl(name)).text(T.open));
        $list.append($d); scroll();
      });
      if (r.actions && r.actions.length && typeof FW_queryValue === "undefined") { /* FHEMWEB updates itself by longpoll */ }
    }
    function poll(id, $wait, voice, tries) {
      setTimeout(function () {
        fhemCmd("get " + dev + " reply " + id, function (r, err) {
          var data = null;
          try { data = JSON.parse(r); } catch (e) { data = null; }
          if ((!data || !data.done) && tries < 240 && !err) { poll(id, $wait, voice, tries + 1); return; }
          $wait.remove(); busy = false;
          if (!data) data = { text: T.error, error: true };
          showReply(data, voice);
        });
      }, tries < 10 ? 400 : 800);
    }
    function ask(q, audio) {
      if (busy) return;
      busy = true;
      $list.find(".fva-ex").remove();
      lastVoice = !!q.voice;
      if (q.text || audio) add("u" + (audio ? " voice" : ""), esc(audio ? T.voice : q.text));
      var $wait = add("t", '<span class="fva-dots"><span></span><span></span><span></span></span>');
      var id = rid(), msg = { id: id, client: clientId() };
      if (q.text && q.confirm === undefined && !q.activate) msg.text = q.text;
      if (q.confirm !== undefined) msg.confirm = q.confirm;
      if (q.activate) msg.activate = q.activate;
      function go() { fhemCmd("set " + dev + " chat " + b64url(JSON.stringify(msg)), function (r, err) {
        if (err || (r && r.trim())) { $wait.remove(); busy = false; add("a err", esc(r && r.trim() ? r : T.error)); return; }
        poll(id, $wait, !!audio || !!q.voice, 0);
      }); }
      if (!audio) { go(); return; }
      var data = b64bytes(audio), parts = [], size = 30000, up = rid();
      for (var i = 0; i < data.length; i += size) parts.push(data.slice(i, i + size));
      msg.audio = up;
      (function send(n) {
        if (n >= parts.length) { go(); return; }
        fhemCmd("set " + dev + " audio " + up + " " + n + " " + parts[n], function (r, err) {
          if (err || (r && r.trim())) { $wait.remove(); busy = false; add("a err", esc(r && r.trim() ? r : T.error)); return; }
          send(n + 1);
        });
      })(0);
    }
    self.ask = ask;
    function stopRec(send) {
      if (!rec) return;
      var r = rec; rec = null;
      $mic.removeClass("rec").css("--lvl", 1);
      note("");
      var audio = r.stop();
      if (send && audio) ask({ voice: true }, audio);
    }
    function micClick() {
      var m = micMode();
      if (m === "nohttps") { note(T.noMic); return; }
      if (m === "nobrowser") { note(T.noMicBrowser); return; }
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      if (m === "browser") {
        if (recog) { recog.stop(); return; }
        var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        recog = new SR();
        recog.lang = opts.lang === "DE" ? "de-DE" : "en-US";
        recog.interimResults = true;
        var finalText = "";
        recog.onresult = function (e) {
          var txt = "";
          for (var i = 0; i < e.results.length; i++) txt += e.results[i][0].transcript;
          $in.val(txt);
          if (e.results[e.results.length - 1].isFinal) finalText = txt;
        };
        recog.onerror = function (e) { if (e.error === "not-allowed") note(T.micDenied); };
        recog.onend = function () {
          recog = null; $mic.removeClass("rec"); note("");
          var txt = (finalText || $in.val()).trim();
          if (txt) { $in.val(""); ask({ text: txt, voice: true }); }
        };
        $mic.addClass("rec"); note(T.listen);
        recog.start();
        return;
      }
      if (m !== "record") return;
      if (rec) { stopRec(true); return; }
      rec = new Recorder(function (lvl) { $mic.css("--lvl", 1 + Math.min(0.6, lvl * 6)); }, function () { stopRec(true); });
      rec.start(function () { $mic.addClass("rec"); note(T.listen + " " + T.stop); }, function () { rec = null; note(window.isSecureContext ? T.micDenied : T.noMic); });
    }
    $p.on("click", "[data-a]", function (e) {
      var a = $(e.currentTarget).attr("data-a");
      if (a === "close") { stopRec(false); if (opts.onClose) opts.onClose(); }
      else if (a === "send") { var v = $in.val().trim(); if (v) { $in.val(""); ask({ text: v }); } }
      else if (a === "mic") micClick();
      else if (a === "speak") { speakOn = !speakOn; setPref("speak", speakOn); $(e.currentTarget).toggleClass("on", speakOn).html(speakOn ? ICON.speaker : ICON.mute); if (!speakOn && window.speechSynthesis) window.speechSynthesis.cancel(); }
      else if (a === "reset") { fhemCmd("set " + dev + " reset"); welcome(); }
    });
    $in.on("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); var v = $in.val().trim(); if (v) { $in.val(""); ask({ text: v }); } } });
    welcome();
    self.focus = function () { setTimeout(function () { $in.trigger("focus"); }, 50); };
  }
  V.Chat = Chat;

  /* ---------------------------------------------------------- button */

  function floating(dev, lang) {
    if (document.getElementById("fhempyVoiceFab")) return;
    if (/[?&]detail=/.test(location.search) && document.getElementById("fhempyVoiceSetup")) { /* the page has its own chat */ }
    css();
    var chat = null, open = false;
    var $fab = $('<button id="fhempyVoiceFab" class="fva-fab" title="' + esc((TX[lang] || TX.EN).title) + '">' + ICON.mic + "</button>");
    $("body").append($fab);
    function toggle(show) {
      open = show === undefined ? !open : show;
      if (open) {
        if (!chat) {
          chat = new Chat({ device: dev, lang: lang, onClose: function () { toggle(false); } });
          $("body").append(chat.el);
          chat.load();
        }
        chat.el.show(); chat.focus();
        $fab.html(ICON.close);
      } else {
        if (chat) chat.el.hide();
        $fab.html(ICON.mic);
      }
    }
    $fab.on("click", function () { toggle(); });
    $(document).on("keydown", function (e) { if (e.key === "Escape" && open) toggle(false); });
  }

  var script = document.currentScript ? document.currentScript.src : "";
  var m = script.match(/[?&]va=([^&]+)/);
  if (m) {
    var lm = script.match(/[?&]lang=([A-Z]+)/);
    var startFab = function () { floating(decodeURIComponent(m[1]), lm && lm[1] === "DE" ? "DE" : "EN"); };
    if (document.readyState === "loading") $(startFab); else startFab();
  }

  /* ---------------------------------------------------------- setup */

  window.fhempyVoiceSetup = function (dev) {
    css();
    var $root = $("#fhempyVoiceSetup"), st = null, T = TX.EN, lang = "EN", chat = null, pick = null, keyEdit = false, testPoll = null;

    // empty: FHEM stopped waiting for fhempy (e.g. right after a start)
    function load(cb, tries) {
      tries = tries || 0;
      fhemCmd("get " + dev + " status", function (r) {
        try { st = JSON.parse(r); } catch (e) {
          var text = String(r || "").trim();
          if (!text && tries < 5) { setTimeout(function () { load(cb, tries + 1); }, 1000 * (tries + 1)); return; }
          $root.text(text || (/^de/i.test(navigator.language || "")
            ? "FHEM oder fhempy ist gerade beschäftigt und hat nicht geantwortet. Bitte die Seite in einer Minute neu laden."
            : "FHEM or fhempy is busy and didn't answer. Please reload the page in a minute."));
          return;
        }
        lang = st.lang === "DE" || (!st.lang && /^de/i.test(document.documentElement.lang || $("html").attr("lang") || "")) ? "DE" : "EN";
        if (!st.lang) lang = window.fhempyVoiceLang || lang;
        T = TX[lang];
        if (cb) cb(); else render();
      });
    }
    function setAttr(name, value, cb) {
      fhemCmd(value === "" ? "deleteattr " + dev + " " + name : "attr " + dev + " " + name + " " + value, function () { if (cb) cb(); else load(); });
    }
    function step(n, title, done, extra) {
      return '<div class="fvs-st"><span class="fvs-n' + (done ? " ok" : "") + '">' + (done ? ICON.check : n) + "</span><b>" + esc(title) + '</b><span class="sp"></span>' + (extra || "") + "</div>";
    }
    function tile(p) {
      var sel = (pick || st.provider) === p;
      var badge = p === "gemini" ? '<em>' + (lang === "DE" ? "Empfohlen" : "Recommended") + "</em>" : "";
      return '<button class="fvs-t' + (sel ? " sel" : "") + '" data-p="' + p + '">' + badge + "<b>" + esc(T["p_" + p]) + "</b><i>" + esc(T["p_" + p + "_by"]) + "</i><span>" + esc(T["p_" + p + "_d"]) + "</span></button>";
    }
    function usageHtml() {
      var u = st.usage || {};
      return '<div class="fvs-card"><div class="fvs-st"><b>' + esc(T.u_title) + '</b><span class="sp"></span>' +
        '<span class="fvs-pill' + (st.configured ? "" : " no") + '">' + esc(st.configured ? T.ready + " · " + T["p_" + st.provider] + " · " + st.model : T.notReady) + "</span></div>" +
        '<div class="fvs-usage"><div><b>' + esc(u.questions || 0) + "</b>" + esc(fmt(T.u_q, { n: "" }).trim()) + "</div><div><b>" + esc((u.tokens || 0).toLocaleString(lang === "DE" ? "de-DE" : "en-US")) + "</b>" + esc(fmt(T.u_tok, { n: "" }).trim()) +
        "</div><div><b>" + esc(st.provider === "claude" ? (lang === "DE" ? String((u.cost || 0).toFixed(2)).replace(".", ",") + " $" : "$" + (u.cost || 0).toFixed(2)) : T.u_free) + "</b>" + esc(st.provider === "claude" ? (lang === "DE" ? "Kosten" : "cost") : st.provider === "gemini" ? (lang === "DE" ? "im Gratis-Kontingent" : "in the free quota") : (lang === "DE" ? "im eigenen Netz" : "in your network")) + "</div></div>" +
        (st.drafts && st.drafts.length ? '<div class="fvs-hint">' + esc(T.drafts) + ": " + st.drafts.map(esc).join(", ") + "</div>" : "") + "</div>";
    }
    function render() {
      var p = pick || st.provider, h = "", done1 = !!st.provider && !pick, done2 = st.configured && !keyEdit && !pick, done3 = st.test && st.test.ok;
      h += '<div class="fvs-card"><div class="fvs-top"><div class="fvs-logo">' + ICON.mic + "</div><div><h2>" + esc(st.configured ? T.s_title_ok : T.s_title) + "</h2><p>" + esc(st.configured ? (st.button ? T.s_lead_ok : "") : T.s_lead) + "</p></div></div></div>";
      if (st.configured) h += usageHtml();
      // 1 provider
      h += '<div class="fvs-card">' + step(1, T.s_step1, done1, done1 ? '<button class="fva-b" data-x="change">' + esc(T.change) + "</button>" : "");
      if (!done1) {
        h += '<div class="fvs-tiles">' + tile("gemini") + tile("claude") + tile("ollama") + "</div>";
        if (p) h += '<div class="fvs-note">ⓘ ' + esc(T["p_" + p + "_note"]) + "</div>";
      } else {
        h += '<div class="fvs-ok">' + ICON.check + esc(T["p_" + p] + " (" + T["p_" + p + "_by"] + ")") + "</div>";
      }
      h += "</div>";
      // 2 key or Ollama
      if (p) {
        h += '<div class="fvs-card">' + step(2, p === "ollama" ? "Ollama" : T.s_step2, done2);
        if (p === "ollama") {
          if (st.ollama_searching) h += "<p>" + esc(T.o_search) + "</p>";
          else if (st.ollama_url) h += '<div class="fvs-ok">' + ICON.check + esc(fmt(T.o_found, { url: st.ollama_url })) + "</div>";
          else h += '<p class="fvs-bad">' + esc(T.o_none) + '</p><p class="fvs-note">' + esc(T.o_howto) + "</p>";
          h += '<div class="fvs-row" style="margin-top:10px"><input type="text" data-in="ollama" placeholder="' + esc(T.o_addr) + '" value="' + esc(st.ollama_attr) + '"><button class="fva-b" data-x="ollama_use">' + esc(T.o_use) + '</button><button class="fva-b" data-x="ollama_find">' + esc(T.o_again) + "</button></div>";
          if (st.models && st.models.length) {
            h += '<div class="fvs-row" style="margin-top:10px"><span>' + esc(T.o_model) + '</span><select data-in="model">' + st.models.map(function (mm) { return "<option" + (mm === st.model ? " selected" : "") + ">" + esc(mm) + "</option>"; }).join("") + "</select></div>";
          }
        } else if (done2) {
          h += '<div class="fvs-ok">' + ICON.check + esc(T.k_saved) + ' <button class="fva-b" data-x="newkey" style="margin-left:8px">' + esc(T.k_new) + "</button></div>";
        } else {
          h += '<ol class="fvs-steps">' + T["k_" + p].map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("") + "</ol>";
          h += '<div class="fvs-row"><a class="fva-b p" target="_blank" rel="noopener" href="' + esc(st.key_urls[p]) + '">' + esc(T.k_create) + ' ↗</a></div>';
          h += '<div class="fvs-row" style="margin-top:12px"><input type="password" autocomplete="off" data-in="key" placeholder="' + esc(T.k_paste) + '"><button class="fva-b p" data-x="savekey">' + esc(T.k_save) + "</button></div>";
        }
        h += "</div>";
      }
      // 3 test + chat
      if (st.configured && !pick) {
        h += '<div class="fvs-card">' + step(3, T.s_step3, done3, '<button class="fva-b" data-x="test">' + esc(T.t_run) + "</button>");
        if (st.test && st.test.running) h += "<p>" + esc(T.t_running) + "</p>";
        else if (st.test && st.test.ok) h += '<div class="fvs-ok">' + ICON.check + esc(T.t_ok) + '</div><div class="fvs-bubble">' + esc(st.test.text) + "</div>";
        else if (st.test && st.test.error) h += '<div class="fvs-bad">' + esc(T.t_fail) + '</div><div class="fvs-bubble">' + esc(st.test.error) + "</div>";
        h += '<p style="margin:14px 0 8px">' + esc(T.t_try) + '</p><div data-chat></div>';
        if (!window.isSecureContext && st.speech !== "browser") h += '<div class="fvs-hint">' + esc(T.https) + "</div>";
        h += "</div>";
        // 4 permissions
        h += '<div class="fvs-card">' + step(4, T.s_step4, true);
        h += sw("allow_control", T.r_control, T.r_control_d, st.allow_control);
        h += sw("allow_automations", T.r_auto, T.r_auto_d, st.allow_automations);
        h += sw("ask_before", T.r_ask, T.r_ask_d, st.ask_before === "always");
        h += sw("button", T.r_button, T.r_button_d, st.button);
        var hint = st.speech === "gemini" ? T.sp_hint_gemini : st.speech === "whisper" ? T.sp_hint_whisper + (st.whisper === "installing" ? " " + T.sp_installing : "") : T.sp_hint_browser;
        h += '<div class="fvs-sw"><div><b>' + esc(T.r_speech) + "</b><i>" + esc(hint) + '</i></div><select data-in="speech">' +
          [["auto", T.sp_auto], ["browser", T.sp_browser], ["whisper", T.sp_whisper]].map(function (o) { return '<option value="' + o[0] + '"' + (st.speech_attr === o[0] ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></div>";
        h += '<div class="fvs-sw"><div><b>' + esc(T.r_speaker) + "</b><i>" + esc(T.r_speaker_d) + '</i></div><input type="text" data-in="speaker" value="' + esc(st.speaker) + '"></div>';
        h += "</div>";
      }
      $root.html(h);
      if (st.configured && !pick) {
        if (!chat) { chat = new Chat({ device: dev, lang: lang, inline: true }); chat.load(); }
        $root.find("[data-chat]").append(chat.el);
      }
      if (st.ollama_searching || (st.test && st.test.running)) { clearTimeout(testPoll); testPoll = setTimeout(function () { load(); }, 1500); }
    }
    function sw(attr, title, desc, on) {
      return '<div class="fvs-sw"><div><b>' + esc(title) + "</b><i>" + esc(desc) + '</i></div><button class="fvs-tg' + (on ? " on" : "") + '" data-sw="' + attr + '" aria-pressed="' + (on ? "true" : "false") + '"></button></div>';
    }
    $root.on("click", ".fvs-t", function () {
      var p = $(this).attr("data-p");
      pick = null; keyEdit = false;
      setAttr("provider", p);
    });
    $root.on("click", "[data-x]", function () {
      var x = $(this).attr("data-x");
      if (x === "change") { pick = st.provider || "gemini"; render(); }
      else if (x === "newkey") { keyEdit = true; render(); }
      else if (x === "savekey") {
        var key = $root.find("[data-in=key]").val().trim();
        if (!key) return;
        fhemCmd("set " + dev + " api_key " + key, function (r) {
          if (r && r.trim()) { $root.find("[data-in=key]").after('<span class="fvs-bad">' + esc(r) + "</span>"); return; }
          keyEdit = false;
          fhemCmd("set " + dev + " test", function () { load(); });
        });
      }
      else if (x === "test") { fhemCmd("set " + dev + " test", function () { load(); }); }
      else if (x === "ollama_use") { setAttr("ollama_url", $root.find("[data-in=ollama]").val().trim()); }
      else if (x === "ollama_find") { fhemCmd("set " + dev + " find_ollama", function () { load(); }); }
    });
    $root.on("click", "[data-sw]", function () {
      var a = $(this).attr("data-sw"), on = !$(this).hasClass("on");
      $(this).toggleClass("on", on);
      if (a === "ask_before") setAttr(a, on ? "always" : "");
      else setAttr(a, on ? "" : "0");
    });
    $root.on("change", "[data-in=speech]", function () { setAttr("speech", $(this).val() === "auto" ? "" : $(this).val()); });
    $root.on("change", "[data-in=model]", function () { setAttr("model", $(this).val()); });
    $root.on("change", "[data-in=speaker]", function () { setAttr("speaker", $(this).val().trim().replace(/[^A-Za-z0-9._]/g, "")); });
    load();
  };
})();
