import binascii
import ctypes
import logging
import struct
import time
from collections import namedtuple
from datetime import datetime
from uuid import UUID

import pexpect
import pygatt
from pygatt.backends.gatttool import gatttool as pygatt_gatttool
from pygatt.exceptions import BLEError, NotConnectedError, NotificationTimeout

_LOGGER = logging.getLogger("nespresso_ble")

# seconds the gatttool reader waits for output before it checks whether it
# should stop; gatttool's exit ends the wait right away (EOF)
RECEIVER_TIMEOUT = 30


def _receiver_run(self):
    """GATTToolReceiver.run without busy polling.

    pygatt waits for gatttool output with 12 regular expressions compiled
    again every 0.5 s, also while nothing happens: a wakeup twice a second
    for as long as the connection is kept open. The patterns are compiled
    once here and the reader only wakes up for output or every
    RECEIVER_TIMEOUT seconds.
    """
    items = sorted(
        (pattern, event)
        for event in self._event_vector.values()
        for pattern in event["patterns"]
    )
    patterns = self._connection.compile_pattern_list([item[0] for item in items])
    events = [item[1] for item in items]
    while self._parent_aliveness.is_set():
        try:
            event_index = self._connection.expect_list(
                patterns, timeout=RECEIVER_TIMEOUT
            )
        except pexpect.TIMEOUT:
            continue
        except (NotConnectedError, pexpect.EOF):
            self._event_vector["disconnected"]["event"].set()
            break
        event = events[event_index]
        event["before"] = self._connection.before
        event["after"] = self._connection.after
        event["match"] = self._connection.match
        event["event"].set()
        for clb in event["callback"]:
            clb(event)


pygatt_gatttool.GATTToolReceiver.run = _receiver_run

# the machine is not reachable (switched off, out of range, adapter busy)
# (NotConnectedError and NotificationTimeout are BLEErrors)
BLE_ERRORS = (BLEError,)

# Use full UUID since we do not use UUID from bluepy.btle
CHAR_UUID_DEVICE_NAME = UUID("00002a00-0000-1000-8000-00805f9b34fb")
CHAR_UUID_MANUFACTURER_NAME = UUID("00002a00-0000-1000-8000-00805f9b34fb")
CHAR_UUID_STATE = UUID("06aa3a12-f22a-11e3-9daa-0002a5d5c51b")
CHAR_UUID_NBCAPS = UUID("06aa3a15-f22a-11e3-9daa-0002a5d5c51b")
CHAR_UUID_SLIDER = UUID("06aa3a22-f22a-11e3-9daa-0002a5d5c51b")
CHAR_UUID_WATER_HARDNESS = UUID("06aa3a44-f22a-11e3-9daa-0002a5d5c51b")
CHAR_UUID_AUTH = UUID("06aa3a41-f22a-11e3-9daa-0002a5d5c51b")

Characteristic = namedtuple("Characteristic", ["uuid", "name", "format"])

c_uint8 = ctypes.c_uint8

manufacturer_characteristics = Characteristic(
    CHAR_UUID_MANUFACTURER_NAME, "manufacturer", "utf-8"
)
device_info_characteristics = [
    manufacturer_characteristics,
    Characteristic(CHAR_UUID_DEVICE_NAME, "device_name", "utf-8"),
]


class Flags_bits(ctypes.LittleEndianStructure):
    _fields_ = [
        ("bit0", c_uint8, 1),  # asByte & 1
        ("bit1", c_uint8, 1),  # asByte & 2
        ("bit2", c_uint8, 1),  # asByte & 4
        ("bit3", c_uint8, 1),  # asByte & 8
        ("bit4", c_uint8, 1),  # asByte & 16
        ("bit5", c_uint8, 1),  # asByte & 32
        ("bit6", c_uint8, 1),  # asByte & 64
        ("bit7", c_uint8, 1),  # asByte & 128
    ]


class Flags(ctypes.Union):
    _anonymous_ = ("bit",)
    _fields_ = [("bit", Flags_bits), ("asByte", c_uint8)]


