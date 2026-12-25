/* Commands of the fhempy pages (home_organizer, device_replace): get with a
   JSON answer, and changes with "set <device> apply <data>". */
/* global FW_cmd, FW_root */
function fhempyPageApi(device) {
  "use strict";
  function b64(obj) {
    return btoa(unescape(encodeURIComponent(JSON.stringify(obj)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function send(cmd, cb) {
    FW_cmd(FW_root + "?cmd=" + encodeURIComponent(cmd) + "&XHR=1", cb);
  }
  function parse(answer) {
    try { return JSON.parse(answer); } catch (e) { return null; }
  }
  function call(cmd, cb) {
    send(cmd, function (answer) { cb(parse(answer) || { error: answer || "?" }); });
  }
  // FHEM answers a set empty when fhempy needs longer than 50 ms, the
  // result is fetched with get reply <rid> then
  function apply(data, cb) {
    var rid = Math.random().toString(36).slice(2), tries = 0;
    var reply = "get " + device + " reply " + rid;
    data.rid = rid;
    function poll() {
      call(reply, function (res) {
        if (res.pending && ++tries < 240) { setTimeout(poll, 250); return; }
        cb(res.pending ? { error: "FHEM did not answer" } : res);
      });
    }
    send("set " + device + " apply " + b64(data), function (answer) {
      var parsed = parse(answer);
      if (parsed) {
        call(reply, function () { /* drop the stored copy */ });
        cb(parsed);
      } else if (answer && String(answer).trim()) {
        cb({ error: String(answer) });
      } else {
        poll();
      }
    });
  }
  return { call: call, apply: apply };
}
