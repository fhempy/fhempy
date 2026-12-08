/* Rooms (fhempy home_organizer): the FHEMWEB menu shows the rooms of the
   home and folds the technical groups (Zigbee, Logs ...) under "Technik".
   FHEMWEB loads this script on every page as extension, the technical
   groups are given in the script url. */
/* global FW_root, $ */
(function () {
  "use strict";
  var script = document.currentScript ? document.currentScript.src : "";
  function param(name) {
    var m = script.match(new RegExp("[?&]" + name + "=([^&]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }
  var organizer = param("organizer");
  if (!organizer) return;
  var tech = param("tech").split(",").filter(function (r) { return r; });
  var de = param("lang") === "DE";
  var KEY = "fhempyRoomsTechOpen";

  function roomOf(href) {
    var m = (href || "").match(/[?&]room=([^&]*)/);
    if (!m) return null;
    try { return decodeURIComponent(m[1].replace(/\+/g, " ")); } catch (e) { return m[1]; }
  }

  // f18 with a pinned menu places the page right of the menu once, when the
  // page is loaded: the wider menu (e.g. "Räume einrichten") covered the
  // left part of the page. Same calculation as f18's fixMenu().
  function refit() {
    if (!$("body").hasClass("pinnedMenu")) return;
    var margin = typeof window.f18_margin === "number" ? window.f18_margin : 10;
    var width = parseInt($("div#menu").width(), 10);
    if (width > 0) $("#content").css("left", (width + 2 * margin) + "px");
    if (typeof window.f18_resize === "function") window.f18_resize();
  }

  $(function () {
    // the block with the room links (roomBlock1 holds "Save config" in some
    // styles, the rooms are in roomBlock2 then)
    var block = $();
    var most = 0;
    $("#menu table.room").each(function () {
      var count = $(this).find("a").filter(function () { return roomOf($(this).attr("href")) !== null; }).length;
      if (count > most) { most = count; block = $(this); }
    });
    if (!block.length || !tech.length) return;
    var rows = block.find("tr").filter(function () {
      var room = roomOf($(this).find("a").attr("href"));
      return room !== null && tech.indexOf(room) >= 0;
    });
    if (!rows.length) return;
    var current = roomOf(location.search);
    var open = localStorage.getItem(KEY) === "1" || (current !== null && tech.indexOf(current) >= 0);
    $("head").append("<style>.fhempyTechHead a{opacity:.75}.fhempyTechRow a{padding-left:10px;opacity:.85}</style>");
    var head = $('<tr class="fhempyTechHead"><td><div><a href="#">' + (open ? "▾ " : "▸ ") +
      (de ? "Technik" : "Technical") + " (" + rows.length + ")</a></div></td></tr>");
    var setup = $('<tr class="fhempyTechRow"><td><div><a href="' + FW_root + "?detail=" + encodeURIComponent(organizer) + '">⚙ ' +
      (de ? "Räume einrichten" : "Set up rooms") + "</a></div></td></tr>");
    rows.addClass("fhempyTechRow").detach();
    block.append(head).append(rows).append(setup);
    rows.toggle(open);
    refit();
    head.find("a").on("click", function (e) {
      e.preventDefault();
      open = !open;
      localStorage.setItem(KEY, open ? "1" : "0");
      rows.toggle(open);
      $(this).text((open ? "▾ " : "▸ ") + (de ? "Technik" : "Technical") + " (" + rows.length + ")");
      refit();
    });
  });
})();
