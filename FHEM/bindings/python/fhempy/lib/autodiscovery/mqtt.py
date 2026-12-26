"""Home Assistant MQTT discovery for autodiscovery.

Listens on the MQTT brokers found (local port 1883, mDNS _mqtt._tcp, the
broker of a mqtt_ha_discovery device or attribute mqtt) for the discovery
messages of ESPHome, Zigbee2MQTT, Tasmota... Every new device is offered on
its own, a click on Create defines the MQTT2_DEVICE with readingList and
setList. Nothing is created without asking.
"""

import asyncio
import functools
import importlib
import json
import re
import time
import uuid

import ifaddr

from .. import fhem, utils
from ..core import mqtt_ha
from ..esphome_device import mqtt_switch
from . import details as details_module
from . import zigbee_settings

MDNS_TYPE = "_mqtt._tcp.local."
LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = 1883
LOCAL_INTERVAL = 600
RECONNECT_DELAY = 60
# devices republish their discovery messages when Home Assistant starts
BIRTH_TOPIC = "homeassistant/status"
LOGO = "mqtt_ha_discovery.png"
# Zigbee2MQTT publishes its devices (description, power source) retained here
BRIDGE_DEVICES_TOPIC = "+/bridge/devices"
# Zigbee2MQTT bridge: online/offline (retained, last will) and its info with
# permit_join (retained, sent again on every change)
BRIDGE_STATE_TOPIC = "+/bridge/state"
BRIDGE_INFO_TOPIC = "+/bridge/info"
# answers to changed settings (zigbee_settings)
BRIDGE_OPTIONS_TOPIC = "+/bridge/response/options"
# seconds Zigbee2MQTT has to answer
OPTIONS_TIMEOUT = 15
# longest pairing time Zigbee2MQTT allows
PERMIT_JOIN_TIME = 254
# new devices offered within this time share one request for their states
STATES_DELAY = 5
# candidate status of a device not in FHEM (engine.STATUS_NEW)
STATUS_NEW = "new"
# MAC address without colons, the device id of ESPHome
MAC_ID = re.compile(r"[0-9a-fA-F]{12}$")


def local_addresses():
    addresses = {"127.0.0.1", "localhost"}
    try:
        for adapter in ifaddr.get_adapters():
            for ip in adapter.ips:
                if ip.is_IPv4:
                    addresses.add(ip.ip)
    except Exception:
        pass
    return addresses


def supported(component, payload_json):
    """mqtt_ha creates readings or sets for the entity"""
    return mqtt_ha.supported(component, payload_json)


def entity_list(device):
    return [(c, o, p) for (c, o), p in device["entities"].items()]


