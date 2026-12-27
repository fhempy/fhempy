/* Fresh UI (fhempy): editor for attributes with code.
   Loaded when the first attribute is opened. Colours Perl, JSON, HTML, CSS,
   FHEM commands and icon lists and breaks one long line into readable ones.
   Formatting only changes white space between two tokens, never inside of
   texts, regular expressions or comments. The result is read again and has to
   consist of the same tokens, otherwise the text stays as it is. */
window.freshUiCode = (function () {
  "use strict";
  var OPEN = { "(": ")", "[": "]", "{": "}", "<": ">" };
  var WIDE = 90, SHORT = 70, STEP = "  ";
  function set(words) { var o = Object.create(null); words.split(" ").forEach(function (w) { o[w] = true; }); return o; }
  var KEYWORDS = set("if elsif else unless while until for foreach my our local return sub and or not xor eq ne lt gt le ge cmp x last next redo do eval defined undef use no package require die warn continue");
  var BEFORE_REGEX = set("split grep map join if elsif unless while until and or not xor return push unshift x lt gt le ge eq ne cmp print when");
  var NUMBERS = set("time wantarray __PACKAGE__ __LINE__ __FILE__");
  var OPS = ["<=>", "**=", "||=", "&&=", "//=", "...", "<<=", ">>=", "->", "++", "--", "**", "=~", "!~", "==", "!=", "<=", ">=", "&&", "||", "//", "..", "+=", "-=", "*=", "/=", ".=", "%=", "&=", "|=", "^=", "=>", "<<", ">>"];

  /* white space with a line break becomes one space */
  function joinLines(text) {
    return text.replace(/\s+/g, function (ws) { return ws.indexOf("\n") >= 0 ? " " : ws; });
  }
  /* without spaces at the end of the lines */
  function trimLines(text) {
    return text.replace(/[ \t\n]+/g, function (ws) {
      var last = ws.lastIndexOf("\n");
      return last < 0 ? ws : ws.slice(0, last).replace(/[ \t]/g, "") + ws.slice(last);
    });
  }

  /* ---------- Perl ----------
     Tokens: ws, c(omment), s(tring), r(egex), v(ariable), cast (${ @{ %{),
     n(umber), w(ord), o(perator), b(racket). `unsafe`: something this reader
     can't be sure about, such text is coloured, but never formatted. */
  function perl(src, from, once) {
    var list = [], stack = [], pos = from || 0, term = true, prev = null, res = { list: list, unsafe: false, err: null, end: 0 };
    function fail(at, key, what) { if (!res.err && !res.unsafe) res.err = { at: at, key: key, what: what }; res.unsafe = true; }
    function push(type, len, value) {
      var tok = { t: type, s: src.substr(pos, len), at: pos };
      if (value) tok.val = value;
      list.push(tok);
      pos += len;
      if (type !== "ws" && type !== "c") prev = tok;
      return tok;
    }
    /* end of a text that starts with the delimiter at p */
    function past(p) {
      var open = src.charAt(p), close = OPEN[open] || open, depth = 1;
      for (p++; p < src.length; p++) {
        var ch = src.charAt(p);
        if (ch === "\\") p++;
        else if (ch === close) { if (!--depth) return p + 1; }
        else if (ch === open) depth++;
      }
      return -1;
    }
    function text(type, len, end, raw) {
      if (end < 0) { fail(pos, "text"); end = src.length; }
      push(type, end - pos).raw = raw;
      term = false;
    }
    function quoted(word) {
      var p = pos + word.length, gap = /^\s*/.exec(src.slice(p, p + 200))[0].length, d = src.charAt(p + gap);
      if (!d || /^\s*=>/.test(src.slice(p, p + 200)) || (prev && (prev.s === "->" || prev.s === "sub" || prev.s === "&"))) return false;
      if (prev && prev.s === "{" && d === "}") return false;
      if (prev && prev.s === "-" && prev.at === pos - 1 && prev.sign) return false;
      if (d === "#" && gap) return false;
      if (/[\w=,;)]/.test(d)) { if (!/[;)]/.test(d)) res.unsafe = true; return false; }
      var end = past(p + gap), two = /^(s|tr|y)$/.test(word);
      if (end > 0 && two) {
        if (OPEN[d]) {
          end += /^\s*/.exec(src.slice(end, end + 200))[0].length;
          if (src.charAt(end) === "#") res.unsafe = true;
          end = past(end);
        } else end = past(end - 1);
      }
      var regex = /^(m|qr|s|tr|y)$/.test(word);
      if (end > 0 && regex) while (/[a-z]/.test(src.charAt(end))) end++;
      text(regex ? "r" : "s", 0, end, word === "q" || word === "qw" || d === "'");
      return true;
    }
    function bracket(ch) {
      if (OPEN[ch]) {
        var p = prev, kind = "";
        if (ch === "{") {
          if (p && (p.t === "v" || p.t === "cast" || p.s === "->" || p.s === "]" || (p.s === "}" && p.kind === "sub"))) kind = "sub";
          else if (!p || /^[)};{:]$/.test(p.s) || /^(else|continue|BEGIN|END)$/.test(p.s) || (p.t === "w" && p.named)) kind = "stmt";
        }
        var tok = push("b", 1);
        tok.kind = kind;
        stack.push(tok);
        term = true;
        return;
      }
      var top = stack[stack.length - 1];
      if (!top || OPEN[top.s] !== ch) { fail(pos, top ? "wrong" : "extra", ch); push("b", 1); term = false; return; }
      stack.pop();
      push("b", 1).kind = top.kind;
      term = ch === "}" && top.kind === "stmt";
    }
    while (pos < src.length) {
      if (once && list.length && !stack.length) break;
      var ch = src.charAt(pos), rest = src.substr(pos, 400), m;
      if ((m = /^\s+/.exec(rest))) { push("ws", m[0].length); continue; }
      if (ch === "=" && /^=[a-zA-Z]/.test(rest) && (!pos || src.charAt(pos - 1) === "\n")) res.unsafe = true;
      if (ch === "#") { var nl = src.indexOf("\n", pos); push("c", (nl < 0 ? src.length : nl) - pos); continue; }
      if (ch === "\"" || ch === "'" || ch === "`") { text("s", 0, past(pos), ch === "'"); continue; }
      if (ch === "$" || ch === "@" || ((ch === "%" || ch === "&") && term)) {
        if ((m = /^(?:\$#?|[@%&])\$*(?:(?:::)?[A-Za-z_]\w*(?:::\w+)*|(?:\d+))/.exec(rest))) { push("v", m[0].length); term = false; continue; }
        if ((m = /^(?:\$#?|[@%&])\$*(?=\{)/.exec(rest))) { push("cast", m[0].length); continue; }
        if ((m = /^\$[^\w\s]/.exec(rest))) { push("v", 2); term = false; continue; }
      }
      if ((m = /^(?:0[xXbB][\da-fA-F_]+|\d[\d_]*(?:\.(?!\.)[\d_]*)?(?:[eE][+-]?\d+)?)/.exec(rest))) { push("n", m[0].length); term = false; continue; }
      if ((m = /^[A-Za-z_]\w*(?:::\w+)*/.exec(rest))) {
        var w = m[0];
        if (/^(q|qq|qw|qr|qx|m|s|tr|y)$/.test(w) && quoted(w)) continue;
        if (/^__(END|DATA)__$/.test(w) || (w === "format" && /^format(?:\s+\w+)?\s*=[^\S\n]*\n/.test(rest))) res.unsafe = true;
        var named = prev && prev.s === "sub", key = prev && prev.s === "->";
        push("w", w.length).named = named;
        term = !NUMBERS[w] && !key;
        continue;
      }
      var proto = !!prev && !!prev.named;
      if (prev && (prev.s === "sub" || proto) && (m = /^\([\s\\$@%&*;+_[\]]*\)/.exec(rest))) { push("w", m[0].length).named = proto; term = false; continue; }
      if (OPEN[ch] && ch !== "<" || ch === ")" || ch === "]" || ch === "}") { bracket(ch); continue; }
      if (ch === "/") {
        var regex = term;
        if (prev && prev.t === "w" && term) {
          regex = !!BEFORE_REGEX[prev.s];
          if (!regex && rest.charAt(1) !== "/") res.unsafe = true;
        } else if (prev && prev.s === "}" && prev.kind === "" && rest.charAt(1) !== "/") res.unsafe = true;
        if (regex) {
          var end = past(pos);
          while (end > 0 && /[a-z]/.test(src.charAt(end))) end++;
          text("r", 0, end);
          continue;
        }
      }
      if (ch === "<" && term) {
        if ((m = /^<[$\w:]*>/.exec(rest))) { push("s", m[0].length); term = false; continue; }
        if (/^<<(?:[~A-Za-z_]|\s*["'`])/.test(rest)) res.unsafe = true;
      }
      var op = OPS.filter(function (o) { return rest.indexOf(o) === 0; })[0] || ch, sign = term;
      push("o", op.length).sign = sign;
      if (op !== "++" && op !== "--") term = true;
    }
    if (stack.length) fail(stack[stack.length - 1].at, "open", stack[stack.length - 1].s);
    res.end = pos;
    return res;
  }

  /* brackets as a tree: { open, close, items, ws of every item in .gap } */
  function tree(list) {
    var top = { items: [], end: "" }, stack = [top], gap = "";
    list.forEach(function (tok) {
      var now = stack[stack.length - 1];
      if (tok.t === "ws") { gap += tok.s; return; }
      if (tok.t === "b" && OPEN[tok.s]) {
        var g = { open: tok, items: [], gap: gap, end: "" };
        now.items.push(g);
        stack.push(g);
      } else if (tok.t === "b") { now.end = gap; stack.pop(); }
      else now.items.push({ tok: tok, gap: gap });
      gap = "";
    });
    top.end = gap;
    return top;
  }
  function has(item, s) { return !!item && !!item.tok && item.tok.s === s; }
  /* the group in one line, null if it can't be (comment or text with line breaks) */
  function flat(g) {
    var out = g.open.s;
    for (var i = 0; i < g.items.length; i++) {
      var it = g.items[i], s = it.open ? flat(it) : it.tok.t === "c" || it.tok.s.indexOf("\n") >= 0 ? null : it.tok.s;
      if (s === null) return null;
      out += joinLines(it.gap) + s;
    }
    return out + joinLines(g.end) + OPEN[g.open.s];
  }
  function isWord(item, words) { return !!item && !!item.tok && item.tok.t === "w" && words.test(item.tok.s); }
  /* marks the operators a long expression is broken at, false if there are none */
  function cut(items) {
    var size = 0, ops = [];
    items.forEach(function (it, i) {
      size += it.gap.length + ((it.open ? flat(it) : it.tok.s) || "").length;
      if (i && it.tok && ((it.tok.t === "o" && /^(\?|\.|&&|\|\|)$/.test(it.tok.s)) || (it.tok.s === ":" && ops.some(function (o) { return has(o, "?"); })) || isWord(it, /^(and|or)$/))) ops.push(it);
    });
    if (size <= WIDE || !ops.length) return false;
    ops.forEach(function (o) { o.cut = true; });
    return true;
  }
  function mode(g) {
    var items = g.items, line = flat(g), kind = g.open.kind;
    if (!items.length) return "keep";
    var kept = /\n/.test(g.end) || items.some(function (i) { return /\n/.test(i.gap); });
    var ends = items.filter(function (i) { return has(i, ";"); }).length;
    if (g.open.s === "{" && kind !== "sub") {
      var more = ends > (has(items[items.length - 1], ";") ? 1 : 0), inner = items.some(function (i) { return i.open && i.open.kind === "stmt"; });
      var data = !ends && items.some(function (i) { return has(i, "=>") || has(i, ","); }) && !inner;
      if (data) return kept ? "keep" : line !== null && line.length <= WIDE ? "keep" : "comma";
      if (kind === "stmt" || ends) return kept || more || inner || line === null || line.length > SHORT || g.chain ? "stmt" : "keep";
    }
    if (kept || kind === "sub" || line === null || line.length <= WIDE) return "keep";
    if (ends) return "keep";
    return items.some(function (i) { return has(i, ","); }) ? "comma" : cut(items) ? "ops" : "keep";
  }
  function indent(n) { return "\n" + new Array(n + 1).join(STEP); }
  function draw(g, depth) {
    // both sides of if ... else look the same
    g.items.forEach(function (it, i) {
      if (it.open && it.open.kind === "stmt") it.chain = isWord(g.items[i + 1], /^(else|elsif)$/) || isWord(g.items[i - 1], /^else$/) || isWord(g.items[i - 2], /^elsif$/);
    });
    var how = mode(g);
    if (how === "stmt") {
      g.items.reduce(function (list, it) {
        list.push(it);
        if (!has(it, ";") && it !== g.items[g.items.length - 1]) return list;
        if (!list.some(function (i) { return i.open && i.open.kind === "stmt"; })) cut(list);
        return [];
      }, []);
    }
    var breaks = how !== "keep" || /\n/.test(g.end) || g.items.some(function (i) { return /\n/.test(i.gap); });
    var inside = breaks ? depth + 1 : depth, out = g.open.s, before = null, start = true;
    g.items.forEach(function (it) {
      var gap = it.gap, line = /\n/.test(gap), blank = /\n[^\n]*\n/.test(gap) && before ? "\n" : "", note = it.tok && it.tok.t === "c";
      var after = before && before.tok && before.tok.t === "c", block = before && before.open && before.open.kind === "stmt" && how === "stmt";
      var goesOn = it.tok && (/^(else|elsif|continue)$/.test(it.tok.s) || /^[;,)]$/.test(it.tok.s) || it.tok.t === "o");
      if (has(before, ";") || (block && !goesOn)) start = true;
      var fresh = how === "stmt" ? !before || has(before, ";") || (block && !goesOn) : how === "comma" && (!before || has(before, ","));
      if (how === "ops") fresh = !before;
      if (after || line || it.cut || (fresh && !note)) {
        var deeper = how === "stmt" && !start && !(block && goesOn);
        out += blank + indent(inside + (deeper ? 1 : 0));
      } else out += note && !gap && before ? " " : gap;
      out += it.open ? draw(it, inside) : it.tok.s;
      if (!note) start = false;
      before = it;
    });
    var last = g.items[g.items.length - 1];
    out += how !== "keep" || /\n/.test(g.end) || (last && last.tok && last.tok.t === "c") ? indent(depth) : g.end;
    return out + OPEN[g.open.s];
  }
  function same(a, b) {
    var words = function (r) { return r.list.filter(function (x) { return x.t !== "ws"; }).map(function (x) { return x.t + x.s; }).join("\u0000"); };
    return !b.unsafe && words(a) === words(b);
  }
  /* one block in { }, as it is if it can't be read without doubt */
  function block(text) {
    var first = perl(text), read = first, out = text;
    // a break can make the rest of a line longer or shorter: until it stays
    for (var i = 0; i < 5; i++) {
      var top = tree(read.list);
      if (read.unsafe || top.items.length !== 1 || !top.items[0].open) return text;
      var next = draw(top.items[0], 0);
      if (next === out) break;
      out = next;
      read = perl(out);
    }
    return same(first, read) ? out : text;
  }
  function oneLine(text) {
    var read = perl(text);
    if (read.unsafe || read.list.some(function (x) { return x.t !== "ws" && (x.t === "c" || x.s.indexOf("\n") >= 0); })) return text;
    var out = read.list.map(function (x) { return x.t === "ws" ? joinLines(x.s) : x.s; }).join("");
    return same(read, perl(out)) ? out : text;
  }

  /* ---------- userReadings: name[:trigger] [modifier] { Perl }, ... ---------- */
  function userReadings(text) {
    var head = /\s*([\w.-]+(?::\S*)?(?:\s+\w+)?)\s+(?=\{)/y, comma = /\s*(,|$)/y, pos = 0, out = [];
    while (pos < text.length) {
      head.lastIndex = pos;
      var m = head.exec(text);
      if (!m) return null;
      var code = perl(text, head.lastIndex, true);
      if (code.unsafe) return null;
      out.push({ head: m[1], code: text.slice(head.lastIndex, code.end) });
      comma.lastIndex = code.end;
      if (!comma.exec(text)) return null;
      pos = comma.lastIndex;
    }
    return out.length ? out : null;
  }

  /* ---------- JSON: numbers and texts stay as they are written ---------- */
  function json(text) {
    var toks = text.match(/"(?:[^"\\]|\\.)*"|[{}[\],:]|[^\s{}[\],:"]+/g) || [], at = 0;
    function value(depth) {
      var tok = toks[at++], items = [], end = OPEN[tok];
      if (!end || !/[{[]/.test(tok)) return tok;
      while (toks[at] !== end) {
        var s = value(depth + 1);
        if (toks[at] === ":") { at++; s += ": " + value(depth + 1); }
        items.push(s);
        if (toks[at] === ",") at++;
      }
      at++;
      var line = tok + items.join(", ") + end;
      if (!items.length || (tok === "[" && line.length <= SHORT && !/[{\n]/.test(line))) return line;
      return tok + indent(depth + 1) + items.join("," + indent(depth + 1)) + indent(depth) + end;
    }
    return value(0);
  }
  function isJson(text) {
    if (!/^\s*[{[]/.test(text)) return false;
    try { return typeof JSON.parse(text) === "object"; } catch (e) { return false; }
  }

  /* ---------- CSS ---------- */
  var CSS_TOKEN = /\/\*[\s\S]*?(?:\*\/|$)|"(?:[^"\\]|\\[\s\S])*"?|'(?:[^'\\]|\\[\s\S])*'?|\((?:"[^"]*"|'[^']*'|[^()"']|\([^()]*\))*\)|[{};]|\s+|[^\s{};"'(/]+|[\s\S]/g;
  function css(text) {
    var depth = 0, out = "", fresh = true, open = 0;
    (text.match(CSS_TOKEN) || []).forEach(function (s) {
      if (/^\s+$/.test(s)) { if (!fresh) out += /\n/.test(s) ? indent(depth) : " "; fresh = fresh || /\n/.test(s); return; }
      if (s === "}") { open--; depth = Math.max(0, depth - 1); out = out.trimEnd() + indent(depth) + s + indent(depth); fresh = true; return; }
      out += s;
      fresh = s === "{" || s === ";";
      if (s === "{") { depth++; open++; }
      if (fresh) out += indent(depth);
    });
    return open ? text : trimLines(out).trim();
  }

  /* ---------- which language is it? ---------- */
  // here a line break separates entries or the text has its own grammar
  var OWN_LINES = /^(uiTable|uiState|DOIF_Readings|event_Readings|readingList|setList|getList|jsonMap)$/;
  var COMMAND = /^\s*(?:set|setreading|attr|deleteattr|deletereading|define|defmod|modify|delete|trigger|get|sleep|IF|save|rename|copy)\s+\S/;
  function lang(attr, text) {
    var v = String(text).trim();
    if (attr === "comment" || attr === "alias") return "text";
    if (attr === "userReadings") return "readings";
    if (/^Css$/i.test(attr)) return "css";
    if (isJson(v)) return "json";
    if (/^\{/.test(v)) return "perl";
    if (attr === "devStateIcon") return "icons";
    if (/^<[\w!/]/.test(v) || attr === "devStateStyle") return "html";
    if (COMMAND.test(v)) return "fhem";
    var open = v.indexOf("{");
    return open >= 0 && v.indexOf("}", open) > open ? "mixed" : "text";
  }
  function format(text, type, attr) {
    var v = String(text).trim();
    if (type === "json") return isJson(v) ? json(v) : v;
    if (type === "css") return css(v);
    if (type === "icons") return v.split(/\s+/).join("\n");
    if (type === "perl") return OWN_LINES.test(attr || "") ? v : block(v);
    if (type !== "readings") return v;
    var list = userReadings(v);
    return list ? list.map(function (r) { return r.head + " " + block(r.code); }).join(",\n") : v;
  }
  /* back to one line, for attributes that may not expect line breaks */
  function join(text, type) {
    var v = String(text).trim();
    if (type === "icons") return v.split(/\s+/).join(" ");
    if (type === "perl") return oneLine(v);
    return type === "json" && isJson(v) ? joinLines(v) : v;
  }

  /* ---------- colours ---------- */
  function esc(v) { return String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
  function scan(text, rules, plain) {
    var out = [], pos = 0, from = 0, i, m;
    while (pos < text.length) {
      for (i = 0, m = null; i < rules.length && !m; i++) { rules[i][0].lastIndex = pos; m = rules[i][0].exec(text); if (m && !m[0]) m = null; }
      if (!m) { pos++; continue; }
      if (pos > from) out.push([plain || "", text.slice(from, pos)]);
      out.push([rules[i - 1][1], m[0]]);
      from = pos = pos + m[0].length;
    }
    if (pos > from) out.push([plain || "", text.slice(from)]);
    return out;
  }
  var TAGS = [[/<!--[\s\S]*?(?:-->|$)/y, "c"], [/<\/?[a-zA-Z][\w-]*|\/?>/y, "t"]];
  var VARS = [[/\\[\s\S]/y, "n"], [/[$@]\{?\w+(?:::\w+)*\}?/y, "v"]];
  var HTML = TAGS.concat([[/"[^"]*"?|'[^']*'?/y, "s"], [/[a-zA-Z][\w-]*(?==)/y, "f"]]);
  var CSS = [[/\/\*[\s\S]*?(?:\*\/|$)/y, "c"], [/"[^"]*"?|'[^']*'?/y, "s"], [/#[\da-fA-F]{3,8}\b(?=[^{]*[;}])|\b\d+(?:\.\d+)?(?:px|em|rem|%|vh|vw|s|ms|deg)?/y, "n"], [/[\w-]+(?=\s*:[^{}]*(?:;|\}|$))/y, "f"], [/@[\w-]+|![\w]+/y, "k"], [/[.#][\w-]+/y, "t"], [/[\w-]+/y, ""]];
  var FHEM = [[/#[^\n]*/y, "c"], [/"[^"\n]*"?/y, "s"], [/\b(?:set|setreading|attr|deleteattr|deletereading|define|defmod|modify|delete|trigger|get|sleep|IF|ELSE|save|rename|copy|quit)\b(?=\s|$)/y, "k"], [/[$@%][A-Za-z_]\w*/y, "v"], [/\w+/y, ""]];
  var JSON_RULES = [[/"(?:[^"\\]|\\.)*"(?=\s*:)/y, "f"], [/"(?:[^"\\]|\\.)*"?/y, "s"], [/-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/y, "n"], [/\b(?:true|false|null)\b/y, "k"]];
  function perlColours(read) {
    var list = read.list, out = [];
    list.forEach(function (tok, i) {
      if (tok.t === "s") { out = out.concat(scan(tok.s, tok.raw ? TAGS : VARS.concat(TAGS), "s")); return; }
      var next = list[i + 1], cls = { c: "c", r: "r", v: "v", cast: "v", n: "n" }[tok.t] || "";
      if (tok.t === "w") cls = KEYWORDS[tok.s] ? "k" : next && (next.s === "(" || (next.t === "ws" && list[i + 2] && list[i + 2].s === "(")) ? "f" : "";
      out.push([cls, tok.s]);
    });
    return out;
  }
  function colours(text, type) {
    if (type === "perl") return perlColours(perl(text));
    if (type === "json") return scan(text, JSON_RULES);
    if (type === "html") return scan(text, HTML);
    if (type === "css") return scan(text, CSS);
    if (type === "icons") {
      return (text.match(/\s+|\S+/g) || []).reduce(function (out, w) {
        var a = w.indexOf(":"), b = w.indexOf(":", a + 1);
        if (a < 0) return out.concat([["", w]]);
        if (b < 0) b = w.length;
        return out.concat([["r", w.slice(0, a)], ["", ":"], ["f", w.slice(a + 1, b)], ["", w.slice(b, b + 1)], ["k", w.slice(b + 1)]]);
      }, []);
    }
    if (type === "text") return [["", text]];
    // names, commands or expressions with Perl in { } between them
    var out = [], pos = 0, at;
    while ((at = text.indexOf("{", pos)) >= 0) {
      var code = perl(text, at, true);
      if (code.err) break;
      out = out.concat(scan(text.slice(pos, at), type === "readings" ? [[/[\w.-]+(?=:|\s)/y, "f"], [/:\S*/y, "r"]] : FHEM), perlColours(code));
      pos = code.end;
    }
    return out.concat(scan(text.slice(pos), FHEM));
  }
  /* one element per line, its number is drawn by the stylesheet */
  function html(text, type, wrong) {
    var line = "", lines = [];
    colours(text, type).forEach(function (part) {
      part[1].split("\n").forEach(function (s, i) {
        if (i) { lines.push(line); line = ""; }
        if (s) line += part[0] ? '<span class="' + part[0] + '">' + esc(s) + "</span>" : esc(s);
      });
    });
    lines.push(line);
    return lines.map(function (l, i) { return '<div data-n="' + (i + 1) + '"' + (wrong && wrong.indexOf(i + 1) >= 0 ? ' class="bad"' : "") + ">" + (l || "\u200b") + "</div>"; }).join("");
  }
  /* what can't work: { line, key, what } or null */
  function check(text, type) {
    var err = null;
    if (type === "perl") err = perl(text).err;
    else if (type === "readings") {
      for (var at = text.indexOf("{"), code; at >= 0 && !err; at = text.indexOf("{", code.end)) { code = perl(text, at, true); err = code.err; }
    }
    return err && { line: text.slice(0, err.at).split("\n").length, key: err.key, what: err.what };
  }

  /* ---------- FHEM commands ----------
     One command per line, several in a line are separated by ";". A command
     goes on in the next line after a "\" and while a bracket of its Perl code
     is open. */
  /* where Perl code stays open at the end of text, -1 if nowhere */
  function openPerl(text) {
    for (var at = text.indexOf("{"), code; at >= 0; at = text.indexOf("{", code.end)) {
      code = perl(text, at, true);
      if (code.err) return /^(open|text)$/.test(code.err.key) ? at : -1;
    }
    return -1;
  }
  function commands(text) {
    var lines = String(text).split("\n"), out = [], i = 0;
    while (i < lines.length) {
      if (/^\s*(#|$)/.test(lines[i])) { i++; continue; }
      var end = i, all = lines[i];
      for (;;) {
        while (end < lines.length - 1 && /\\\s*$/.test(lines[end])) all += "\n" + lines[++end];
        var at = openPerl(all);
        if (at < 0) break;
        // a bracket that never closes does not swallow the commands below
        var far = lines.slice(i, end + 200).join("\n"), code = perl(far, at, true);
        if (code.err || code.end <= all.length) break;
        end = i + far.slice(0, code.end).split("\n").length - 1;
        all = lines.slice(i, end + 1).join("\n");
      }
      out.push({ line: i + 1, last: end + 1, text: all, send: all.replace(/\\[ \t]*\n/g, "\n").trim() });
      i = end + 1;
    }
    return out;
  }
  /* ";" inside of Perl code, where FHEM would cut the command: [positions] */
  function cuts(text) {
    var out = [];
    for (var at = text.indexOf("{"), code; at >= 0; at = text.indexOf("{", code.end)) {
      code = perl(text, at, true);
      if (code.err) break;
      for (var m, re = /;+/g, part = text.slice(at, code.end); (m = re.exec(part));) if (m[0].length % 2) out.push(at + m.index);
    }
    return out;
  }
  function doubled(text) {
    commands(text).reverse().forEach(function (c) {
      var fixed = c.text;
      cuts(fixed).reverse().forEach(function (at) { fixed = fixed.slice(0, at) + ";" + fixed.slice(at); });
      if (fixed === c.text) return;
      var lines = text.split("\n");
      lines.splice.apply(lines, [c.line - 1, c.last - c.line + 1].concat(fixed.split("\n")));
      text = lines.join("\n");
    });
    return text;
  }
  /* what FHEM would refuse. know: { cmds, mods, devs } in lower case (devs as
     they are), without it only brackets are checked. [{ line, key, what }] */
  function checkCommands(list, know) {
    var made = Object.create(null), sure = true, out = [];
    list.forEach(function (c) {
      var bad = function (at, key, what) { out.push({ line: c.line + c.text.slice(0, at).split("\n").length - 1, key: key, what: what }); };
      for (var at = c.text.indexOf("{"), code; at >= 0; at = c.text.indexOf("{", code.end)) {
        code = perl(c.text, at, true);
        if (code.err) { bad(code.err.at, code.err.key, code.err.what); return; }
      }
      var cut = cuts(c.text);
      if (cut.length) { bad(cut[0], "semi"); return; }
      var pos = 0;
      c.text.replace(/;;/g, "\u0001\u0001").split(";").every(function (part) {
        var from = pos + /^\s*/.exec(part)[0].length, s = part.trim(), words = s.split(/\s+/), word = words[0], low = word.toLowerCase();
        pos += part.length + 1;
        if (!s || s.charAt(0) === "#" || /^"[^]*"$/.test(s)) return true;
        if (s.charAt(0) === "{") {
          if (s.slice(-1) !== "}") { bad(from, "tail"); return false; }
          // it may make or rename devices
          sure = false;
          return true;
        }
        if (!know) return true;
        var full = know.cmds.indexOf(low) >= 0 ? low : know.cmds.filter(function (k) { return k.indexOf(low) === 0; })[0];
        if (!full) { if (know.mods.indexOf(low) >= 0) return true; bad(from, "cmd", word); return false; }
        var need = { set: 3, get: 3, attr: 3, setreading: 3, deleteattr: 2, "delete": 2, define: 3, defmod: 3, modify: 3, rename: 3, copy: 3 }[full];
        if (need && words.length < need) { bad(from, "args", full); return false; }
        var name = words[1], plain = /^[\w.]+$/.test(name || "") && !/^-/.test(name);
        if (/^def(ine|mod)$/.test(full)) {
          var type = words.slice(1).filter(function (w) { return !/^-/.test(w); });
          if (type.length > 1 && know.mods.indexOf(type[1].toLowerCase()) < 0) { bad(from, "type", type[1]); return false; }
          if (type[0]) made[type[0]] = true;
        } else if (plain && /^(set|get|attr|setreading|deletereading|deleteattr|delete|modify|rename|copy)$/.test(full)) {
          if (sure && !made[name] && know.devs.indexOf(name) < 0) { bad(from, "dev", name); return false; }
          if (/^(rename|copy)$/.test(full) && words[2]) made[words[2]] = true;
        }
        return true;
      });
    });
    return out;
  }

  /* ---------- the editor: a text area over its own coloured copy ----------
     opt: { attr, value, label, say(key, values), type, check(text) }; type is a
     fixed language, check gives a list of errors */
  function editor(box, opt) {
    var NAMES = { perl: "Perl", json: "JSON", html: "HTML", css: "CSS", fhem: "FHEM", icons: "devStateIcon", readings: "userReadings · Perl", mixed: "FHEM · Perl", text: "Text" };
    box.className = "fhth-ed";
    box.innerHTML = '<div class="view"><div class="in"><pre aria-hidden="true"></pre><textarea name="v" spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" wrap="soft"></textarea></div></div><div class="bar"><b></b><span class="n"></span><span class="er" role="status"></span><button type="button" class="fhth-chip"></button></div>';
    var ta = box.querySelector("textarea"), pre = box.querySelector("pre"), btn = box.querySelector(".bar button"), type = "text", marked = [];
    ta.setAttribute("aria-label", opt.label);
    btn.textContent = opt.say("edFormat");
    function paint() {
      type = opt.type || lang(opt.attr, ta.value);
      var all = opt.check ? opt.check(ta.value) : null, bad = all ? all[0] : check(ta.value, type), n = ta.value.split("\n").length;
      pre.innerHTML = html(ta.value, type, all && all.length ? all.map(function (x) { return x.line; }) : bad ? [bad.line] : marked);
      box.querySelector(".bar b").textContent = NAMES[type];
      box.querySelector(".bar .n").textContent = opt.say(n === 1 ? "edLine" : "edLines", { n: n });
      box.querySelector(".bar .er").textContent = bad ? opt.say("edErr_" + bad.key, { n: bad.line, c: bad.what }) : "";
      btn.hidden = !/^(perl|json|css|icons|readings)$/.test(type);
    }
    function replace(from, to, text) {
      ta.setSelectionRange(from, to);
      // keeps Ctrl+Z of the browser working
      if (!document.execCommand || !document.execCommand(text ? "insertText" : "delete", false, text)) { ta.setRangeText(text, from, to, "end"); paint(); }
    }
    function tidy() {
      var out = format(ta.value, type, opt.attr);
      if (out === ta.value) return;
      ta.focus();
      replace(0, ta.value.length, out);
      ta.setSelectionRange(0, 0);
    }
    ta.addEventListener("input", paint);
    ta.addEventListener("keydown", function (e) {
      if (e.isComposing || e.ctrlKey || e.metaKey || e.altKey || type === "text") return;
      var from = ta.selectionStart, to = ta.selectionEnd, begin = ta.value.lastIndexOf("\n", from - 1) + 1, line = ta.value.slice(begin, from);
      if (e.key === "Enter") {
        e.preventDefault();
        var into = /[{([]\s*$/.test(line) && type !== "icons", out = into && /^\s*[})\]]/.test(ta.value.slice(to)), pad = /^\s*/.exec(line)[0];
        replace(from, to, "\n" + pad + (into ? STEP : "") + (out ? "\n" + pad : ""));
        if (out) ta.setSelectionRange(ta.selectionStart - pad.length - 1, ta.selectionStart - pad.length - 1);
      } else if (e.key === "Tab") {
        if (from !== to || (e.shiftKey && !/^\s/.test(ta.value.slice(begin)))) return;
        e.preventDefault();
        if (!e.shiftKey) replace(from, to, STEP);
        else {
          var less = /^ {1,2}|^\t/.exec(ta.value.slice(begin));
          if (less) { replace(begin, begin + less[0].length, ""); ta.setSelectionRange(Math.max(begin, from - less[0].length), Math.max(begin, from - less[0].length)); }
        }
      } else if (e.key === "}" && /^\s+$/.test(line) && / {2}$/.test(line)) {
        e.preventDefault();
        replace(from - 2, to, "}");
      }
    });
    btn.addEventListener("click", tidy);
    ta.value = opt.type ? opt.value : format(opt.value, lang(opt.attr, opt.value), opt.attr);
    paint();
    var shown = ta.value;
    return {
      paint: paint,
      area: ta,
      write: function (text) { ta.focus({ preventScroll: true }); replace(0, ta.value.length, text); if (ta.value !== text) ta.value = text; paint(); },
      /* lines FHEM reported an error for */
      mark: function (lines) { if (lines.join() !== marked.join()) { marked = lines; paint(); } },
      /* what to store: clean and, where line breaks are not sure to work, in one line */
      result: function (lines) {
        if (!lines && ta.value === shown) return String(opt.value).trim();
        var out = format(ta.value, type, opt.attr);
        return lines && type !== "icons" ? out : join(out, type);
      }
    };
  }
  return { lang: lang, format: format, join: join, html: html, check: check, editor: editor, perl: perl, commands: commands, doubled: doubled, checkCommands: checkCommands };
})();