class NespressoDeviceInfo:
    def __init__(self, manufacturer="", serial_nr="", model_nr="", device_name=""):
        self.manufacturer = manufacturer
        self.serial_nr = serial_nr
        self.model_nr = model_nr
        self.device_name = device_name

    def __str__(self):
        return "Manufacturer: {} Model: {} Serial: {} Device:{}".format(
            self.manufacturer, self.model_nr, self.serial_nr, self.device_name
        )


BYTE = Flags()
sensors_characteristics_uuid = [
    CHAR_UUID_STATE,
    CHAR_UUID_NBCAPS,
    CHAR_UUID_SLIDER,
    CHAR_UUID_WATER_HARDNESS,
]

sensors_characteristics_uuid_str = [str(x) for x in sensors_characteristics_uuid]


class BaseDecode:
    def __init__(self, name, format_type):
        self.name = name
        self.format_type = format_type

    def decode_data(self, raw_data):
        # val = struct.unpack(self.format_type,raw_data)
        val = raw_data
        if self.format_type == "caps_number":
            res = int.from_bytes(val, byteorder="big")
        elif self.format_type == "water_hardness":
            res = int.from_bytes(val[2:3], byteorder="big")
        elif self.format_type == "slider":
            res = binascii.hexlify(val)
            if (res) == b"00":
                res = 0
                # res = 'on'
            elif (res) == b"02":
                res = 1
                # res = 'off'
            else:
                res = "N/A"
        elif self.format_type == "state":
            BYTE0 = Flags()
            BYTE1 = Flags()
            BYTE2 = Flags()
            BYTE3 = Flags()

            BYTE0.asByte = val[0]
            BYTE1.asByte = val[1]
            # TODO error counter
            BYTE2.asByte = val[2]
            BYTE3.asByte = val[3]
            try:
                descaling_counter = int.from_bytes(val[6:9], byteorder="big")
            except Exception:
                _LOGGER.debug("can't get descaling counter")
                descaling_counter = 0
            return {
                "water_is_empty": BYTE0.bit0,
                "descaling_needed": BYTE0.bit2,
                "capsule_mechanism_jammed": BYTE0.bit4,
                "always_1": BYTE0.bit6,
                "water_temp_low": BYTE1.bit0,
                "awake": BYTE1.bit1,
                "water_engadged": BYTE1.bit2,
                "sleeping": BYTE1.bit3,
                "tray_sensor_during_brewing": BYTE1.bit4,
                "tray_open_tray_sensor_full": BYTE1.bit6,
                "capsule_engaged": BYTE1.bit7,
                "Fault": BYTE3.bit5,
                "descaling_counter": descaling_counter,
            }
        else:
            _LOGGER.debug("state_decoder else")
            res = val
        return {self.name: res}


sensor_decoders = {
    str(CHAR_UUID_STATE): BaseDecode(name="state", format_type="state"),
    str(CHAR_UUID_NBCAPS): BaseDecode(name="caps_number", format_type="caps_number"),
    str(CHAR_UUID_SLIDER): BaseDecode(name="slider", format_type="slider"),
    str(CHAR_UUID_WATER_HARDNESS): BaseDecode(
        name="water_hardness", format_type="water_hardness"
    ),
}


