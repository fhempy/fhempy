"""Nefit Easy / Bosch XMPP client.

Based on aionefit 0.14 (https://github.com/marconfus/aionefit, MIT License,
Copyright (c) Marco Reichwald). aionefit is no longer maintained and pins
slixmpp 1.5.1, which does not validate the TLS certificate hostname
(CVE-2022-45197). This copy runs with current slixmpp versions.
"""

import asyncio
import base64
import hashlib
import json
import logging

import slixmpp
from pyaes import PADDING_NONE, AESModeOfOperationECB, Decrypter, Encrypter
from slixmpp.xmlstream import tostring

_LOGGER = logging.getLogger(__name__)

DEFAULT_HOST = "wa2-mz36-qrmzh6.bosch.de"


class AESCipher:
    """En-/decryption of the message bodies (defined by the Nefit protocol)."""

    block_size = 16

    def __init__(self, magic, access_key, password):
        # MD5 and ECB are part of the Nefit protocol, not our choice
        self.key = hashlib.md5(
            bytearray(access_key, "utf8") + magic, usedforsecurity=False
        ).digest()
        self.key += hashlib.md5(
            magic + bytearray(password, "utf8"), usedforsecurity=False
        ).digest()

    def encrypt(self, raw):
        if len(raw) % self.block_size != 0:
            raw = self._pad(raw)
        cipher = Encrypter(AESModeOfOperationECB(self.key), padding=PADDING_NONE)
        ciphertext = cipher.feed(raw) + cipher.feed()
        return base64.b64encode(ciphertext)

    def decrypt(self, enc):
        # decrypting empty data fails
        if not enc:
            return ""
        enc = base64.b64decode(enc)
        cipher = Decrypter(AESModeOfOperationECB(self.key), padding=PADDING_NONE)
        decrypted = cipher.feed(enc) + cipher.feed()
        return decrypted.decode("utf8").rstrip(chr(0))

    def _pad(self, s):
        return s + (self.block_size - len(s) % self.block_size) * chr(0)


class NefitXmppClient(slixmpp.ClientXMPP):
    """XMPP connection to the Bosch server."""

    def __init__(self, jid, password, encryption, nefit_client=None):
        super().__init__(jid, password, sasl_mech="DIGEST-MD5")
        self.nefit_client = nefit_client
        self.encryption = encryption
        self.connected_event = asyncio.Event()
        self.disconnected_event = asyncio.Event()
        self.message_event = asyncio.Event()

        self.add_event_handler("session_start", self.session_start)
        self.add_event_handler("session_end", self.session_end)
        self.add_event_handler("failed_auth", self.on_failed_auth)
        self.add_event_handler("auth_success", self.on_auth_success)
        self.add_event_handler("message", self.message_callback)
        self.add_event_handler("carbon_received", self.carbonmsg_recv_callback)
        self.add_event_handler("carbon_sent", self.carbonmsg_sent_callback)
        self.register_plugin("xep_0199")  # ping
        self.register_plugin("xep_0280")  # carbons

    def session_start(self, event):
        self.send_presence()
        self.get_roster()
        self["xep_0280"].enable()
        self.connected_event.set()

    async def session_end(self, event):
        _LOGGER.debug("Connection was closed")
        if self.nefit_client.session_end_callback:
            await self.nefit_client.session_end_callback()
        self.disconnected_event.set()

    async def on_failed_auth(self, event):
        if self.nefit_client.failed_auth_handler:
            await self.nefit_client.failed_auth_handler(event)
        else:
            _LOGGER.error("failed_auth event: %s", event)

    def on_auth_success(self, event):
        _LOGGER.debug("auth_success event: %s", event)

    async def message_callback(self, msg):
        await self.nefit_client.raw_message_callback(msg, "message")
        self.message_event.set()

    async def carbonmsg_recv_callback(self, msg):
        await self.nefit_client.raw_message_callback(msg["carbon_received"], "carbon")

    def carbonmsg_sent_callback(self, msg):
        _LOGGER.debug("Carbon sent: %s", msg["carbon_sent"])

    def send_nefit_message(self, mto, mbody):
        # the Bosch server needs a literal "&#13;" before each line break,
        # the XML serializer would escape the "&"
        body = mbody.replace("\r", "&#13;\n")
        message = self.make_message(mto=mto, mbody=body)
        message["lang"] = None
        str_data = tostring(
            message.xml,
            xmlns=message.stream.default_ns,
            stream=message.stream,
            top_level=True,
        )
        str_data = str_data.replace("&amp;#13;", "&#13;")
        message.stream.send_raw(str_data)