class MqttDiscovery:
    def __init__(self, engine):
        self.engine = engine
        self.logger = engine.logger
        self._errors = utils.ErrorLogger(engine.logger)
        # (host, port) -> task
        self._brokers = {}
        self._credentials = {}
        self._local_task = None
        # (host, port) -> connected aiomqtt client
        self._clients = {}
        # device_id -> name, fhem_name, entities, broker, created/exists
        self.devices = {}
        # state topic -> device_ids of offered devices (current values)
        self._topics = {}
        # ieee address -> Zigbee2MQTT description and power source
        self.bridge = {}
        # (broker, base topic) -> online, info (z2m info seen), pairing, until
        self.zigbee = {}
        # transaction -> future with the answer to changed settings
        self._transactions = {}
        self._states_task = None
        self._watch_tasks = set()
        self.mode = "auto"
        self.username = ""
        self.password = ""

    @property
    def brokers(self):
        return sorted(f"{host}:{port}" for host, port in self._brokers)

    # --- start/stop ---

    def configure(self, mode="auto", username="", password=""):
        """mode: auto (local broker, mDNS, mqtt_ha_discovery), off or
        host[:port] of the broker."""
        mode = (mode or "auto").strip()
        changed = (mode, username, password) != (
            self.mode,
            self.username,
            self.password,
        )
        self.mode, self.username, self.password = mode, username, password
        if changed or not self._brokers:
            self.stop()
            if self.engine.running:
                self.start()

    def start(self):
        if self.mode == "off":
            return
        if self.mode != "auto":
            host, _, port = self.mode.partition(":")
            self.add_broker(host, int(port) if port.isdigit() else LOCAL_PORT)
            return
        if self._local_task is None:
            self._local_task = asyncio.create_task(self._local_loop())

    def stop(self):
        if self._local_task is not None:
            self._local_task.cancel()
            self._local_task = None
        for task in self._brokers.values():
            task.cancel()
        self._brokers = {}
        self._zigbee_lost()
        self._clients = {}
        self._topics = {}
        if self._states_task is not None:
            self._states_task.cancel()
            self._states_task = None

    async def _local_loop(self):
        """A broker on this computer, e.g. Mosquitto or MQTT2_SERVER"""
        while True:
            if (LOCAL_HOST, LOCAL_PORT) not in self._brokers:
                try:
                    _, writer = await asyncio.wait_for(
                        asyncio.open_connection(LOCAL_HOST, LOCAL_PORT), 2
                    )
                    writer.close()
                    self.add_broker(LOCAL_HOST, LOCAL_PORT)
                except (OSError, asyncio.TimeoutError):
                    pass
            await asyncio.sleep(LOCAL_INTERVAL)

    def found_broker(self, host, port):
        """A broker announced via mDNS"""
        if self.mode != "auto" or not host:
            return
        port = int(port or LOCAL_PORT)
        if (
            port == LOCAL_PORT
            and (LOCAL_HOST, LOCAL_PORT) in self._brokers
            and host in local_addresses()
        ):
            return
        self.add_broker(host, port)

    def add_broker(self, host, port, username=None, password=None):
        """Also called by mqtt_ha_discovery for its broker"""
        if not self.engine.running or self.mode == "off":
            return
        if self.mode not in ("auto", f"{host}:{port}", host):
            return
        key = (host, int(port))
        if username:
            self._credentials[key] = (username, password)
        if key in self._brokers:
            return
        self._brokers[key] = asyncio.create_task(self._broker_loop(key))

    def credentials(self, key):
        if key in self._credentials:
            return self._credentials[key]
        return (self.username or None, self.password or None)

    async def _broker_loop(self, key):
        try:
            # paho-mqtt takes over a second to import on a Raspberry Pi
            aiomqtt = await utils.run_blocking(
                functools.partial(importlib.import_module, "aiomqtt")
            )
        except ImportError as exc:
            # e.g. aiomqtt 2 next to paho-mqtt 1.x, fhempy restart needed
            self.logger.error(f"MQTT discovery doesn't work, aiomqtt: {exc}")
            return
        host, port = key
        while True:
            username, password = self.credentials(key)
            try:
                async with aiomqtt.Client(
                    host, port, username=username, password=password
                ) as client:
                    messages = client.messages
                    await client.subscribe(mqtt_ha.DISCOVERY_TOPIC)
                    await client.subscribe(BRIDGE_DEVICES_TOPIC)
                    await client.subscribe(BRIDGE_STATE_TOPIC)
                    await client.subscribe(BRIDGE_INFO_TOPIC)
                    await client.subscribe(BRIDGE_OPTIONS_TOPIC)
                    # ESPHome, Zigbee2MQTT... send their discovery again
                    await client.publish(BIRTH_TOPIC, "online")
                    self._clients[key] = client
                    # after a reconnect: values of the offered devices
                    for topic in self._topics:
                        await client.subscribe(topic)
                    self._errors.success(f"{host}:{port}")
                    async for message in messages:
                        try:
                            await self.handle_message(
                                key, message.topic.value, message.payload
                            )
                        except Exception:
                            self.logger.exception(
                                f"Failed to handle MQTT discovery message on "
                                f"{message.topic}"
                            )
            except aiomqtt.MqttError as exc:
                # running again with the retained messages after a reconnect
                self._zigbee_lost(key)
                self._clients.pop(key, None)
                # MqttError isn't an OSError, log it without traceback
                self._errors.failed(
                    f"MQTT discovery: connection to {host}:{port} failed, retrying "
                    "in the background (attributes mqtt_username, mqtt_password)",
                    key=f"{host}:{port}",
                    exc=ConnectionError(str(exc)),
                )
                # backoff from 30s up to 15 minutes
                await self._errors.wait(RECONNECT_DELAY, key=f"{host}:{port}")

    # --- Zigbee2MQTT pairing ---

    def handle_bridge(self, broker, topic, payload):
        """bridge/state and bridge/info of Zigbee2MQTT: running and pairing
        are known without polling, z2m sends both again on every change"""
        base, _, kind = topic.rpartition("/bridge/")
        key = (tuple(broker), base)
        before = (self.zigbee_status(), self.zigbee_settings())
        bridge = self.zigbee.setdefault(
            key, {"online": False, "info": False, "pairing": False, "until": None}
        )
        if kind == "state":
            bridge["online"] = bridge_online(payload)
        else:
            info = parse_json(payload)
            # only Zigbee2MQTT sends its info with permit_join
            if not isinstance(info, dict) or "permit_join" not in info:
                return
            bridge["info"] = True
            bridge["pairing"] = bool(info["permit_join"])
            bridge["until"] = pairing_end(info) if bridge["pairing"] else None
            bridge["settings"] = zigbee_settings.read(info)
            bridge["details"] = zigbee_settings.details(info)
        if not bridge["online"] and not bridge["info"]:
            del self.zigbee[key]
        if (self.zigbee_status(), self.zigbee_settings()) != before:
            self.engine.zigbee_changed()

    def _zigbee_lost(self, broker=None):
        """No connection to the broker: the state of its bridges is unknown"""
        before = self.zigbee_status()
        for key in list(self.zigbee):
            if broker is None or key[0] == tuple(broker):
                del self.zigbee[key]
        if self.zigbee_status() != before:
            self.engine.zigbee_changed()

    def running_bridges(self):
        return [
            key
            for key, bridge in self.zigbee.items()
            if bridge["online"] and bridge["info"] and key[0] in self._clients
        ]

    def zigbee_status(self):
        """running: a Zigbee2MQTT is online, pairing: one of them lets new
        devices join, until: end of the pairing (epoch seconds) or None"""
        running = [self.zigbee[key] for key in self.running_bridges()]
        pairing = [b for b in running if b["pairing"]]
        ends = [b["until"] for b in pairing if b["until"]]
        return {
            "running": bool(running),
            "pairing": bool(pairing),
            "until": max(ends) if ends else None,
        }

    async def permit_join(self, on=True, seconds=PERMIT_JOIN_TIME):
        """Starts or stops the pairing on all running Zigbee2MQTT, returns an
        error text or ''. The new state arrives with bridge/info."""
        bridges = self.running_bridges()
        if not bridges:
            return "Zigbee2MQTT isn't running"
        # "value" for Zigbee2MQTT 1.x, 2.x only uses "time" (0 stops)
        payload = json.dumps({"value": bool(on), "time": int(seconds) if on else 0})
        errors = []
        for broker, base in bridges:
            try:
                await self._clients[broker].publish(
                    f"{base}/bridge/request/permit_join", payload
                )
            except Exception as exc:
                errors.append(f"{base}: {exc}")
        return "\n".join(errors)

    # --- Zigbee2MQTT settings ---

    def zigbee_settings(self):
        """{bridge id: {base, settings, version, adapter, address, channel}}
        of the running Zigbee2MQTT"""
        result = {}
        seen = set()
        for key in self.running_bridges():
            bridge = self.zigbee[key]
            if not bridge.get("settings"):
                continue
            broker, base = key
            # one Zigbee2MQTT on a broker which is known with two addresses
            same = (base, bridge["details"]["address"])
            if same[1] and same in seen:
                continue
            seen.add(same)
            result[zigbee_settings.bridge_id(broker, base)] = {
                "base": base,
                "settings": bridge["settings"],
                **bridge["details"],
            }
        return result

    async def change_zigbee_settings(self, bridge, wanted):
        """Sets the settings of a Zigbee2MQTT and restarts it if needed,
        returns an error text or ''. The new values arrive with bridge/info."""
        for broker, base in self.running_bridges():
            if zigbee_settings.bridge_id(broker, base) == bridge:
                break
        else:
            return f"Zigbee2MQTT {bridge} isn't running"
        client = self._clients[broker]
        transaction = f"fhempy-{uuid.uuid4().hex}"
        answer = asyncio.get_running_loop().create_future()
        self._transactions[transaction] = answer
        payload = {
            "options": zigbee_settings.options(wanted),
            "transaction": transaction,
        }
        try:
            await client.publish(f"{base}/bridge/request/options", json.dumps(payload))
            result = await asyncio.wait_for(answer, OPTIONS_TIMEOUT)
            if result.get("status") != "ok":
                return str(result.get("error") or "Zigbee2MQTT refused the change")
            data = result.get("data")
            if isinstance(data, dict) and data.get("restart_required"):
                await client.publish(f"{base}/bridge/request/restart", "")
        except asyncio.TimeoutError:
            return "Zigbee2MQTT didn't answer"
        except Exception as exc:
            return f"MQTT: {exc}"
        finally:
            del self._transactions[transaction]
        return ""

    def handle_options_answer(self, payload):
        answer = parse_json(payload)
        if not isinstance(answer, dict):
            return
        future = self._transactions.get(answer.get("transaction"))
        if future is not None and not future.done():
            future.set_result(answer)

    # --- discovery messages ---

    async def handle_message(self, broker, topic, payload):
        if topic in self._topics:
            self.handle_state(topic, payload)
        if topic.endswith("/bridge/devices"):
            self.bridge.update(details_module.bridge_devices(payload))
            return
        if topic.endswith("/bridge/response/options"):
            self.handle_options_answer(payload)
            return
        if topic.endswith("/bridge/state") or topic.endswith("/bridge/info"):
            self.handle_bridge(broker, topic, payload)
            return
        if topic.startswith("homeassistant/"):
            await self._handle_discovery(broker, topic, payload)

    async def _handle_discovery(self, broker, topic, payload):
        try:
            entities = mqtt_ha.parse_discovery(topic, payload)
        except ValueError:
            self.logger.debug(f"Ignore invalid discovery payload on {topic}")
            return
        for component, node_id, object_id, payload_json in entities:
            if not supported(component, payload_json):
                continue
            device_name, device_id = mqtt_ha.device_info(
                node_id, object_id, payload_json
            )
            device = self.devices.get(device_id)
            if device is not None:
                device["entities"][(component, object_id)] = payload_json
                if self._watched(device_id):
                    await self.watch(device_id)
                if device.get("created"):
                    await mqtt_ha.set_device_attributes(
                        self.engine.hash, device["created"], entity_list(device)
                    )
                continue
            device = {
                "name": device_name,
                "fhem_name": mqtt_ha.fhem_device_name(device_name, device_id),
                "broker": broker,
                "entities": {(component, object_id): payload_json},
                "details": details_module.DeviceDetails(),
            }
            self.devices[device_id] = device
            try:
                await self._offer(device_id, device, payload_json)
            except Exception:
                # check again with the next message of the device
                del self.devices[device_id]
                raise

    async def _offer(self, device_id, device, payload_json):
        """Offered also if it exists in FHEM: shown again when deleted"""

        async def check():
            existing = await mqtt_ha.existing_device(
                self.engine.hash, device["fhem_name"], payload_json
            )
            if not existing:
                # deleted: no updates of its attributes anymore
                device.pop("created", None)
                existing = await self._native_esphome(device_id)
            return existing or ""

        async def create():
            return await self.create(device_id)

        async def recreate(name):
            return await self.recreate(device_id, name)

        def details():
            return self.details(device_id)

        await self.engine.report(
            "mqtt",
            device_id,
            device["name"],
            "MQTT device",
            create,
            check=check,
            recreate=recreate,
            details=details,
            model=mqtt_ha.device_model(payload_json),
            hint="Found via Home Assistant MQTT discovery (e.g. ESPHome, "
            "Zigbee2MQTT, Tasmota), creates a MQTT2_DEVICE",
            logo=LOGO,
        )
        candidate = self.engine.candidates.get(f"mqtt:{device_id}")
        if candidate is not None and candidate.get("status") == STATUS_NEW:
            await self.watch(device_id)

    async def _native_esphome(self, device_id):
        """An ESP which is in FHEM without MQTT (esphome_device) isn't offered
        again. ESPHome's device id is the MAC address."""
        if not MAC_ID.match(device_id):
            return ""
        return await mqtt_switch.native_device(self.engine.hash, device_id)

    # --- current values of offered devices ---

    def details(self, device_id):
        """What the device can do and its current values for the tile"""
        device = self.devices.get(device_id)
        if device is None:
            return {}
        candidate = self.engine.candidates.get(f"mqtt:{device_id}") or {}
        if candidate.get("status") == STATUS_NEW and not self._watched(device_id):
            # e.g. deleted in FHEM and offered again
            task = asyncio.create_task(self.watch(device_id))
            self._watch_tasks.add(task)
            task.add_done_callback(self._watch_tasks.discard)
        bridge = self.bridge.get(details_module.ieee_of(device_id), {})
        return device["details"].summary(entity_list(device), device_id, bridge)

    def _watched(self, device_id):
        return any(device_id in ids for ids in self._topics.values())

    async def watch(self, device_id):
        """Subscribes the state topics of the offered device, its current
        values are shown before it is created"""
        device = self.devices[device_id]
        new = False
        for topic in device["details"].state_topics(entity_list(device)):
            if topic not in self._topics:
                self._topics[topic] = set()
                new = True
                client = self._clients.get(tuple(device["broker"]))
                if client is not None:
                    try:
                        await client.subscribe(topic)
                    except Exception as exc:
                        self.logger.debug(f"Failed to subscribe {topic}: {exc}")
            self._topics[topic].add(device_id)
        if new and self._states_task is None:
            self._states_task = asyncio.create_task(
                self._request_states_later(device["broker"])
            )

    async def unwatch(self, device_id):
        """The device is in FHEM: no more values for the tile"""
        for topic, ids in list(self._topics.items()):
            ids.discard(device_id)
            if ids:
                continue
            del self._topics[topic]
            for client in self._clients.values():
                try:
                    await client.unsubscribe(topic)
                except Exception as exc:
                    self.logger.debug(f"Failed to unsubscribe {topic}: {exc}")

    async def _request_states_later(self, broker):
        """Zigbee2MQTT... send their states after the birth message, one
        request for all devices found in the meantime"""
        try:
            await asyncio.sleep(STATES_DELAY)
            await self.request_states(broker)
        finally:
            self._states_task = None

    def handle_state(self, topic, payload):
        changed = False
        for device_id in self._topics.get(topic, ()):
            device = self.devices.get(device_id)
            if device is not None and device["details"].message(topic, payload):
                changed = True
        return changed

    async def create(self, device_id):
        """Defines the MQTT2_DEVICE, returns an error text or ''."""
        device = self.devices.get(device_id)
        if device is None:
            return f"MQTT device {device_id} isn't known anymore"
        hash = self.engine.hash
        ret = await self.ensure_mqtt_client(hash, device["broker"])
        if ret:
            return str(ret)
        name = device["fhem_name"]
        ret = await fhem.CommandDefine(hash, f"{name} MQTT2_DEVICE")
        if ret:
            return str(ret)
        device["created"] = name
        await self.unwatch(device_id)
        candidate = self.engine.candidates.get(f"mqtt:{device_id}")
        if candidate is not None:
            candidate["device"] = name
        entities = entity_list(device)
        await mqtt_ha.set_device_attributes(hash, name, entities)
        await mqtt_ha.set_new_device_details(hash, name, device["name"], entities)
        await self.request_states(device["broker"])
        return ""

    async def recreate(self, device_id, name):
        """Sets up the existing MQTT2_DEVICE again like a new device, the
        FHEM name stays (DOIFs and notifies use it). Returns an error text or
        ''."""
        device = self.devices.get(device_id)
        if device is None:
            return f"MQTT device {device_id} isn't known anymore"
        hash = self.engine.hash
        if await self._native_esphome(device_id) == name:
            return f"{name} is connected without MQTT, there is nothing to set up"
        ret = await self.ensure_mqtt_client(hash, device["broker"])
        if ret:
            return str(ret)
        # further entities of the device are added to it
        device["created"] = name
        entities = entity_list(device)
        await mqtt_ha.reset_device_attributes(hash, name, entities)
        # alias (friendly name), icon and model readings like for a new device
        await mqtt_ha.set_new_device_details(
            hash, name, device["name"], entities, replace=("alias", "icon")
        )
        await self.request_states(device["broker"])
        return ""

    async def request_states(self, broker):
        """Devices send their states (and discovery) again after Home
        Assistant's birth message: the new device gets its readings now and
        not only with the next change."""
        client = self._clients.get(tuple(broker))
        if client is None:
            return
        try:
            await client.publish(BIRTH_TOPIC, "online")
        except Exception as exc:
            self.logger.debug(f"Failed to request the states: {exc}")

    async def ensure_mqtt_client(self, hash, broker):
        """FHEM receives the messages of the broker: it is the MQTT2_SERVER of
        FHEM or a MQTT2_CLIENT exists, otherwise a MQTT2_CLIENT is created
        (without autocreate, only the offered devices are created)."""
        host, port = broker
        local = host in local_addresses()
        cmd = (
            f"my $p = {fhem.perlString(str(port))};; my $l = {1 if local else 0};; "
            "foreach my $d (keys %main::defs) { "
            "my $t = $main::defs{$d}{TYPE} // '';; "
            "return 1 if ($t eq 'MQTT2_CLIENT');; "
            "return 1 if ($l && $t eq 'MQTT2_SERVER' && "
            "(split(' ', $main::defs{$d}{DEF} // ''))[0] eq $p);; "
            "} return 0;;"
        )
        if str(await fhem.sendCommandHash(hash, cmd)).strip() == "1":
            return ""
        name = await self.engine.free_name(hash, "mqtt_broker")
        ret = await fhem.CommandDefine(hash, f"{name} MQTT2_CLIENT {host}:{port}")
        if ret:
            return ret
        await fhem.CommandAttr(hash, f"{name} autocreate no")
        username, password = self.credentials(broker)
        if username:
            await fhem.CommandAttr(hash, f"{name} username {username}")
            await fhem.sendCommandHash(
                hash,
                f"fhem({fhem.perlString(f'set {name} password {password}')}, 1)",
            )
        return ""


def parse_json(payload):
    try:
        return json.loads(payload)
    except (ValueError, TypeError):
        return None


def bridge_online(payload):
    """Zigbee2MQTT 1.x sends online/offline, 2.x {"state": "online"}"""
    value = parse_json(payload)
    if isinstance(value, dict):
        value = value.get("state")
    elif value is None:
        if isinstance(payload, (bytes, bytearray)):
            payload = payload.decode("utf-8", "replace")
        value = str(payload).strip()
    return value == "online"


def pairing_end(info):
    """End of the pairing: permit_join_end (2.x, ms) or permit_join_timeout
    (1.x, seconds left), None without time limit"""
    end = info.get("permit_join_end")
    if isinstance(end, (int, float)) and end > 0:
        return end / 1000
    left = info.get("permit_join_timeout")
    if isinstance(left, (int, float)) and left > 0:
        return time.time() + left
    return None
