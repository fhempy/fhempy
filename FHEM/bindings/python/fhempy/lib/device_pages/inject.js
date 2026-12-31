function (cfg) {
  // Never write the closing tag of a script here, this is put into a page.
  // Runs in a page of a device before its own scripts. The page is isolated
  // from FHEM (it has no origin), so it has no cookies, no storage and another
  // address. Here it gets all of them as if it was opened directly.
  "use strict";
  var real = window.location, prefix = cfg.prefix, site = new URL(cfg.site);
  var realOrigin = real.protocol + "//" + real.host, secure = real.protocol === "https:";
  var own = Object.prototype.hasOwnProperty;
  var nativeFetch = window.fetch, XHR = window.XMLHttpRequest, nativeOpen = XHR.prototype.open;
  // set by pushState if the browser refuses to change the address
  var virtual = null;

  function attempt(fn) { try { return fn(); } catch (e) { return undefined; } }

  // --- addresses ---------------------------------------------------------
  // real address (in FHEM) -> address of the device, as the page expects it
  function toSite(value) {
    var url = attempt(function () { return new URL(value); });
    if (!url || url.host !== real.host || url.pathname.indexOf(prefix) !== 0) return value;
    return site.origin + (url.pathname.slice(prefix.length) || "/") + url.search + url.hash;
  }
  var nativeBase = Object.getOwnPropertyDescriptor(Node.prototype, "baseURI").get;
  function pageUrl() { return virtual || toSite(real.href); }
  function base() { return toSite(nativeBase.call(document)); }
  // address used by the page -> real address
  function toReal(value, from) {
    if (value === null || value === undefined) return value;
    var text = String(value).trim();
    if (!text || text.charAt(0) === "#") return value;
    var url = attempt(function () { return new URL(text, from || base()); });
    if (!url || !/^(https?|wss?):$/.test(url.protocol)) return value;
    var ws = url.protocol.charAt(0) === "w";
    var scheme = ws ? (secure ? "wss:" : "ws:") : real.protocol;
    if (url.host !== site.host && url.host !== real.host) return value;
    // rewrite.py already changed the addresses in the markup
    var path = url.pathname.indexOf(prefix + "/") === 0 ? url.pathname : prefix + url.pathname;
    return scheme + "//" + real.host + path + url.search + url.hash;
  }
  // relative addresses work without a change
  function attr(value) {
    return typeof value === "string" && !/^\s*(\/|[a-z][a-z0-9+.-]*:|.*\.\.\/)/i.test(value) ? value : toReal(value);
  }

  var fake = {
    assign: function (url) { real.assign(toReal(url, base())); },
    replace: function (url) { real.replace(toReal(url, base())); },
    reload: function () { real.reload(); },
    toString: function () { return pageUrl(); }
  };
  ["href", "protocol", "host", "hostname", "port", "pathname", "search", "hash", "origin"].forEach(function (key) {
    Object.defineProperty(fake, key, {
      enumerable: true,
      get: function () { return new URL(pageUrl())[key]; },
      set: function (value) {
        if (key === "hash") { real.hash = value; return; }
        if (key === "href") { fake.assign(value); return; }
        var url = new URL(pageUrl());
        url[key] = value;
        fake.assign(url.href);
      }
    });
  });
  // rewrite.py puts it around every location.xyz of the scripts
  window.__fhempyLocation = function (value) { return value === real ? fake : value; };

  // --- requests ----------------------------------------------------------
  function moved(request) {
    var url = toReal(request.url);
    if (url === request.url) return Promise.resolve(request);
    var bodyless = request.method === "GET" || request.method === "HEAD";
    return (bodyless ? Promise.resolve(undefined) : request.arrayBuffer()).then(function (body) {
      return new Request(url, {
        method: request.method, headers: request.headers, body: body, signal: request.signal,
        credentials: request.credentials, cache: request.cache, redirect: request.redirect
      });
    });
  }
  window.fetch = function (input, init) {
    if (input instanceof Request) {
      return moved(input).then(function (request) { return nativeFetch.call(window, request, init); });
    }
    return nativeFetch.call(window, toReal(input), init);
  };
  XHR.prototype.open = function () {
    var args = Array.prototype.slice.call(arguments);
    args[1] = toReal(args[1]);
    return nativeOpen.apply(this, args);
  };
  ["WebSocket", "EventSource"].forEach(function (name) {
    if (!window[name]) return;
    window[name] = new Proxy(window[name], {
      construct: function (target, args, newTarget) {
        args[0] = toReal(args[0]);
        return Reflect.construct(target, args, newTarget);
      }
    });
  });
  if (navigator.sendBeacon) {
    var beacon = navigator.sendBeacon;
    navigator.sendBeacon = function (url, data) { return beacon.call(navigator, toReal(url), data); };
  }
  var nativeWindowOpen = window.open;
  window.open = function (url) {
    var args = Array.prototype.slice.call(arguments);
    if (url) args[0] = toReal(url);
    return nativeWindowOpen.apply(window, args);
  };
  ["pushState", "replaceState"].forEach(function (name) {
    var native = history[name];
    history[name] = function (state, title, url) {
      if (url === undefined || url === null) return native.call(history, state, title);
      var target = toReal(url, pageUrl());
      try {
        native.call(history, state, title, target);
        virtual = null;
      } catch (e) {
        native.call(history, state, title);
        virtual = toSite(target);
      }
    };
  });
  window.addEventListener("popstate", function () { virtual = null; }, true);

  // --- elements ----------------------------------------------------------
  var LINKS = { src: 1, href: 1, action: 1, formaction: 1, poster: 1, data: 1, background: 1 };
  var setAttribute = Element.prototype.setAttribute, getAttribute = Element.prototype.getAttribute;
  Element.prototype.setAttribute = function (name, value) {
    var lower = String(name).toLowerCase();
    if (lower === "referrerpolicy") return;
    setAttribute.call(this, name, LINKS[lower] ? attr(String(value)) : value);
  };
  Element.prototype.getAttribute = function (name) {
    var value = getAttribute.call(this, name);
    if (typeof value !== "string" || !LINKS[String(name).toLowerCase()]) return value;
    if (value.indexOf(realOrigin + prefix + "/") === 0) value = value.slice(realOrigin.length);
    return value.indexOf(prefix + "/") === 0 ? value.slice(prefix.length) : value;
  };
  function patch(proto, key, get, set) {
    var desc = proto && Object.getOwnPropertyDescriptor(proto, key);
    if (!desc || !desc.get || !desc.configurable) return;
    Object.defineProperty(proto, key, {
      configurable: true, enumerable: desc.enumerable,
      get: get ? function () { return get(desc.get.call(this), this); } : desc.get,
      set: desc.set && set ? function (value) { desc.set.call(this, set(value)); } : desc.set
    });
  }
  [["Image", "src"], ["Script", "src"], ["IFrame", "src"], ["Embed", "src"], ["Source", "src"], ["Media", "src"], ["Input", "src"],
    ["Link", "href"], ["Anchor", "href"], ["Area", "href"], ["Base", "href"], ["Form", "action"], ["Object", "data"]
  ].forEach(function (pair) {
    var cls = window["HTML" + pair[0] + "Element"];
    patch(cls && cls.prototype, pair[1], toSite, attr);
  });
  ["pathname", "host", "hostname", "port", "protocol", "origin"].forEach(function (key) {
    patch(HTMLAnchorElement.prototype, key, function (value, element) {
      var url = attempt(function () { return new URL(element.href); });
      return url ? url[key] : value;
    });
  });
  patch(Node.prototype, "baseURI", toSite);
  patch(Document.prototype, "URL", pageUrl);
  patch(Document.prototype, "documentURI", pageUrl);
  attempt(function () { Object.defineProperty(window, "origin", { configurable: true, value: site.origin }); });

  // markup of scripts: the browser would load it before it can be changed
  var MARKUP = /(\s(?:src|href|action|formaction|poster|data|background)\s*=\s*["']?)\/(?!\/)/gi;
  function markup(value) {
    return typeof value === "string" ? value.split(prefix + "/").join("/").replace(MARKUP, "$1" + prefix + "/") : value;
  }
  patch(Element.prototype, "innerHTML", null, markup);
  patch(Element.prototype, "outerHTML", null, markup);
  patch(window.ShadowRoot && ShadowRoot.prototype, "innerHTML", null, markup);
  var insertAdjacentHTML = Element.prototype.insertAdjacentHTML;
  Element.prototype.insertAdjacentHTML = function (where, text) { insertAdjacentHTML.call(this, where, markup(text)); };
  ["write", "writeln"].forEach(function (name) {
    var native = Document.prototype[name];
    Document.prototype[name] = function () { native.apply(this, Array.prototype.map.call(arguments, markup)); };
  });
  // and whatever came in another way
  document.addEventListener("click", function (event) {
    var link = event.target && event.target.closest && event.target.closest("a[href]");
    if (link) setAttribute.call(link, "href", attr(getAttribute.call(link, "href")));
  }, true);
  document.addEventListener("submit", function (event) {
    var form = event.target, action = form && getAttribute.call(form, "action");
    if (action) setAttribute.call(form, "action", attr(action));
  }, true);

  // --- cookies, kept by fhempy -------------------------------------------
  function send(what, body, sync) {
    var url = prefix + "/__fhempy/" + what;
    attempt(function () {
      if (!sync) {
        nativeFetch.call(window, url, { method: "POST", body: body, keepalive: body.length < 60000 }).catch(function () { /* offline */ });
        return;
      }
      var xhr = new XHR();
      nativeOpen.call(xhr, "POST", url, false);
      xhr.send(body);
    });
  }
  var cookies = cfg.cookies, sent = {};
  attempt(function () {
    Object.defineProperty(Document.prototype, "cookie", {
      configurable: true,
      get: function () { return Object.keys(cookies).map(function (key) { return key + "=" + cookies[key]; }).join("; "); },
      set: function (text) {
        text = String(text);
        var pair = text.split(";")[0], at = pair.indexOf("="), key = pair.slice(0, at).trim();
        if (at < 1) return;
        var age = /;\s*max-age\s*=\s*(-?\d+)/i.exec(text), until = /;\s*expires\s*=\s*([^;]*)/i.exec(text);
        if (age ? Number(age[1]) <= 0 : until && Date.parse(until[1]) <= Date.now()) delete cookies[key];
        else cookies[key] = pair.slice(at + 1).trim();
        // the next request, often a reload, already needs it
        if (sent[key] !== text) send("cookie", text, true);
        sent[key] = text;
      }
    });
  });

  // --- storage -----------------------------------------------------------
  // The browser hands window.name on to the next page in this frame, it
  // carries what the server may not have yet and the sessionStorage.
  var MARK = "\u0001fhempy:", carried = {}, name = window.name;
  if (name.indexOf(MARK) === 0) {
    carried = attempt(function () { return JSON.parse(name.slice(MARK.length)); }) || {};
    window.name = carried.name || "";
    if (carried.page !== cfg.page) carried = {};
  }
  var local = carried.local || cfg.storage, session = carried.session || {}, timer = null, changed = false;
  function save() {
    clearTimeout(timer);
    timer = null;
    if (changed) send("storage", JSON.stringify(local));
    changed = false;
  }
  function makeStorage(data, touched) {
    var api = {
      getItem: function (key) { key = String(key); return own.call(data, key) ? data[key] : null; },
      setItem: function (key, value) { data[String(key)] = String(value); touched(); },
      removeItem: function (key) { delete data[String(key)]; touched(); },
      clear: function () { Object.keys(data).forEach(function (key) { delete data[key]; }); touched(); },
      key: function (index) { var key = Object.keys(data)[index]; return key === undefined ? null : key; }
    };
    return new Proxy(api, {
      get: function (target, key) {
        if (key === "length") return Object.keys(data).length;
        if (own.call(target, key)) return target[key];
        return typeof key === "string" && own.call(data, key) ? data[key] : undefined;
      },
      set: function (target, key, value) { api.setItem(key, value); return true; },
      deleteProperty: function (target, key) { api.removeItem(key); return true; },
      has: function (target, key) { return own.call(target, key) || own.call(data, key); },
      ownKeys: function () { return Object.keys(data).concat(Object.keys(api)); },
      getOwnPropertyDescriptor: function (target, key) {
        if (own.call(data, key)) return { value: data[key], writable: true, enumerable: true, configurable: true };
        return own.call(api, key) ? { value: api[key], writable: true, enumerable: false, configurable: true } : undefined;
      }
    });
  }
  var storages = {
    localStorage: makeStorage(local, function () { changed = true; if (!timer) timer = setTimeout(save, 300); }),
    sessionStorage: makeStorage(session, function () { /* only in this frame */ })
  };
  Object.keys(storages).forEach(function (key) {
    attempt(function () { Object.defineProperty(window, key, { configurable: true, value: storages[key] }); });
  });
  window.addEventListener("pagehide", function () {
    save();
    attempt(function () { window.name = MARK + JSON.stringify({ page: cfg.page, name: window.name, local: local, session: session }); });
  });

  // --- what a page without origin can't have -------------------------------
  // removed, pages look for them before they use them
  attempt(function () { delete Navigator.prototype.serviceWorker; });
  ["caches", "indexedDB", "SharedWorker"].forEach(function (key) {
    attempt(function () { delete window[key]; });
    attempt(function () { if (key in window) Object.defineProperty(window, key, { configurable: true, value: undefined }); });
  });

  // Workers start from a blob, which loads the script of the page
  function worker(conf) {
    self.__fhempyLocation = function (value) { return value === self.location ? new URL(conf.site) : value; };
    var nativeFetch = self.fetch, open = XMLHttpRequest.prototype.open;
    function toReal(value) {
      var url = new URL(String(value && value.url || value), conf.site);
      var here = new URL(conf.url);
      if (!/^(https?|wss?):$/.test(url.protocol)) return value;
      if (url.host !== here.host && url.host !== new URL(conf.site).host) return value;
      var path = url.pathname.indexOf(conf.prefix + "/") === 0 ? url.pathname : conf.prefix + url.pathname;
      var ws = url.protocol.charAt(0) === "w";
      return (ws ? here.protocol.replace("http", "ws") : here.protocol) + "//" + here.host + path + url.search;
    }
    self.fetch = function (input, init) {
      return nativeFetch.call(self, typeof input === "string" || input instanceof URL ? toReal(input) : input, init);
    };
    XMLHttpRequest.prototype.open = function () {
      var args = Array.prototype.slice.call(arguments);
      args[1] = toReal(args[1]);
      return open.apply(this, args);
    };
    self.WebSocket = new Proxy(self.WebSocket, {
      construct: function (target, args) { args[0] = toReal(args[0]); return Reflect.construct(target, args); }
    });
    var run = eval;
    self.importScripts = function () {
      Array.prototype.forEach.call(arguments, function (url) {
        var xhr = new XMLHttpRequest();
        xhr.open("GET", url, false);
        xhr.send();
        if (xhr.status !== 200) throw new Error("Failed to load " + url);
        run(xhr.responseText);
      });
    };
    if (!conf.module) { self.importScripts(conf.url); return; }
    // messages wait until the module runs
    var held = [];
    function hold(event) { event.stopImmediatePropagation(); held.push(event); }
    self.addEventListener("message", hold);
    run("import(" + JSON.stringify(conf.url) + ")").then(function () {
      self.removeEventListener("message", hold);
      held.forEach(function (event) { self.dispatchEvent(new MessageEvent("message", { data: event.data, ports: event.ports })); });
    });
  }
  if (window.Worker) {
    window.Worker = new Proxy(window.Worker, {
      construct: function (target, args, newTarget) {
        var options = args[1] || {}, url = String(toReal(args[0]));
        if (!/^https?:/.test(url)) return Reflect.construct(target, args, newTarget);
        var conf = { url: url, module: options.type === "module", prefix: prefix, site: toSite(url) };
        var blob = new Blob(["(" + worker + ")(" + JSON.stringify(conf) + ")"], { type: "text/javascript" });
        return Reflect.construct(target, [URL.createObjectURL(blob), { name: options.name || "" }], newTarget);
      }
    });
  }

  // --- look of Fresh UI ----------------------------------------------------
  // light or dark as in FHEM for all pages, its colours for the ones which are
  // made of CSS variables: Zigbee2MQTT and ESPHome Device Builder
  var THEMES = {
    // a theme the user chose in Zigbee2MQTT stays (data-theme)
    zigbee2mqtt: [":root:not([data-theme])", {
      "--color-base-100": "surface", "--color-base-200": "ground", "--color-base-300": "line", "--color-base-content": "text",
      "--color-primary": "accent", "--color-primary-content": "onaccent", "--color-secondary": "accent", "--color-secondary-content": "onaccent",
      "--color-accent": "accent", "--color-accent-content": "onaccent", "--color-neutral": "raised", "--color-neutral-content": "text",
      "--color-error": "error", "--color-error-content": "onerror", "--color-success": "ok"
    }, "--radius-box:1rem;--radius-field:.75rem;--radius-selector:1rem;--depth:0;--noise:0"],
    esphome: [null, {
      "--primary-color": "accent", "--text-primary-color": "onaccent", "--error-color": "error", "--success-color": "ok",
      "--wa-color-surface-default": "ground", "--wa-color-surface-raised": "surface", "--wa-color-surface-lowered": "raised", "--wa-color-surface-border": "line",
      "--wa-color-text-normal": "text", "--wa-color-text-quiet": "muted", "--wa-color-focus": "accent"
    }, "--wa-border-radius-scale:1.4"]
  };
  var look = cfg.look, lists = [], style = null;
  function lookCss() {
    var kind = document.querySelector("esphome-app") ? "esphome" : /^zigbee2mqtt/i.test(document.title) ? "zigbee2mqtt" : "", theme = THEMES[kind];
    var css = ":root{color-scheme:" + (look.dark ? "dark" : "light") + "}";
    if (!theme) return css;
    // ESPHome can be set to light or dark on its own, then it keeps its colours
    var where = theme[0] || (look.dark ? "html.wa-dark,html.wa-dark body" : "html:not(.wa-dark),html:not(.wa-dark) body");
    return css + where + "{" + Object.keys(theme[1]).map(function (name) {
      var value = look.colors[theme[1][name]];
      return value ? name + ":" + value + "!important;" : "";
    }).join("") + theme[2] + "}" + (kind === "zigbee2mqtt" ? "body{background:" + look.colors.ground + "}" : "") + "body{font-family:'Roboto Flex',Roboto,system-ui,sans-serif}";
  }
  function dress() {
    if (!look || !document.head) return;
    if (!style) style = document.createElement("style");
    style.textContent = lookCss();
    document.head.appendChild(style);
  }
  var nativeMatch = window.matchMedia;
  function scheme(query) { return /^\s*\(\s*prefers-color-scheme\s*:\s*(dark|light)\s*\)\s*$/.exec(query); }
  window.matchMedia = function (query) {
    var wanted = scheme(query), list = nativeMatch.call(window, query);
    if (!wanted) return list;
    // the setting of FHEM instead of the one of the computer
    var fires = new EventTarget(), own = {
      media: list.media, onchange: null,
      addListener: function (fn) { fires.addEventListener("change", fn); },
      removeListener: function (fn) { fires.removeEventListener("change", fn); },
      addEventListener: function (type, fn, options) { fires.addEventListener(type, fn, options); },
      removeEventListener: function (type, fn, options) { fires.removeEventListener(type, fn, options); },
      dispatchEvent: function (event) { return fires.dispatchEvent(event); }
    };
    Object.defineProperty(own, "matches", { get: function () { return look ? look.dark === (wanted[1] === "dark") : list.matches; } });
    function tell() {
      var event = new Event("change");
      event.matches = own.matches;
      event.media = own.media;
      if (typeof own.onchange === "function") own.onchange(event);
      fires.dispatchEvent(event);
    }
    lists.push(tell);
    list.addEventListener("change", function () { if (!look) tell(); });
    return own;
  };
  dress();
  // the title and the elements of the page tell which one it is
  document.addEventListener("DOMContentLoaded", dress);
  window.addEventListener("message", function (event) {
    if (event.source !== window.parent || !event.data || !event.data.fhempyLook) return;
    event.stopImmediatePropagation();
    var before = look && look.dark;
    look = event.data.fhempyLook;
    dress();
    if (before === look.dark) return;
    lists.forEach(function (tell) { tell(); });
    // ESPHome asks for dark mode only once, when it starts
    var esphome = document.querySelector("esphome-app");
    if (esphome && typeof esphome._initDarkMode === "function") esphome._initDarkMode();
  });

  // the viewer in FHEM knows that the page is there
  if (window.parent !== window) {
    window.addEventListener("DOMContentLoaded", function () {
      window.parent.postMessage({ fhempyPage: "loaded", path: pageUrl().slice(site.origin.length) }, "*");
    });
  }
}