class NefitCore:
    _accesskey_prefix = "Ct7ZR03b_"
    _rrc_contact_prefix = "rrccontact_"
    _rrc_gateway_prefix = "rrcgateway_"
    _magic = bytearray.fromhex(
        "58f18d70f667c9c79ef7de435bf0f9b1553bbb6e61816212ab80e5b0d351fbb1"
    )

    def __init__(
        self,
        serial_number,
        access_key,
        password,
        host=DEFAULT_HOST,
        message_callback=None,
    ):
        serial_number = str(serial_number)
        self.serial_number = serial_number
        self.message_callback = message_callback
        self.failed_auth_handler = None
        self.no_content_callback = None
        self.session_end_callback = None

        self.encryption = AESCipher(self._magic, access_key, password)

        identifier = serial_number + "@" + host
        self.jid = self._rrc_contact_prefix + identifier
        self._to = self._rrc_gateway_prefix + identifier

        self.xmppclient = NefitXmppClient(
            jid=self.jid,
            password=self._accesskey_prefix + access_key,
            encryption=self.encryption,
            nefit_client=self,
        )

    def connect(self):
        """Start connecting, connected_event is set once the session runs."""
        return self.xmppclient.connect()

    def disconnect(self):
        return self.xmppclient.disconnect()

    async def raw_message_callback(self, msg, source):
        if msg["type"] not in ("chat", "normal"):
            return
        headers = msg["body"].split("\n")[:-1]
        body = msg["body"].split("\n")[-1:][0]
        _LOGGER.debug("headers: %s", headers)

        try:
            # fails if the password is wrong
            response = self.encryption.decrypt(body)
        except (UnicodeDecodeError, ValueError):
            if source == "message":
                _LOGGER.error("Error decrypting message. Password incorrect?")
                if self.failed_auth_handler:
                    await self.failed_auth_handler("auth_error_password")
            return
        _LOGGER.debug("response: %s", response)

        statusline = headers[0] if headers else ""
        parts = statusline.split(" ")
        statuscode = parts[1] if len(parts) > 1 else ""
        if statuscode == "204":
            _LOGGER.debug("Empty message (204 No Content) received")
        elif statuscode == "200":
            try:
                data = json.loads(response)
            except json.decoder.JSONDecodeError:
                _LOGGER.error("Error parsing message %s", msg)
                return
            if self.message_callback:
                await self.message_callback(data)
        else:
            _LOGGER.error("Error message received: %s %s", statusline, response)

    def get(self, path):
        msg = "GET %s HTTP/1.1\rUser-Agent: NefitEasy\r\r" % path
        _LOGGER.debug("Sending msg...%s", msg.replace("\r", "\\r"))
        self.xmppclient.send_nefit_message(mto=self._to, mbody=msg)

    def put(self, path, data):
        encrypted_data = self.encryption.encrypt(data)
        body = (
            "PUT %s HTTP/1.1\r" % path
            + "Content-Type: application/json\r"
            + "Content-Length: %i\r" % len(encrypted_data)
            + "User-Agent: NefitEasy\r\r"
            + encrypted_data.decode("utf-8")
        )
        self.xmppclient.send_nefit_message(mto=self._to, mbody=body)

    def put_value(self, path, value):
        # string values must not have a space after the ":"
        data = json.dumps({"value": value}, separators=(",", ":"))
        _LOGGER.debug("PUT %s : %s", path, data)
        self.put(path, data)

    def set_usermode(self, mode):
        self.put_value("/heatingCircuits/hc1/usermode", mode)

    def set_temperature(self, temperature):
        t = float(temperature)
        self.put_value("/heatingCircuits/hc1/temperatureRoomManual", t)
        self.put_value("/heatingCircuits/hc1/manualTempOverride/status", "on")
        self.put_value("/heatingCircuits/hc1/manualTempOverride/temperature", t)
