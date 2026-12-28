/* Page of a Xiaomi account (module xiaomi_camera): login with a QR code or the
   password, and the cameras of the account. */
/* global $, fhempyPageApi, FW_root */
function fhempyXiaomi(device) {
  "use strict";
  // key: [German, English]
  var TEXTS = {
    title: ["Xiaomi-Kameras", "Xiaomi cameras"],
    intro: ["Melde dich einmal mit deinem Xiaomi-Konto an. Alle Kameras aus der App Xiaomi Home erscheinen danach von selbst in FHEM.", "Log in once with your Xiaomi account. All cameras of the Xiaomi Home app then appear in FHEM by themselves."],
    again: ["Die Anmeldung ist abgelaufen oder fehlt. Bitte melde dich an.", "The login has expired or is missing. Please log in."],
    qr: ["Mit QR-Code anmelden", "Log in with a QR code"],
    password: ["Mit Passwort anmelden", "Log in with the password"],
    scan: ["Scanne den Code mit der App Xiaomi Home und bestätige die Anmeldung.", "Scan the code with the Xiaomi Home app and confirm the login."],
    link: ["Auf dem Handy? Anmeldung hier öffnen", "On the phone? Open the login here"],
    user: ["E-Mail, Telefonnummer oder Xiaomi-ID", "E-mail, phone number or Xiaomi ID"],
    pass: ["Passwort", "Password"],
    notStored: ["Das Passwort wird nicht gespeichert.", "The password is not stored."],
    captcha: ["Gib den Text aus dem Bild ein.", "Enter the text of the picture."],
    code: ["Xiaomi hat dir einen Code per E-Mail geschickt. Gib ihn hier ein.", "Xiaomi sent you a code by e-mail. Enter it here."],
    text: ["Text", "Text"],
    codeLabel: ["Code", "Code"],
    next: ["Weiter", "Next"],
    cancel: ["Abbrechen", "Cancel"],
    wait: ["Bitte warten …", "Please wait …"],
    failed: ["Die Anmeldung hat nicht geklappt", "The login failed"],
    wrong: ["Benutzername oder Passwort ist falsch.", "The user name or the password is wrong."],
    cameras: ["Kameras", "Cameras"],
    none: ["In diesem Konto wurde keine Kamera gefunden.", "No camera was found in this account."],
    looking: ["Kameras werden gesucht …", "Looking for cameras …"],
    search: ["Neu suchen", "Search again"],
    create: ["Fehlende Kameras anlegen", "Create missing cameras"],
    notInFhem: ["nicht in FHEM", "not in FHEM"],
    online: ["online", "online"],
    offline: ["offline", "offline"],
    connected: ["Verbunden", "Connected"],
    login: ["Anmeldung nötig", "Login required"]
  };
  var root = $("#fhempyXiaomi"), api = fhempyPageApi(device), state = null, form = false, painted = "", timer = 0, started = Date.now();
  // the Fresh UI may build the page twice
  if (!root.length || root.data("started")) return;
  root.data("started", true);
  css();
  load();

  function t(key) { return TEXTS[key][api.lang === "DE" ? 0 : 1]; }
  function esc(v) { return $("<div>").text(String(v)).html().replace(/"/g, "&quot;"); }
  function css() {
    if ($("#fhempyXiaomiCss").length) return;
    $("head").append('<style id="fhempyXiaomiCss">' +
      "#fhempyXiaomi{font-family:var(--font,Inter,-apple-system,'Segoe UI',Roboto,sans-serif);color:var(--md-on-surface,#1C2128);max-width:720px;text-align:left;margin:10px 0 16px;font-size:15px;line-height:1.45}" +
      "#fhempyXiaomi *{box-sizing:border-box}" +
      ".xc-head{display:flex;align-items:center;gap:10px;margin:0 0 12px}.xc-head h2{color:inherit;margin:0;font-size:22px;flex:1}" +
      ".xc-state{font-size:13px;border-radius:12px;padding:3px 10px;background:#FDE8E6;color:#8C1D13}.xc-state.ok{background:#E3F3E8;color:#1E6B36}" +
      ".xc-card{background:var(--md-surface,#fff);border:1px solid var(--md-outline-variant,#E3E6EB);border-radius:14px;padding:16px;margin:0 0 12px}.xc-card h3{color:inherit;margin:0 0 6px;font-size:17px}.xc-card p{margin:0 0 14px}" +
      ".xc-card label{display:block;font-weight:600;margin:0 0 14px}.xc-card small{display:block;font-weight:400;color:var(--md-on-surface-variant,#59616D)}" +
      "#fhempyXiaomi input{display:block;width:100%;max-width:none;margin:4px 0 0;min-height:42px;border-radius:10px;border:1px solid var(--md-outline,#C9CED6);padding:8px 12px;font:inherit;font-weight:400;background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128)}" +
      "#fhempyXiaomi .xc-b{border:1px solid var(--md-outline,#C9CED6);background:var(--md-surface,#fff);color:var(--md-on-surface,#1C2128);border-radius:10px;min-height:42px;padding:8px 16px;font:inherit;font-weight:600;cursor:pointer;margin:0 8px 8px 0}" +
      "#fhempyXiaomi .xc-b.p{background:var(--md-primary,#2F6DB0);border-color:var(--md-primary,#2F6DB0);color:var(--md-on-primary,#fff)}" +
      ".xc-qr{display:block;width:240px;max-width:100%;background:#fff;padding:12px;border-radius:14px;margin:0 0 14px}.xc-captcha{display:block;max-width:100%;border-radius:10px;margin:0 0 14px}" +
      ".xc-row{display:flex;align-items:center;gap:8px;padding:10px 0;border-top:1px solid var(--md-outline-variant,#EEF0F3)}.xc-row div{flex:1}" +
      ".xc-msg{background:#FDE8E6;color:#8C1D13;border-radius:10px;padding:10px 12px;margin:0 0 12px;overflow-wrap:anywhere}" +
      "html.fhth .xc-card{background:var(--md-low)}html.fhth-dark .xc-state.ok{background:#1E3B28;color:#9BD8AE}html.fhth-dark .xc-msg,html.fhth-dark .xc-state{background:#5C1D18;color:#F9DEDC}" +
      "</style>");
  }
  function button(action, text, primary) {
    return '<button type="' + (action ? "button" : "submit") + '" class="xc-b' + (primary ? " p" : "") + '" data-do="' + action + '">' + esc(t(text)) + "</button>";
  }
  function field(name, label, type, help) {
    return "<label>" + esc(t(label)) + '<input name="' + name + '" type="' + type + '" autocomplete="off" autocapitalize="none" required>' + (help ? "<small>" + esc(t(help)) + "</small>" : "") + "</label>";
  }
  function stepHtml(step) {
    var cancel = button("cancel", "cancel");
    if (step.type === "wait") return "<p>" + esc(t("wait")) + "</p>" + cancel;
    if (step.type === "qr") {
      return "<p>" + esc(t("scan")) + '</p><img class="xc-qr" alt="QR" src="' + esc(step.image) + '">' +
        (/^https:\/\//.test(step.url) ? '<p><a href="' + esc(step.url) + '" target="_blank" rel="noopener">' + esc(t("link")) + "</a></p>" : "") + cancel;
    }
    var captcha = step.type === "captcha";
    return '<form data-action="' + step.type + '"><p>' + esc(t(step.type)) + "</p>" + (captcha ? '<img class="xc-captcha" alt="" src="' + esc(step.image) + '">' : "") +
      field("text", captcha ? "text" : "codeLabel", "text") + button("", "next", true) + cancel + "</form>";
  }
  function loginHtml() {
    var step = state.step, html = "";
    if (step && step.type !== "failed") return stepHtml(step);
    if (step) html = '<div class="xc-msg">' + esc(t("failed")) + ": " + esc(step.reason === "password" ? t("wrong") : step.reason) + "</div>";
    if (form) return html + '<form data-action="password">' + field("user", "user", "text") + field("password", "pass", "password", "notStored") + button("", "next", true) + button("cancel", "cancel") + "</form>";
    return html + "<p>" + esc(t(state.cameras.length ? "again" : "intro")) + "</p>" + button("qr", "qr", true) + button("form", "password");
  }
  function cameraHtml(camera) {
    var name = esc(camera.name);
    if (camera.device) name = '<a href="' + FW_root + "?detail=" + encodeURIComponent(camera.device) + '">' + name + "</a>";
    var known = camera.online === true ? t("online") : camera.online === false ? t("offline") : "";
    return '<div class="xc-row"><div><b>' + name + "</b><small>" + esc(camera.model) + "</small></div><span>" + esc(camera.device ? known : t("notInFhem")) + "</span></div>";
  }
  function paint() {
    var ok = !state.login_required, html = '<div class="xc-head"><h2>' + esc(t("title")) + '</h2><span class="xc-state' + (ok ? " ok" : "") + '">' + esc(t(ok ? "connected" : "login")) + "</span></div>";
    if (!ok || state.step) html += '<div class="xc-card">' + loginHtml() + "</div>";
    if (ok || state.cameras.length) {
      var empty = state.state === "connected" ? "none" : "looking";
      html += '<div class="xc-card"><h3>' + esc(t("cameras")) + "</h3>" + (state.cameras.map(cameraHtml).join("") || "<p>" + esc(t(empty)) + "</p>") + "</div>";
    }
    if (ok) html += button("search", "search") + (state.cameras.some(function (c) { return !c.device; }) ? button("create", "create") : "");
    // what the user types stays
    if (html !== painted) root.html(html);
    painted = html;
  }
  function load() {
    clearTimeout(timer);
    api.call("get " + device + " status", function (data) {
      if (!root[0].isConnected) return;
      if (data.error) root.html('<div class="xc-msg">' + esc(data.error) + "</div>");
      else {
        state = data;
        api.lang = data.lang;
        paint();
      }
      // quick while somebody logs in
      timer = setTimeout(load, data.step || Date.now() - started < 60000 ? 1500 : 10000);
    });
  }
  function send(data) {
    started = Date.now();
    api.apply(data, function (answer) {
      if (answer.error) root.prepend($('<div class="xc-msg">').text(answer.error));
      load();
    });
  }
  root.on("submit", "form", function (event) {
    event.preventDefault();
    var data = { action: this.getAttribute("data-action") };
    $(this).serializeArray().forEach(function (item) { data[item.name] = item.value; });
    form = false;
    send(data);
  });
  root.on("click", "button[type=button]", function () {
    var action = this.getAttribute("data-do");
    if (action === "form") { form = true; paint(); return; }
    form = false;
    send({ action: action });
  });
}
