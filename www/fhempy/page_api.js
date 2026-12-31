/* Commands of the fhempy pages (home_organizer, device_replace): get with a
   JSON answer, and changes with "set <device> apply <data>" or the command given. */
/* global $, FW_cmd, FW_root */
function fhempyPageApi(device, applyCmd) {
  "use strict";
  var NO_ANSWER = {
    DE: "FHEM oder fhempy ist gerade beschäftigt und hat nicht geantwortet. Bitte die Seite in einer Minute neu laden.",
    EN: "FHEM or fhempy is busy and didn't answer. Please reload the page in a minute."
  };
  // longest wait for an answer which is being prepared
  var MAX_WAIT = 120000;
  // FHEM is frozen up to 3 s for every empty answer, so ask only a few times
  var MAX_EMPTY = 5;
  // the pages set the language of FHEM as soon as they know it
  var api = { call: call, apply: apply, lang: /^de/i.test(navigator.language || "") ? "DE" : "EN" };

  function b64(obj) {
    return btoa(unescape(encodeURIComponent(JSON.stringify(obj)))).replace(/\+/g, "-").replace(/\//g, "_").replaceAll("=", "");
  }
  function send(cmd, cb) {
    // FHEMWEB reads its csrfToken when the page is ready, cached scripts run earlier
    $(function () { FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", cb); });
  }
  function parse(answer) {
    try { return JSON.parse(answer); } catch (e) { return null; }
  }
  // {"pending": true}: fhempy still prepares the answer. Empty: FHEM stopped
  // waiting for it. Both aren't results, the page asks again.
  function call(cmd, cb) {
    var started = Date.now(), empty = 0;
    (function ask() {
      send(cmd, function (answer) {
        var text = String(answer || "").trim(), data = parse(text);
        if (data && !data.pending) { cb(data); return; }
        if (!data && text) { cb({ error: text }); return; }
        if (!data) empty++;
        if (empty < MAX_EMPTY && Date.now() - started < MAX_WAIT) {
          setTimeout(ask, data ? 300 : 1000 * empty);
          return;
        }
        cb({ error: NO_ANSWER[api.lang] || NO_ANSWER.EN });
      });
    })();
  }
  // FHEM answers a set empty when fhempy needs longer than 50 ms, the
  // result is fetched with get reply <rid> then
  function apply(data, cb) {
    var rid = Math.random().toString(36).slice(2);
    var reply = "get " + device + " reply " + rid;
    data.rid = rid;
    send((applyCmd || "set " + device + " apply") + " " + b64(data), function (answer) {
      var parsed = parse(answer);
      if (parsed) {
        send(reply, function () { /* drop the stored copy */ });
        cb(parsed);
      } else if (answer && String(answer).trim()) {
        cb({ error: String(answer) });
      } else {
        call(reply, cb);
      }
    });
  }
  return api;
}
