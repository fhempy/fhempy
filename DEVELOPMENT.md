Very quick & dirty instructions on how to run fhempy within VS Code for development.

1. Install VS Code
2. Checkout https://github.com/fhempy/fhempy to $HOME/vscode-github
3. sudo apt install python3-venv python3 python3-pip python3-dev libffi-dev libssl-dev libjpeg-dev zlib1g-dev autoconf build-essential libglib2.0-dev libdbus-1-dev bluez libbluetooth-dev git libprotocol-websocket-perl libcpanel-json-xs-perl libjson-xs-perl
4. cd $HOME/vscode-github/fhempy
5. python3 -m venv fhempy-venv
6. source fhempy-venv/bin/activate
7. You can now run fhempy within VSCode. Go to Run & Debug and click the play symbol.

If you want to create your own module:
1. Copy helloworld directory to mymodule (mymodule is the name you define)
2. Rename hellworld.py to mymodule.py
3. Rename the class helloworld in mymodule.py to mymodule
4. Run fhempy in VS Code
5. Do define test_mymodule fhempy mymodule in FHEM to see if the new module was found
6. Add an `installer` section to mymodule/manifest.json, it gives the module a tile in
   the module installer of FHEMWEB (see below)
7. Add a `discovery` section if devices of the module can be found in the network or
   via Bluetooth (see [Autodiscovery](#autodiscovery))

## Module installer tile

The "Install modules" dialog shows every module with an `installer` section in its
`manifest.json`:

```json
"installer": {
  "title": "eQ-3 thermostat",
  "description": "Control EQ3 Bluetooth radiator thermostats",
  "category": "bt",
  "name": "thermostat",
  "logo": "eq3bt.png",
  "params": [
    { "type": "mac" },
    { "label": "PIN", "help": "Only for eqiva thermostats with pairing PIN", "optional": true }
  ]
}
```

- `category`: home, energy, cars, bt, media, presence or tools
- `name`: suggested device name, `single: true` if one device is enough
- `peer`: `false` if the module only makes sense on the fhempy of the FHEM server (e.g. it
  reads files of FHEM or works together with other local modules), the installer doesn't
  offer the [peers](docs/peers.md) as "Runs on" then
- `logo`: file in `www/fhempy` (modules can share one, e.g. `bluetooth.svg`), or `icon`
  with an emoji
- `order`: position within the category (lower first), modules without come last
- `params`: define arguments with `label`, `placeholder`, `help`, `optional`, `secret`,
  `options` (select list) or `multi` (space separated values). Presets: `{"type": "mac"}`,
  `username`, `password` and `ip`, other keys override the preset.
- `args`: fixed arguments in front of the params, `modes`: alternative sets of `label`,
  `args` and `params` the user chooses from

`python3 manifest2modules.py` builds `www/fhempy/modules.json` from it, the GitHub action
of a pull request does this as well.

It also builds `www/fhempy/modules_news.json` for the "New & updated" view of the
installer: the modules of the catalog which were added or changed most recently, with
the CHANGELOG entries of their latest release. Entries count for a module when their
commit scope is the module name, e.g. `feat(doctor): ...`, so always scope commits and
PR titles with the module. A module is shown as new in the release of its first
`feat(<module>)` entry. The release workflow runs the script after semantic-release
wrote the new CHANGELOG section (`build_command`, the file is in `assets`), so every
release tag contains its own release notes.

## Autodiscovery

The autodiscovery module finds devices for every module with a `discovery` section in
its `manifest.json`. One rule or a list of rules:

```json
"discovery": {
  "mdns": ["_googlecast._tcp.local."],
  "unique": "{txt.id}",
  "title": "{txt.fn}",
  "model": "{txt.md}",
  "exists": "{txt.fn}",
  "define": ["{txt.fn}"]
}
```

- Source, one of:
  - `mdns`: service types, optionally `{"type": ..., "txt": {"sf": "1"}}` to filter TXT
    records. Values: `{name}`, `{host}`, `{ip}`, `{port}`, `{txt.<key>}`
  - `ssdp`: UPnP device types. Values: `{udn}`, `{friendly_name}`, `{model_name}`,
    `{manufacturer}`, `{ip}`
  - `ble`: list of matchers with `name`, `name_prefix`, `manufacturer_id` or
    `service_uuid`, the rule may set `min_rssi`
    (default -80, the neighbour's devices are weaker). Values: `{address}`, `{name}`,
    `{rssi}`. With `describe: true` `lib/<module>/discovery.py` has
    `def describe_ble(address, advertisement)` which returns more values, e.g. the
    model recognized from the advertisement's data for a meaningful device name
    (ble_monitor: `{label}`, `{kind}`). It runs in the event loop, keep it fast.
    `described_only: true` offers a device only if `describe_ble()` recognized it
    (value `described`), with the matcher `{"any": true}` every device around is
    checked (at most every 30s). `fallback: true`: the rule steps back if a rule of
    another module matches the device too.
  - `search: true`: `lib/<module>/discovery.py` has `async def search(ctx)`, for
    devices with their own protocol (e.g. a UDP broadcast). It runs every 10 minutes
    and must only import packages fhempy always has.
- `unique`: identifies the device, or `single: true` if one device is enough
- `exists`: text searched in the DEF of existing devices of the module (default:
  `unique`), `false` to always offer the device. `exists_word: true`: only as a whole
  word, `plug.local` isn't `tv-plug.local`
- `define`: define arguments, `params`: arguments the user enters (like the installer).
  A param with `"if": "{ask_key}"` is shown only if the device has this value
- `action`: `define` (default), `installer` (opens the module installer, `prefill`
  fills its params) or `set` (`set: {device, command, args}` runs a set on a controller
  device, e.g. Matter pairing; the controller is created if needed)

- `replaces`: `{type, internal, value}` of an old FHEM module: its device is offered as
  *Switch over*, name, attributes and readings stay. `lib/<module>/discovery.py` may have
  `release_cmd()` (Perl code which ends what the old device `$h` still has open) and
  `replaced_cmd(old_name, value)` (Perl code which cleans up afterwards)
- `setup_page`: JavaScript file in `www/fhempy` of a module which needs some time after the
  define. It sets `fhempySetupPages.<module> = function (element, device)`, which draws the
  progress into the tile.

A `search()` reports devices with `ctx.found(ip=..., title=..., <key>=...)`, helpers are
`await ctx.udp_broadcast(port, payload, wait)`, `await ctx.udp_listen(ports, wait)` and
`await ctx.hostname(ip)`. `ctx.hash` is for questions to FHEM. Example: [goodwe/discovery.py](FHEM/bindings/python/fhempy/lib/goodwe/discovery.py).

Parts which find devices themselves (e.g. MQTT discovery in `autodiscovery/mqtt.py`) offer them with
`Engine.running_instance().report(...)`.

Integrations of Home Assistant are suggested by `autodiscovery/home_assistant.py`. How their
devices are recognized is in `ha_integration/discovery.json`, which `tools/ha_catalog.py` creates
from their manifests. If a new fhempy module has no search but an integration with the same
name can be found, add it to `OWN_MODULES` there.

`python3 manifest2modules.py` also builds `lib/autodiscovery/discovery.json`.

## Worker processes

fhempy moves a module to a worker process by itself when its requirements conflict
with the modules already running or when it blocks the event loop again and again
(see README, "Worker processes"). A module runs in a worker like in the main process,
but it can't reach the instances of other modules there. If a module uses other
fhempy devices directly (`fhem_pythonbinding.getFhemPyDeviceByName`,
`loadedModuleInstances`), declare it in `manifest.json` so they always share a
process:

```json
"worker": {"with": ["xiaomi_gateway3"]}
```

Devices of the same module type are always in the same process. A module that has to
stay in the main fhempy process (e.g. `system_update`, which updates and restarts
fhempy) declares `"worker": {"core": true}`; every module in its family stays there
too.

## Keep the event loop responsive

While fhempy runs synchronous code in the event loop, FHEM waits and is frozen.
Two checks catch this before a change is merged:

- `ruff check FHEM/bindings/python/fhempy` reports blocking calls (`time.sleep`,
  `requests`, `open`, `os.path`, `subprocess`) in async functions. Use
  `utils.run_blocking` for them. Mark an intended exception with `# noqa: ASYNC230`; older
  exceptions are listed in `pyproject.toml`.
- The mocked tests fail when a single loop step takes longer than 500 ms
  (`tests/mocked/conftest.py`). Tests that block on purpose use
  `@pytest.mark.allow_blocking`.

## Talking to FHEM (BindingsIo protocol)

After connecting, fhempy asks BindingsIo for its protocol version
(`BindingsIo_protocol()`, 0 if the function is missing):

| Protocol | Commands of fhempy |
| --- | --- |
| 0 | Perl code only, BindingsIo runs it with `eval` |
| 1 | plus readings lists (`"readings": [[reading, value, changed, ifchanged], ...]`) |
| 2 | plus typed operations (`"op": "...", "args": {...}`), see `%BindingsIo_ops` |

With protocol 2, the functions in `fhem.py` (`ReadingsVal`, `AttrVal`,
`CommandAttr`, `CommandDefine`, `FW_runJavascript`, ...) send operations. Their
arguments are JSON data and are never compiled as Perl code. With older
BindingsIo versions the same functions send Perl code as before, so modules
don't need to care.

Use these functions in modules. `sendCommand*` with Perl code still works and
stays the explicit escape hatch for things without an operation. Build such
code only with `fhem.perlString()` for values. A new operation needs an entry
in `%BindingsIo_ops` (10_BindingsIo.pm), a Perl fallback in `fhem.py` and a
test in `t/FHEM/10_BindingsIo/14_operations.t`.

## Bar charts of measured values

Values which arrive long after they were measured (smart meter portals, statistics) don't
fit into FileLog or the timeline, both store the time of the event. A module can answer for
them itself, the Fresh UI then draws them with its normal chart as bars, with day, week,
month and year, zoom and comparison:

- Put `chart_box(name, series, classic_html)` of `lib/core/chart.py` in front of the detail
  page (`FW_detailFn`). `classic_html` is what the other FHEMWEB styles show.
- Add a `get history <series> <from> <to> <quarter|day|month>`. It answers with JSON, see
  the comment in `chart.py`. Use `PageAnswers` when the values have to be loaded first, FHEM
  must not wait for them.

`netzburgenland_smartmeter` is an example.

## Reconnects and devices which keep retrying

All modules poll and reconnect the same way. Don't write your own loop, let the core run it:

```python
async def Define(self, hash, args, argsh):
    ...
    self.poll(self.update, 300)                   # update() raises if unreachable
    self.reconnect_on_ble_advertisement(mac)      # Bluetooth: reconnect when it advertises

async def set_on(self, hash, params):
    await self.device.turn_on()
    self.reconnect_now()                          # it answers: poll now
```

`poll(update, interval)` (generic.FhemModule):
- One warning when it fails, one info line when it works again, in between a summary once a day.
  The reading `connection` (online/offline, `core/connection.py`) shows the problem in FHEMWEB,
  doctor and the notification center.
- While it fails, the first retry comes after at most 30s, then the delay doubles up to 15
  minutes (`maximum=`, or the poll interval if that is longer).
- `interval` may be a function (e.g. an attribute), 0 stops the loop. Cancelled on Undefine.
- `key=` for independent parts, `expected=True` (or a function of the exception) logs library
  specific "offline" exceptions like connection errors, `errors=` uses an own ErrorLogger.
- `reconnect_now()` ends the backoff wait. Call it on events that show the device is back (UDP or
  zeroconf announcement, MQTT availability, a command that reached it).

Loops that can't use `poll()` use `utils.ErrorLogger` directly:

```python
self._errors = utils.ErrorLogger(logger, hash, connection=True)
while True:
    try:
        await self.connect_and_update()
        self._errors.success()
    except Exception:
        self._errors.failed("Failed to connect")
    await self._errors.wait(300)  # poll interval, backs off while failing
```

- `retry_now()` ends `wait()` early. Reconnect on events instead of waiting for the timer
  wherever there is one: a Bluetooth advertisement of the device in the shared scan
  (`core/ble_scanner`), a zeroconf/UDP announcement, a set command of the user.

- `failed()` logs the first failure (connection errors as warning without traceback, other
  errors with traceback), a different kind of error once, everything else on debug level.
- With `hash`, the reading `lastError` gets the error text when it changes. It stays after
  recovery; its timestamp tells when it happened.
- With `state`, the state reading is set once on the first failure and set back to the previous
  value after recovery (unless the module set a new state meanwhile). No event per attempt.
- `next_delay()` returns only the backoff delay (5s doubled up to 10 minutes) for loops that
  wait on their own.
- Use `key=` for independent parts (e.g. `"login"` and `"poll"`).
- `expected=True` logs a library specific "device offline" exception like a connection error
  (warning without traceback).

As a safety net, fhempy suppresses the same log message (same logger, level and message
template) for 10 minutes, doubled while it keeps repeating, up to 6 hours. The next line says how
many were suppressed. This also covers libraries which log every reconnect attempt. With
`verbose 5` nothing is suppressed.

## Test a pull request on your system

`tools/pr-tester.py` runs fhempy from a pull request (or from master) instead of the
installed fhempy, e.g. on a Raspberry Pi. It works for fhempy started by FHEM
(fhempyServer, usually in /opt/fhem) and for fhempy running as systemd service on a peer.

```
curl -fsSLO https://raw.githubusercontent.com/fhempy/fhempy/master/tools/pr-tester.py
python3 pr-tester.py              # choose a pull request from the list
python3 pr-tester.py --pr 123     # or test pull request 123 directly
```

1. The pull request is installed into its own virtual environment
   `.fhempy/pr_test/venv`, the normal fhempy installation stays untouched.
2. The normal fhempy is stopped (`set fhempy_local stop` via telnet or FHEMWEB,
   `systemctl stop fhempy` on peers).
3. fhempy from the pull request runs in the foreground, its log is shown and saved in
   `.fhempy/pr_test/`. Check FHEM now.
4. Ctrl+C stops the test, starts the normal fhempy again and prints the number of
   errors, tracebacks and event loop blocks.

If the pull request changes FHEM modules (e.g. `10_BindingsIo.pm`), the script offers
to copy and reload them and restores the original files afterwards.
Run the script within tmux or screen when connected via SSH. If it was interrupted,
`python3 pr-tester.py --restore` starts the normal fhempy again,
`python3 pr-tester.py --clean` removes the test installation.
See `python3 pr-tester.py --help` for all options.
