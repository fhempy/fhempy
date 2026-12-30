import asyncio
import functools
import inspect
import json
import os

from fhempy.lib import fhem

from . import utils

_README_CACHE = {}
_JS_ESCAPED_LT = r"\u003c"

# Page of a module with something of its own on it: the tables of FHEMWEB (set,
# readings, attributes, internals) are folded behind one link, everyday use needs
# none of them. The browser remembers who wants to see them. A page which stays
# (nearly) empty keeps its tables.
FOLD_TABLES = r"""
        <style>
        .fhempyFold { display: none !important; }
        #fhempyFoldLink { margin: 12px 0; }
        </style>
        <script type="text/javascript">
        $(document).ready(function() {
          var content = document.getElementById("content");
          // Fresh UI has a part of the page for each of them
          if (!content || $("html").hasClass("fhth")) return;
          var parts = $(content).find("div.makeSelect, div.makeTable.internals, " +
            "div.makeTable.readings, div.makeTable.attributes");
          if (!parts.length || document.getElementById("fhempyFoldLink")) return;
          var german = /^de/i.test(navigator.language || "");
          var link = $("<div>", {id: "fhempyFoldLink"}).append($("<a>", {href: "#"}));
          var open = false, tries = 0;
          try { open = localStorage.getItem("fhempyTables") === "1"; } catch (e) { }
          function draw() {
            parts.toggleClass("fhempyFold", !open);
            link.find("a").text(german
              ? "Readings und Attribute " + (open ? "ausblenden" : "zeigen")
              : (open ? "Hide" : "Show") + " readings and attributes");
          }
          link.find("a").on("click", function(event) {
            event.preventDefault();
            open = !open;
            try { localStorage.setItem("fhempyTables", open ? "1" : "0"); } catch (e) { }
            draw();
          });
          // most pages are filled by a script which is still loading
          function look() {
            var height = parts[0].getBoundingClientRect().top -
              parts[0].parentNode.getBoundingClientRect().top;
            if (height > 100) {
              link.insertBefore(parts[0]);
              draw();
            } else if (++tries < 40) {
              setTimeout(look, 250);
            }
          }
          look();
        });
        </script>"""


