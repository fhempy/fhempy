/* Automations (fhempy doif_editor): code editor for power users.
   Turns the code fields of the editor into an editor with line numbers,
   syntax colours, completion of devices, readings, set commands and
   attributes (as you type and with Ctrl+Space), checks while typing (FHEM
   checks the whole DOIF) and the usual keys: Tab, Enter keeps the
   indentation, brackets and quotes close themselves, Ctrl+/ comments. */
/* global $ */
window.fhempyProEditor = (function () {
  "use strict";
  var src = {
    lang: function () { return "EN"; },
    devices: function () { return []; },
    attrs: [],
    self: function () { return ""; },
    check: null,
    modeOf: function () { return null; }
  };
  var T = {
    DE: { ok: "Keine Probleme", fhemOk: "FHEM hat die Definition geprüft: keine Fehler", checking: "Prüfe …", line: "Zeile",
      errors: "{n} Fehler", warnings: "{n} Hinweise", warning: "1 Hinweis", keys: "Strg+Leertaste Vorschläge · Tab einrücken · Strg+/ Kommentar" },
    EN: { ok: "No problems", fhemOk: "FHEM checked the definition: no errors", checking: "Checking …", line: "Line",
      errors: "{n} errors", error: "1 error", warnings: "{n} hints", warning: "1 hint", keys: "Ctrl+Space suggestions · Tab indent · Ctrl+/ comment" }
  };
  var PERL_WORDS = "if|elsif|else|unless|my|our|return|foreach|for|while|sub|and|or|not|eq|ne|lt|gt|le|ge|cmp|defined|undef|last|next";
  var FHEM_WORDS = "fhem_set|fhem|set_Exec|set_Reading|set_State|get_Exec|del_Exec|ReadingsVal|ReadingsNum|ReadingsAge|AttrVal|InternalVal|Log3|Log|CommandSet|fhem_setreading";
  var PAIRS = { "(": ")", "[": "]", "{": "}", "\"": "\"" };

  function tr(key, values) {
    var lang = src.lang() === "DE" ? "DE" : "EN";
    return (T[lang][key] || key).replace(/\{(\w)\}/g, function (m, k) { return values && values[k] !== undefined ? values[k] : m; });
  }
  function esc(v) { return String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }

  function css() {
    if (document.getElementById("fhempyProCss")) return;
    $("head").append('<style id="fhempyProCss">' +
      ".pe{position:relative;border:1px solid #39414D;border-radius:10px;background:#1B2028;overflow:hidden;font-family:var(--mono,'DejaVu Sans Mono',Menlo,Consolas,monospace);font-size:var(--fs-s,12.5px);line-height:19px;margin-bottom:4px}" +
      ".pe-w{position:relative;display:flex}.pe-gut{flex:none;min-width:34px;padding:8px 6px 8px 0;text-align:right;color:#5C6573;background:#161A21;user-select:none;overflow:hidden;white-space:pre}" +
      ".pe-gut .e{color:#FF7B72;font-weight:var(--fw-b,700)}.pe-gut .w{color:#E3B341}" +
      ".pe-body{position:relative;flex:1;min-width:0}" +
      ".pe-body pre,.pe-body textarea{margin:0;padding:8px 10px;font:inherit;line-height:inherit;white-space:pre;tab-size:2;letter-spacing:0;word-spacing:0;box-sizing:border-box;width:100%}" +
      ".pe-body pre{position:absolute;inset:0;pointer-events:none;color:#D7DCE3;overflow:hidden}" +
      ".pe .pe-body textarea{position:relative;display:block;background:transparent!important;color:transparent!important;caret-color:#fff;border:0!important;border-radius:0!important;outline:0;resize:vertical;overflow:auto;min-height:120px;height:auto;max-width:none}" +
      ".pe-body textarea::selection{background:rgba(120,160,255,.35);color:transparent}" +
      ".pe-l{display:block;min-height:19px}.pe-l.e{background:rgba(255,80,80,.13)}.pe-l.w{background:rgba(227,179,65,.08)}" +
      ".pe .k{color:#FF7B72;font-weight:var(--fw-b,700)}.pe .r{color:#7FB4FF}.pe .s{color:#A5D6A7}.pe .c{color:#6E7781;font-style:italic}.pe .n{color:#F2C46D}.pe .v{color:#D2A8FF}.pe .p{color:#79C0FF}.pe .f{color:#FFA657}" +
      ".pe .u{text-decoration:underline wavy #FF7B72;text-underline-offset:3px}.pe .uw{text-decoration:underline wavy #E3B341;text-underline-offset:3px}" +
      ".pe-st{display:flex;gap:10px;align-items:center;padding:5px 10px;background:#161A21;color:#8B949E;font-family:var(--font,Inter,-apple-system,'Segoe UI',sans-serif);font-size:var(--fs-s,12px);border-top:1px solid #2A313B}" +
      ".pe-st .ok{color:#7FD39A}.pe-st .er{color:#FF7B72;font-weight:600}.pe-st .wa{color:#E3B341}.pe-st .ky{margin-left:auto;opacity:.75;overflow:hidden;text-overflow:ellipsis}.pe-st span{white-space:nowrap}" +
      ".pe-pb{background:#161A21;border-top:1px solid #2A313B;max-height:120px;overflow:auto;font-family:var(--font,Inter,-apple-system,'Segoe UI',sans-serif);font-size:var(--fs-s,12.5px)}" +
      ".pe-pb div{padding:4px 10px;cursor:pointer;color:#D7DCE3;display:flex;gap:8px}.pe-pb div:hover{background:#222833}.pe-pb b{color:#8B949E;font-weight:600;min-width:62px}" +
      ".pe-pb .e:before{content:'●';color:#FF7B72}.pe-pb .w:before{content:'●';color:#E3B341}" +
      ".pe-ac{position:absolute;z-index:20;min-width:200px;max-width:360px;max-height:220px;overflow:auto;background:var(--card,#fff);color:var(--tx,#1C2128);border-radius:10px;box-shadow:0 10px 30px rgba(0,0,0,.35);font-family:var(--font,Inter,-apple-system,'Segoe UI',sans-serif);font-size:var(--fs-m,13px);padding:4px 0}" +
      ".pe-ac div{padding:5px 10px;cursor:pointer;display:flex;gap:10px;white-space:nowrap}.pe-ac div.sel{background:var(--blue2,#E8F1FB)}.pe-ac i{font-style:normal;color:var(--mu,#69717D);overflow:hidden;text-overflow:ellipsis}" +
      "</style>");
  }

  /* ---------------------------------------------------------- colours */

  function tokens(line, mode) {
    var out = "", rest = line, m;
    var rules = [
      [/^##.*/, "c", mode === "doif"],
      [/^#.*/, "c", mode === "perl" || mode === "fhem"],
      [/^"(?:[^"\\]|\\.)*"?/, "s", true],
      [/^\b(?:DOIF|DOELSEIF|DOELSE)\b/, "k", mode === "doif"],
      [/^\[[^\]\n]*\]?/, "r", mode !== "attrs"],
      [new RegExp("^\\b(?:" + FHEM_WORDS + ")\\b"), "f", true],
      [new RegExp("^\\b(?:" + PERL_WORDS + ")\\b"), "p", mode !== "attrs"],
      [/^\b(?:set|setreading|attr|define|delete|trigger|get)\b/, "p", mode === "fhem" || mode === "doif"],
      [/^[$@%][A-Za-z_]\w*/, "v", true],
      [/^\b\d+(?:\.\d+)?\b/, "n", true]
    ];
    while (rest.length) {
      var hit = null;
      for (var i = 0; i < rules.length; i++) {
        if (!rules[i][2]) continue;
        m = rest.match(rules[i][0]);
        if (m && m[0].length) { hit = [m[0], rules[i][1]]; break; }
      }
      if (hit) {
        out += '<span class="' + hit[1] + '">' + esc(hit[0]) + "</span>";
        rest = rest.slice(hit[0].length);
      } else {
        var word = rest.match(/^[A-Za-z_]\w*|^./)[0];
        out += esc(word);
        rest = rest.slice(word.length);
      }
    }
    return out;
  }

  function lineHtml(line, mode, marks) {
    if (!marks.length) return tokens(line, mode);
    // underline the parts with problems, colours inside the rest
    var out = "", pos = 0;
    marks.slice().sort(function (a, b) { return a.col - b.col; }).forEach(function (p) {
      var start = Math.max(pos, p.col - 1), end = Math.min(line.length, start + Math.max(1, p.len));
      if (start >= line.length) return;
      out += tokens(line.slice(pos, start), mode) + '<span class="' + (p.level === "error" ? "u" : "uw") + '">' + tokens(line.slice(start, end), mode) + "</span>";
      pos = end;
    });
    return out + tokens(line.slice(pos), mode);
  }

  /* ------------------------------------------------------------ editor */

  function attach(ta, opts) {
    if (ta.getAttribute("data-pe")) return;
    ta.setAttribute("data-pe", "1");
    ta.setAttribute("spellcheck", "false");
    ta.setAttribute("autocomplete", "off");
    ta.setAttribute("wrap", "off");
    var mode = opts.mode, $ta = $(ta);
    var $pe = $('<div class="pe"><div class="pe-w"><div class="pe-gut"></div><div class="pe-body"><pre></pre></div></div>' +
      '<div class="pe-st"></div><div class="pe-pb" style="display:none"></div></div>');
    $ta.before($pe);
    $pe.find(".pe-body").append(ta);
    var $pre = $pe.find("pre"), $gut = $pe.find(".pe-gut"), $st = $pe.find(".pe-st"), $pb = $pe.find(".pe-pb");
    var ed = { ta: ta, mode: mode, full: !!opts.full, problems: [], checked: false, timer: null, seq: 0, ac: null };
    var rows = Number.parseInt(ta.getAttribute("rows"), 10) || 8;
    ta.style.height = Math.max(120, rows * 19 + 16) + "px";

    function paint() {
      var lines = ta.value.split("\n"), byLine = {};
      ed.problems.forEach(function (p) { (byLine[p.line] = byLine[p.line] || []).push(p); });
      $pre.html(lines.map(function (l, i) {
        var marks = byLine[i + 1] || [], cls = marks.some(function (p) { return p.level === "error"; }) ? " e" : marks.length ? " w" : "";
        return '<span class="pe-l' + cls + '">' + (lineHtml(l, mode, marks) || " ") + "</span>";
      }).join(""));
      $gut.html(lines.map(function (l, i) {
        var marks = byLine[i + 1] || [];
        var cls = marks.some(function (p) { return p.level === "error"; }) ? "e" : marks.length ? "w" : "";
        return cls ? '<span class="' + cls + '">' + (i + 1) + "</span>" : String(i + 1);
      }).join("\n"));
      sync();
    }
    function sync() {
      $pre[0].scrollTop = ta.scrollTop;
      $pre[0].scrollLeft = ta.scrollLeft;
      $gut[0].scrollTop = ta.scrollTop;
    }
    function status() {
      var errors = ed.problems.filter(function (p) { return p.level === "error"; }).length, warnings = ed.problems.length - errors;
      var h = "";
      if (ed.busy) h = "<span>" + esc(tr("checking")) + "</span>";
      else if (!ed.problems.length) h = '<span class="ok">✓ ' + esc(ed.checked ? tr("fhemOk") : tr("ok")) + "</span>";
      else {
        if (errors) h += '<span class="er">' + esc(errors === 1 && T.EN.error && src.lang() !== "DE" ? tr("error") : tr("errors", { n: errors })) + "</span>";
        if (warnings) h += '<span class="wa">' + esc(warnings === 1 ? tr("warning") : tr("warnings", { n: warnings })) + "</span>";
      }
      $st.html(h + '<span class="ky">' + esc(tr("keys")) + "</span>");
      $pb.toggle(ed.problems.length > 0).html(ed.problems.map(function (p, i) {
        return '<div class="' + (p.level === "error" ? "e" : "w") + '" data-p="' + i + '"><b>' + esc(tr("line")) + " " + p.line + "</b><span>" + esc(p.msg) + "</span></div>";
      }).join(""));
    }
    function scheduleCheck() {
      clearTimeout(ed.timer);
      if (!src.check) return;
      ed.timer = setTimeout(function () {
        var seq = ++ed.seq;
        ed.busy = true; status();
        src.check(ta.value, mode, ed.full, function (data) {
          if (seq !== ed.seq) return;
          ed.busy = false;
          ed.problems = (data && data.problems) || [];
          ed.checked = !!(data && data.checked);
          paint(); status();
        });
      }, ed.full ? 700 : 450);
    }

    /* completion */
    function caretXY() {
      var before = ta.value.slice(0, ta.selectionStart), line = before.split("\n").length - 1, col = before.length - before.lastIndexOf("\n") - 1;
      var cw = charWidth();
      return { x: $gut.outerWidth() + 10 + col * cw - ta.scrollLeft, y: 8 + (line + 1) * 19 - ta.scrollTop };
    }
    function charWidth() {
      if (ed.cw) return ed.cw;
      var $m = $('<span style="visibility:hidden;position:absolute;white-space:pre">' + "x".repeat(50) + "</span>").appendTo($pre.parent());
      ed.cw = $m[0].getBoundingClientRect().width / 50 || 7.5;
      $m.remove();
      return ed.cw;
    }
    function devices() { return src.devices() || []; }
    function findDev(name) { return devices().filter(function (d) { return d.name === name; })[0]; }
    function fits(word, items) {
      var w = word.toLowerCase();
      return items.filter(function (it) { return !w || it.v.toLowerCase().indexOf(w) >= 0 || (it.i || "").toLowerCase().indexOf(w) >= 0; })
        .sort(function (a, b) { return (a.v.toLowerCase().indexOf(w) === 0 ? 0 : 1) - (b.v.toLowerCase().indexOf(w) === 0 ? 0 : 1) || a.v.localeCompare(b.v); })
        .slice(0, 60);
    }
    function context(force) {
      var pos = ta.selectionStart, line = ta.value.slice(ta.value.lastIndexOf("\n", pos - 1) + 1, pos), m;
      if (mode === "attrs") {
        m = line.match(/^(\w*)$/);
        if (m && (m[1] || force)) return { word: m[1], items: src.attrs.map(function (a) { return { v: a, ins: a + " " }; }) };
        return null;
      }
      if ((m = line.match(/\[\??(\$?[\w.]*):([\w.\-&]*)$/))) {
        var dev = m[1] === "$SELF" ? findDev(src.self()) : findDev(m[1]);
        if (!dev) return null;
        var next = ta.value.charAt(pos);
        return { word: m[2], items: Object.keys(dev.readings || {}).map(function (r) { return { v: r, i: String(dev.readings[r]).slice(0, 30), ins: r + (next === "]" ? "" : "]") }; }) };
      }
      if ((m = line.match(/\[\??([\w.]*)$/)) && (m[1] || force || line.slice(-1) === "[" || line.slice(-2) === "[?")) {
        return { word: m[1], items: devices().map(function (d) { return { v: d.name, i: d.alias || d.type, ins: d.name }; }) };
      }
      if ((m = line.match(/(?:^|[\s(,;{"])set\s+([\w.]+)\s+([\w.\-]*)$/))) {
        var d2 = findDev(m[1]);
        if (!d2) return null;
        return { word: m[2], items: (d2.sets || []).map(function (s) { return { v: s.cmd, i: s.options && s.options !== "noArg" ? s.options.slice(0, 30) : "", ins: s.cmd + " " }; }) };
      }
      if ((m = line.match(/(?:^|[\s(,;{"])(?:set|setreading|get|attr)\s+([\w.]*)$/))) {
        if (!m[1] && !force && line.slice(-1) !== " ") return null;
        return { word: m[1], items: devices().map(function (d) { return { v: d.name, i: d.alias || d.type, ins: d.name + " " }; }) };
      }
      return null;
    }
    function openAc(force) {
      var ctx = context(force);
      if (!ctx) { closeAc(); return; }
      var items = fits(ctx.word, ctx.items);
      if (!items.length || (!force && items.length === 1 && items[0].v === ctx.word)) { closeAc(); return; }
      ed.ac = { word: ctx.word, items: items, sel: 0 };
      var xy = caretXY();
      var $ac = $pe.find(".pe-ac");
      if (!$ac.length) $ac = $('<div class="pe-ac"></div>').appendTo($pe);
      $ac.html(items.map(function (it, i) { return '<div data-ac="' + i + '"' + (i ? "" : ' class="sel"') + "><span>" + esc(it.v) + "</span><i>" + esc(it.i || "") + "</i></div>"; }).join(""));
      var maxX = $pe.innerWidth() - 220;
      $ac.css({ left: Math.max(4, Math.min(xy.x, maxX)) + "px", top: Math.min(xy.y + 4, $pe.find(".pe-w").outerHeight() - 10) + "px" });
    }
    function closeAc() { ed.ac = null; $pe.find(".pe-ac").remove(); }
    function markAc() {
      var $ac = $pe.find(".pe-ac");
      $ac.find("div").removeClass("sel").eq(ed.ac.sel).addClass("sel");
      var el = $ac.find("div")[ed.ac.sel];
      if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
    }
    function insert(text, removeBefore) {
      ta.focus();
      if (removeBefore) ta.setSelectionRange(ta.selectionStart - removeBefore, ta.selectionEnd);
      if (!document.execCommand || !document.execCommand("insertText", false, text)) {
        ta.setRangeText(text, ta.selectionStart, ta.selectionEnd, "end");
        ta.dispatchEvent(new Event("input", { bubbles: true }));
      }
    }
    function acceptAc() {
      var it = ed.ac.items[ed.ac.sel], word = ed.ac.word;
      closeAc();
      insert(it.ins, word.length);
      setTimeout(function () { openAc(false); }, 0);
    }

    /* keys */
    $ta.on("keydown", function (e) {
      var mod = e.ctrlKey || e.metaKey;
      if (ed.ac) {
        if (e.key === "ArrowDown") { e.preventDefault(); ed.ac.sel = (ed.ac.sel + 1) % ed.ac.items.length; markAc(); return; }
        if (e.key === "ArrowUp") { e.preventDefault(); ed.ac.sel = (ed.ac.sel - 1 + ed.ac.items.length) % ed.ac.items.length; markAc(); return; }
        if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); acceptAc(); return; }
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeAc(); return; }
      }
      if (mod && (e.key === " " || e.code === "Space")) { e.preventDefault(); openAc(true); return; }
      var v = ta.value, s = ta.selectionStart, en = ta.selectionEnd;
      if (e.key === "Tab") {
        e.preventDefault();
        var ls = v.lastIndexOf("\n", s - 1) + 1;
        if (e.shiftKey) {
          if (v.substr(ls, 2) === "  ") { ta.setSelectionRange(ls, ls + 2); insert(""); ta.setSelectionRange(Math.max(ls, s - 2), Math.max(ls, en - 2)); }
        } else if (s === en) insert("  ");
        else {
          var block = v.slice(ls, en), ind = block.replace(/^/gm, "  ");
          ta.setSelectionRange(ls, en); insert(ind); ta.setSelectionRange(ls, ls + ind.length);
        }
        return;
      }
      if (e.key === "Enter" && !mod && !e.shiftKey) {
        e.preventDefault();
        var line = v.slice(v.lastIndexOf("\n", s - 1) + 1, s), indent = line.match(/^\s*/)[0];
        if (/[({[]\s*$/.test(line)) indent += "  ";
        insert("\n" + indent);
        return;
      }
      if (mod && e.key === "/") {
        e.preventDefault();
        var mark = mode === "doif" ? "## " : "# ", start = v.lastIndexOf("\n", s - 1) + 1, end = v.indexOf("\n", en);
        if (end < 0) end = v.length;
        var lines = v.slice(start, end).split("\n"), all = lines.every(function (l) { return l.trim().indexOf(mark.trim()) === 0; });
        var changed = lines.map(function (l) { return all ? l.replace(new RegExp("^(\\s*)" + mark.trim().replace(/[#]/g, "\\#") + " ?"), "$1") : mark + l; }).join("\n");
        ta.setSelectionRange(start, end); insert(changed); ta.setSelectionRange(start, start + changed.length);
        return;
      }
      if (PAIRS[e.key] && !mod && s === en) {
        var nextChar = v.charAt(s);
        if (e.key === "\"" && nextChar === "\"") { e.preventDefault(); ta.setSelectionRange(s + 1, s + 1); return; }
        if (!nextChar || /[\s)\]};,]/.test(nextChar)) {
          if (e.key === "\"" && /\w/.test(v.charAt(s - 1))) return;
          e.preventDefault(); insert(e.key + PAIRS[e.key]); ta.setSelectionRange(s + 1, s + 1);
          if (e.key === "[") openAc(false);
          return;
        }
      }
      if ((e.key === ")" || e.key === "]" || e.key === "}") && s === en && v.charAt(s) === e.key) {
        e.preventDefault(); ta.setSelectionRange(s + 1, s + 1); return;
      }
      if (e.key === "Backspace" && s === en && PAIRS[v.charAt(s - 1)] === v.charAt(s) && s > 0) {
        e.preventDefault(); ta.setSelectionRange(s - 1, s + 1); insert("");
      }
    });
    $ta.on("input", function () {
      ed.problems = [];
      paint(); status(); scheduleCheck();
      openAc(false);
    });
    $ta.on("scroll", sync);
    $ta.on("blur", function () { setTimeout(function () { if (document.activeElement !== ta) closeAc(); }, 150); });
    $ta.on("click", function () { closeAc(); });
    $pe.on("mousedown", ".pe-ac div", function (e) { e.preventDefault(); ed.ac.sel = Number.parseInt($(this).attr("data-ac"), 10); acceptAc(); });
    $pb.on("click", "div[data-p]", function () {
      var p = ed.problems[Number.parseInt($(this).attr("data-p"), 10)], lines = ta.value.split("\n"), off = 0;
      for (var i = 0; i < p.line - 1 && i < lines.length; i++) off += lines[i].length + 1;
      off += Math.max(0, p.col - 1);
      ta.focus(); ta.setSelectionRange(off, off + (p.len || 0));
      ta.scrollTop = Math.max(0, (p.line - 3) * 19);
      sync();
    });
    paint(); status();
    if (ta.value.trim()) scheduleCheck();
    return ed;
  }

  function enhance(root) {
    css();
    $(root).find("textarea").each(function () {
      if (this.getAttribute("data-pe")) return;
      var opts = src.modeOf(this);
      if (opts) attach(this, opts);
    });
  }

  function setup(options) {
    Object.keys(options).forEach(function (k) { src[k] = options[k]; });
  }

  function watch(root) {
    enhance(root);
    if (!window.MutationObserver || root.fhempyProWatch) return;
    root.fhempyProWatch = new MutationObserver(function () { enhance(root); });
    root.fhempyProWatch.observe(root, { childList: true, subtree: true });
  }

  return { setup: setup, enhance: enhance, watch: watch, attach: attach };
})();