class NespressoDetect:
    def __init__(self, AUTH_CODE=None, mac=None):
        self.adapter = pygatt.backends.GATTToolBackend()
        self.nespresso_devices = [] if mac is None else [mac]
        self.auth_code = AUTH_CODE
        self.sensors = []
        self.sensordata = {}
        self.keep_connected = False
        self.dev = None

    def set_keep_connected(self, keep_connected):
        self.keep_connected = keep_connected

    def stop(self):
        # stops gatttool, which also drops the BLE connection
        self.adapter.stop()

    def _connect(self, mac):
        if self.dev is None:
            self.adapter.start(reset_on_start=False)
            self.dev = self.adapter.connect(
                mac,
                address_type=pygatt.BLEAddressType.random,
                timeout=20,
                auto_reconnect=self.keep_connected,
            )
        return self.dev

    def _release(self):
        if self.keep_connected is False:
            dev, self.dev = self.dev, None
            if dev is not None:
                dev.disconnect()
            self.adapter.stop()

    def get_info(self):
        """Raises BLE_ERRORS if the machine isn't reachable (out of range,
        switched off), the caller retries later"""
        self.devices = {}

        for mac in self.nespresso_devices:
            device = NespressoDeviceInfo(serial_nr=mac)
            try:
                dev = self._connect(mac)
                for characteristic in device_info_characteristics:
                    data = dev.char_read(characteristic.uuid)
                    setattr(
                        device,
                        characteristic.name,
                        data.decode(characteristic.format),
                    )
            except BLE_ERRORS:
                self.dev = None
                raise
            finally:
                self._release()
            self.devices[mac] = device

        return self.devices

    def get_sensors(self):
        self.sensors = {}
        for mac in self.nespresso_devices:
            try:
                characteristics = self._connect(mac).discover_characteristics()
                sensor_characteristics = []
                for characteristic in characteristics.values():
                    _LOGGER.debug(characteristic)
                    if characteristic.uuid in sensors_characteristics_uuid_str:
                        sensor_characteristics.append(characteristic)
                self.sensors[mac] = sensor_characteristics
            except BLE_ERRORS:
                self.dev = None
                raise
            finally:
                self._release()

        return self.sensors

    def make_coffee(self, mac, temp="high", volume="lungo"):
        try:
            _LOGGER.debug("make flow a coffee")
            if self.dev is None:
                self.adapter.start(reset_on_start=False)
                self.dev = self.adapter.connect(
                    mac,
                    address_type=pygatt.BLEAddressType.random,
                    timeout=20,
                    auto_reconnect=self.keep_connected,
                )
            self.connectnespresso(self.dev)
            try:
                characteristic = "06aa3a42-f22a-11e3-9daa-0002a5d5c51b"
                command = "0305070400000000"
                if temp == "high":
                    command += "02"
                elif temp == "low":
                    command += "01"
                else:
                    command += "00"

                if volume == "ristretto":
                    command += "00"
                elif volume == "espresso":
                    command += "01"
                elif volume == "lungo":
                    command += "02"
                elif volume == "hotwater":
                    command += "04"
                elif volume == "americano":
                    command += "05"
                else:
                    command += "00"
                self.dev.char_write(
                    characteristic, binascii.unhexlify(command), wait_for_response=True
                )
            except (BLEError, NotConnectedError, NotificationTimeout):
                self.dev = None
                _LOGGER.error("Failed to write characteristic for coffee flow")
            if self.keep_connected is False:
                dev, self.dev = self.dev, None
                if dev is not None:
                    dev.disconnect()
        except (BLEError, NotConnectedError, NotificationTimeout):
            self.dev = None
            _LOGGER.error("Failed to connect for coffee flow")
        if self.keep_connected is False:
            self.adapter.stop()

    def connectnespresso(self, device, tries=0):
        try:
            # Write the auth code from android or Ios apps to the specific UUID to allow catching value from the machine
            device.char_write(
                CHAR_UUID_AUTH,
                binascii.unhexlify(self.auth_code),
                wait_for_response=True,
            )
        except (BLEError, NotConnectedError, NotificationTimeout):
            self.dev = None
            _LOGGER.debug("Failed to send auth code, retrying in 5s")
            time.sleep(5)  # wait 5s
            if tries < 3:
                _LOGGER.debug("Failed to send auth code, 3 times")
                self.connectnespresso(device, tries + 1)  # retry
            else:
                raise

    def get_sensor_data(self):
        for mac, characteristics in self.sensors.items():
            try:
                dev = self._connect(mac)
                self.connectnespresso(dev)
                for characteristic in characteristics:
                    self._read_sensor(dev, mac, characteristic)
            except BLE_ERRORS:
                self.dev = None
                raise
            finally:
                self._release()

        return self.sensordata

    def _read_sensor(self, dev, mac, characteristic):
        _LOGGER.debug("characteristic {}".format(characteristic))
        data = dev.char_read_handle("0x{:04x}".format(characteristic.handle))
        if characteristic.uuid not in sensor_decoders:
            return
        _LOGGER.debug("{} data {}".format(characteristic.uuid, data))
        sensor_data = sensor_decoders[characteristic.uuid].decode_data(data)
        _LOGGER.debug("{} Got sensordata {}".format(mac, sensor_data))
        self.sensordata.setdefault(mac, {}).update(sensor_data)