class FhemModule:
    def __init__(self, logger):
        self.logger = logger
        self.undefined = False
        try:
            self.loop = asyncio.get_running_loop()
        except RuntimeError:
            self.loop = None
        self._tasks = []
        self._conf_set = {}
        self._conf_get = {}
        self._conf_attr = {}
        # value of the attribute group for new devices, default: the module
        self.default_group = None
        self._errors_default = None
        self._poll_errors = []
        self._wake_watches = []

    async def set_attr_config(self, attr_config):
        self._conf_attr = attr_config
        await utils.handle_define_attr(self._conf_attr, self, self.hash)

    async def set_set_config(self, set_config):
        self._conf_set = set_config
        await fhem.send_default_response(
            self.hash,
            await utils.handle_set(self._conf_set, self, self.hash, ["?"], {}),
        )

    async def set_get_config(self, get_config):
        """Configure get commands and their FHEMWEB help.

        Uses the same options and parameters as set_set_config. Commands call
        get_<command>(hash, params), unless a custom "function" is configured.
        An existing module-specific Get method continues to take precedence.
        """
        self._conf_get = get_config
        if getattr(self, "hash", None) is not None:
            await self._send_get_list()

    async def _send_get_list(self):
        if type(self).Get is not FhemModule.Get:
            # own Get: FHEM asks it every time
            return
        await fhem.send_get_default_response(
            self.hash, await self.Get(self.hash, [self.hash["NAME"], "?"], {})
        )

    async def set_icon(self, icon_name):
        """Default icon, set once: the user may change or delete it later."""
        await fhem.setDefaultAttrs(self.hash, {"icon": icon_name})

    # FHEM FUNCTION
    async def FW_detailFn(self, hash, args, argsh):
        """Read current module help for each detail page, preserving Markdown."""
        FW_wname, d, room, pageHash = args

        if not hasattr(self, "hash"):
            return (
                "This device is disabled, set disable attribute "
                "to 0 or delete it to enable the device<br>"
            )

        ret = r"""<style>
        #fhempyReadme { overflow-x: auto; }
        #fhempyReadme li > p:first-child { margin-top: 0; }
        #fhempyReadme li > p:last-child { margin-bottom: 0; }
        #fhempyReadme table { border-collapse: collapse; margin: 1em 0; }
        #fhempyReadme th, #fhempyReadme td {
          border: 1px solid; padding: 0.4em 0.6em;
          vertical-align: top; white-space: normal;
        }
        #fhempyReadme th { text-align: left; }
        </style>
        <script type="text/javascript">
        function displayHelp() {
          var x = document.getElementById("fhempyReadme");
          if (x.style.display === "none") {
            x.style.display = "block";
          } else {
            x.style.display = "none";
          }
          var off = $("#fhempyReadme").position().top-20;
          $('body, html').animate({scrollTop:off}, 500);
        }
        
        $(document).ready(function() {
          // another look may have replaced the page of FHEMWEB
          if (!document.getElementById("content")) return;
          $("#content").append('<div class="makeTable help" id="fhempyReadme"></div>');
          $("#fhempyReadme").html(###README_HELP_STRING###);
          document.getElementById("fhempyReadme").style.display = "none";

          var helpConfig = ###COMMAND_HELP_CONFIG###;
          function bindHelp(kind, helpId) {
            var select = $("select." + kind);
            function updateHelp() {
              var cmd = select.val();
              var help = helpConfig[kind][cmd];
              if (!help) {
                $("#" + helpId).remove();
                return;
              }
              if (document.getElementById(helpId) === null) {
                $("<div>", {id: helpId, "class": "makeTable help"})
                  .insertAfter(select.closest("div.makeSelect"));
              }
              $("#" + helpId).html(help + "<br>");
            }
            select.change(updateHelp);
            updateHelp();
          }
          bindHelp("set", "idCmdHelp");
          bindHelp("get", "idGetHelp");
          bindHelp("attr", "idAttrHelp");

          // FHEMWEB submits Set forms normally when no same-named reading
          // exists. Use its XHR/dialog path so validation errors stay here.
          var deviceName = ###DEVICE_NAME###;
          $("div.makeSelect[cmd='set']").filter(function() {
            return $(this).attr("dev") === deviceName;
          }).find("form").off("submit.fhempy").on("submit.fhempy", function(event) {
            event.preventDefault();
            var form = $(this);
            var command = form.find("select.set").val();
            var value = form.find("[name^='val.']").map(function() {
              return $(this).val();
            }).get().join(",");
            var text = "set " + deviceName + " " + command;
            if (value) text += " " + value;
            FW_cmd(FW_root + "?cmd=" + encodeURIComponent(text) + "&XHR=1", function(response) {
              if (response) {
                if (!/^<html>[\s\S]*<\/html>/.test(response)) {
                  response = "<pre>" + FW_htmlQuote(response) + "</pre>";
                }
                FW_okDialog(response);
                return;
              }
              // Preserve the normal refresh after successful commands which
              // may create readings. Navigate without sending Set a second time.
              var reading = $(".dval").filter(function() {
                return $(this).attr("informid") === deviceName + "-" + command;
              });
              if (!reading.length || command === "attrTemplate") {
                location.href = FW_root + "?detail=" + encodeURIComponent(deviceName) +
                  "&fw_id=" + encodeURIComponent($("body").attr("fw_id") || "");
              }
            });
          });

          var helpLink = document.getElementById("content")
            .getElementsByClassName("detLink");
          if (helpLink.length == 0) {
            helpLink = document.getElementById("content")
              .getElementsByClassName("detLink devSpecHelp");
            helpLink[0].innerHTML = '<div class="detLink devSpecHelp"><a href="#" onclick="displayHelp();return false;">Device specific help</a></div>';
          } else {
            helpLink[0].innerHTML = '<div class="detLink"><a href="#" onclick="displayHelp();return false;">Help for fhempy device ###DEVICETYPE###</a></div>';
          }
        });
        </script>"""
        help_config = {
            kind: {
                command: config["help"].replace("\n", "<br>")
                for command, config in commands.items()
                if "help" in config
            }
            for kind, commands in (
                ("set", self._conf_set),
                ("get", self._conf_get),
                ("attr", self._conf_attr),
            )
        }
        ret = ret.replace(
            "###COMMAND_HELP_CONFIG###",
            json.dumps(help_config).replace("<", _JS_ESCAPED_LT),
        )

        ret = ret.replace(
            "###DEVICE_NAME###",
            json.dumps(self.hash["NAME"]).replace("<", _JS_ESCAPED_LT),
        )

        ret = ret.replace(
            "###DEVICETYPE###",
            self.hash["FHEMPYTYPE"],
        )

        # Reload on each detail page request so README edits need no restart.
        readme_str = await utils.run_blocking(
            functools.partial(self._get_readme_content)
        )
        ret = ret.replace(
            "###README_HELP_STRING###",
            json.dumps(readme_str).replace("<", _JS_ESCAPED_LT),
        )
        if type(self).FW_detailFn is not FhemModule.FW_detailFn:
            ret += FOLD_TABLES

        return ret

    def _get_readme_content(self):
        """Read and convert Markdown, including tables, lists and code blocks.

        Caches the rendered HTML keyed by file modification time (mtime) so
        that subsequent views avoid disk I/O and markdown parsing while edits
        to the README are still detected automatically without a restart.
        """
        import markdown2
        from fhempy import lib

        initfile = inspect.getfile(lib)
        fhempy_root = os.path.dirname(initfile)
        fhempy_type = self.hash["FHEMPYTYPE"]
        readme_path = os.path.join(fhempy_root, fhempy_type, "README.md")
        try:
            mtime = os.path.getmtime(readme_path)
            cached = _README_CACHE.get(fhempy_type)
            if cached and cached[0] == mtime:
                return cached[1]

            with open(readme_path, "r", encoding="utf-8") as f:
                readme_md = f.read()

            readme_str = markdown2.markdown(
                readme_md, extras=["fenced-code-blocks", "tables", "cuddled-lists"]
            )
            _README_CACHE[fhempy_type] = (mtime, readme_str)
            return readme_str
        except FileNotFoundError:
            _README_CACHE.pop(fhempy_type, None)
            return f"No README.md file found for {fhempy_type}."

    @staticmethod
    def validate_define(args, argsh):
        """Optionally return an error/usage string, or None for valid arguments.

        This must be a quick, synchronous argument check without I/O or state
        changes. The binding calls it before replacing an initialized device
        of the same type, and after loading a module for a new device. First
        loads are already acknowledged; their errors are reported in state.

        Keep validation rules and usage text in the module. Define may reuse
        this hook, including when running with an older binding. Modules that
        do not override it retain their existing behaviour.
        """
        return None

    # FHEM FUNCTION
    async def Define(self, hash, args, argsh):
        self.hash = hash
        # Undefine while Define still runs (e.g. the device moves to a worker
        # process): Define must not start servers or loops afterwards
        self.undefined = False
        self._defargs = args
        self._defargsh = argsh

        # send set to fhem if set_set_config wasn't used before
        if self._conf_set == {}:
            await self.set_set_config(self._conf_set)
        if self._conf_get == {}:
            await self._send_get_list()

        info = await utils.handle_define_attr(
            self._conf_attr, self, self.hash, {"room": "", "group": ""}
        )
        if info["init_done"] == 1:
            if info["attr"]["room"] == "":
                await fhem.CommandAttr(self.hash, f"{self.hash['NAME']} room fhempy")
            if info["attr"]["group"] == "":
                await fhem.CommandAttr(
                    self.hash,
                    f"{self.hash['NAME']} group"
                    f" {self.default_group or self.hash['FHEMPYTYPE']}",
                )

    # FHEM FUNCTION
    async def Attr(self, hash, args, argsh):
        return await utils.handle_attr(self._conf_attr, self, hash, args, argsh)

    # FHEM FUNCTION
    async def Set(self, hash, args, argsh):
        return await utils.handle_set(self._conf_set, self, hash, args, argsh)

    # FHEM FUNCTION
    async def Get(self, hash, args, argsh):
        # Preserve the previous empty reply for modules without get commands.
        if not self._conf_get:
            return ""
        return await utils.handle_get(self._conf_get, self, hash, args, argsh)

    # a restarted task which ran that long without error counts as working
    RESTART_HEALTHY_AFTER = 600

    def create_async_task(self, coro, restart=False):
        """Run coro in the background, cancelled on Undefine.

        restart=True: pass the coroutine function (e.g. self.update_loop,
        not self.update_loop()). If it stops because of an unexpected error,
        it's started again with backoff (5s doubling up to 10min) instead of
        leaving the device without updates until fhempy restarts."""
        if restart:
            name = getattr(coro, "__qualname__", None)
            coro = self._run_restarting(coro, name)
        task = asyncio.create_task(
            self._run_coro(coro), name=getattr(coro, "__qualname__", None)
        )
        if restart:
            task.set_name(name or "task")
        task.add_done_callback(self._handle_task_result)
        self._tasks.append(task)
        return task

    # --- one poll/reconnect loop for all modules ---

    @property
    def connection_errors(self):
        """ErrorLogger of this device: warning on the first failure, info on
        recovery, a summary once a day, reading connection online/offline."""
        if getattr(self, "_errors_default", None) is None:
            hash = getattr(self, "hash", None)
            self._errors_default = utils.ErrorLogger(
                self.logger,
                hash if isinstance(hash, dict) else None,
                connection=isinstance(hash, dict),
            )
        return self._errors_default

    def poll(
        self,
        update,
        interval,
        *,
        key=None,
        message="Device not reachable, retrying in the background",
        errors=None,
        maximum=None,
        expected=None,
    ):
        """Runs await update() every interval seconds in the background,
        the same way for all modules:

        - update() raises if the device/service isn't reachable. The first
          failure is one warning, the recovery one info line, in between a
          summary once a day (utils.ErrorLogger, reading connection).
        - While it fails, the first retry comes after at most 30s, then the
          delay doubles up to 15 minutes (maximum, at least interval).
        - reconnect_now() (or an event watcher such as
          reconnect_on_ble_advertisement()) retries right away.
        - interval may be a function (e.g. returning an attribute value),
          0 or less stops the loop. Cancelled on Undefine.

        Returns the task."""
        errors = errors or self.connection_errors
        poll_errors = self.__dict__.setdefault("_poll_errors", [])
        if errors not in poll_errors:
            poll_errors.append(errors)
        return self.create_async_task(
            self._poll_loop(update, interval, key, message, errors, maximum, expected)
        )

    def reconnect_now(self):
        """The device is reachable again (event, user command): all poll()
        loops try now instead of waiting for their backoff."""
        for errors in getattr(self, "_poll_errors", []):
            errors.retry_now()

    def reconnect_on_ble_advertisement(self, address):
        """Bluetooth device: while a poll() loop fails, the shared scan
        watches for an advertisement of address and reconnects when the
        device shows up again."""
        from .core import reconnect

        watch = reconnect.BleAdvertisementWatch(
            self.logger, address, self.reconnect_now
        )
        self.__dict__.setdefault("_wake_watches", []).append(watch)
        return watch

    def _any_failing(self):
        return any(
            errors.is_failing_any() for errors in getattr(self, "_poll_errors", [])
        )

    def _update_watches(self):
        failing = self._any_failing()
        for watch in getattr(self, "_wake_watches", []):
            if failing:
                watch.start()
            else:
                watch.stop()

    def _stop_watches(self):
        for watch in getattr(self, "_wake_watches", []):
            watch.stop()
        # Define (e.g. after attr disable 0) registers them again
        self._wake_watches = []
        self._poll_errors = []

    async def _poll_loop(
        self, update, interval, key, message, errors, maximum, expected
    ):
        while True:
            try:
                await update()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                is_expected = expected(exc) if callable(expected) else expected
                errors.failed(message, key=key, exc=exc, expected=is_expected)
            else:
                errors.success(key)
            # event watchers only run while something fails
            self._update_watches()
            seconds = interval() if callable(interval) else interval
            if seconds is None or seconds <= 0:
                return
            await errors.wait(seconds, key=key, maximum=maximum)

    async def _run_restarting(self, factory, name):
        hash = getattr(self, "hash", None)
        errors = utils.ErrorLogger(
            self.logger, hash if isinstance(hash, dict) else None
        )
        loop = asyncio.get_running_loop()
        while True:
            # running for a while without error: works again, backoff reset
            healthy = None
            if errors.is_failing(name):
                healthy = loop.call_later(
                    self.RESTART_HEALTHY_AFTER, errors.success, name
                )
            try:
                await factory()
                return
            except asyncio.CancelledError:
                raise
            except Exception:
                errors.failed(
                    f"Background task {name} stopped because of an error, "
                    "it is started again",
                    key=name,
                )
            finally:
                if healthy is not None:
                    healthy.cancel()
            await asyncio.sleep(errors.next_delay(name, 5, 600))

    async def _run_coro(self, coro):
        # a cancelled task ends as cancelled, _handle_task_result ignores it
        await coro

    def _handle_task_result(self, task):
        if task in self._tasks:
            self._tasks.remove(task)
        try:
            task.result()
        except asyncio.CancelledError:
            pass
        except Exception:
            self.logger.exception(
                f"Background task {task.get_name()} stopped because of an error"
            )

    def track_async_task(self, task):
        """Cancel an already running task on Undefine, e.g. a Set which
        continues in the background."""
        self._tasks.append(task)
        task.add_done_callback(self._untrack_task)

    def _untrack_task(self, task):
        if task in self._tasks:
            self._tasks.remove(task)

    def cancel_async_task(self, task):
        if task in self._tasks:
            self._tasks.remove(task)
        task.cancel()

    # FHEM FUNCTION
    @classmethod
    async def Delete(cls, hash):
        """FHEM's delete: the device is gone for good, unlike Undefine which
        also runs on a restart, defmod or attr disable. Called after Undefine,
        without an instance, so a module removes what it keeps on disk for
        the device (keys, state files) and a new device starts fresh."""
        return None

    # FHEM FUNCTION
    async def Undefine(self, hash):
        self.undefined = True
        self._stop_watches()
        # cancel all tasks, Define might be called again (attr disable 0)
        tasks = self._tasks
        self._tasks = []
        for task in tasks:
            task.cancel()
