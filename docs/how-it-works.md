# How fhempy works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/architecture-dark.svg">
    <img alt="fhempy architecture: FHEM devices talk via BindingsIo to the fhempy Python process, which talks to your devices and cloud services. Optional fhempy peers run on other computers." src="https://raw.githubusercontent.com/fhempy/fhempy/master/docs/images/architecture-light.svg" width="860">
  </picture>
</p>

In short:

1. **FHEM** – you define a device as usual, e.g. `define livingroom fhempy googlecast`.
2. **BindingsIo** – forwards everything for that device (define, set, attr, ...) to fhempy. `fhempy_local` is created during installation and connects to the fhempy on the same computer.
3. **fhempy** – a Python process that FHEM starts automatically. It loads the matching Python module (here `googlecast`), which talks to your device or cloud service.
4. **Back to FHEM** – readings and state changes travel the same way back and show up in FHEM like for any other device.

Optionally fhempy can also run on **another computer** (a [fhempy peer](peers.md)), e.g. a Raspberry Pi next to a Bluetooth thermostat. FHEM finds it automatically and creates a `fhempy_peer_...` BindingsIo; set a device's `IODev` to it to run that device there.

## Worker processes

fhempy keeps all modules in one process as long as their Python libraries fit together. Nothing has to be configured:

- **Conflicting libraries:** a module whose libraries can't be installed together with the modules already running (e.g. it needs `paho-mqtt` 2 while another one needs 1.6.1) automatically gets its own **worker process** with its own Python environment. Modules which fit into an existing worker share it.
- **Blocking modules:** a module which blocked fhempy for more than 1 s three times within an hour is moved to its own worker process, so it doesn't freeze the other devices anymore.
- **Crashes:** a crashed worker is started again and defines its devices again; the other devices keep running.

The decision is stored in `.fhempy/workers.json` and checked again after an update. The log lines of a worker start with its name, e.g. `[tuya_cloud]`. Set the environment variable `FHEMPY_WORKERS=0` to run all modules in the fhempy process like before.

<details>
<summary>Details for developers</summary>

| Part | What it does |
| --- | --- |
| [10_fhempy.pm](../FHEM/10_fhempy.pm) | The FHEM module behind every `define ... fhempy ...` device. Hands all calls to its BindingsIo with `IOWrite`. |
| [10_BindingsIo.pm](../FHEM/10_BindingsIo.pm) | DevIo device that connects to fhempy via websocket and exchanges JSON messages. |
| [10_fhempyServer.pm](../FHEM/10_fhempyServer.pm) | Starts the local fhempy process. |
| [fhempy](../FHEM/bindings/python/fhempy/) | The Python (asyncio) server: receives the messages, runs the module function and replies. |

Example: `define castdevice fhempy googlecast "Living Room"`

1. The fhempy device sends `IOWrite` to BindingsIo.
2. BindingsIo sends a JSON websocket message to fhempy.
3. fhempy loads the module (`googlecast`), creates an instance and calls its `Define` function.
4. FHEM waits for the answer, the same way as for Perl modules, and fhempy returns the result as JSON via websocket.

At any time a module can call FHEM functions like `readingsSingleUpdate(...)` via the fhem.py module (`fhem.readingsSingleUpdate(...)`).

Worker processes ([core/workers.py](../FHEM/bindings/python/fhempy/lib/core/workers.py), [core/worker_groups.py](../FHEM/bindings/python/fhempy/lib/core/worker_groups.py)) run the same binding. FHEM only talks to the main fhempy process, which passes the messages of devices in a worker through a local unix socket and keeps FHEM's waiting logic in one place.

</details>

## Write your own module
Check the [helloworld example](../FHEM/bindings/python/fhempy/lib/helloworld/) for writing an own module. Be aware that no function which is called from FHEM is allowed to run longer than 1s. In general no blocking code should be used with asyncio. If you want to call blocking code, use utils.run_blocking.

[← Back to the README](../README.md)
