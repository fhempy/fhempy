"""A small ESP: speaks the unencrypted native API of ESPHome over TCP, so the
real aioesphomeapi client can be tested without hardware."""

import asyncio

from aioesphomeapi import api_pb2 as pb
from aioesphomeapi.core import MESSAGE_TYPE_TO_PROTO

TYPES = {proto: number for number, proto in MESSAGE_TYPE_TO_PROTO.items()}


def _varint(value):
    result = bytearray()
    while value > 0x7F:
        result.append(value & 0x7F | 0x80)
        value >>= 7
    result.append(value)
    return bytes(result)


async def _read_varint(reader):
    value = shift = 0
    while True:
        byte = (await reader.readexactly(1))[0]
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value
        shift += 7


class FakeEsp:
    """entities: ListEntities...Response messages, states: state messages sent
    after a client subscribed, received: all commands of the clients"""

    def __init__(self, entities=(), states=(), **info):
        self.entities = list(entities)
        self.states = list(states)
        self.info = {
            "name": "test-esp",
            "friendly_name": "Test ESP",
            "mac_address": "AA:BB:CC:00:11:22",
            "model": "esp32dev",
            "esphome_version": "2026.11.3",
            **info,
        }
        self.received = []
        self.writers = []
        self.connections = 0
        self.port = 0
        self._server = None
        self._tasks = set()

    async def start(self):
        self._server = await asyncio.start_server(
            self._client, "127.0.0.1", self.port or None
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def stop(self):
        """switched off"""
        self._server.close()
        self.drop()
        await asyncio.sleep(0)

    def drop(self):
        for writer in self.writers:
            writer.close()
        self.writers = []

    @staticmethod
    def _write(writer, message):
        data = message.SerializeToString()
        writer.write(b"\0" + _varint(len(data)) + _varint(TYPES[type(message)]) + data)

    def send(self, message):
        for writer in self.writers:
            self._write(writer, message)

    def commands(self, proto):
        return [message for message in self.received if isinstance(message, proto)]

    async def _client(self, reader, writer):
        self.connections += 1
        self.writers.append(writer)
        try:
            while True:
                await reader.readexactly(1)
                length = await _read_varint(reader)
                proto = MESSAGE_TYPE_TO_PROTO[await _read_varint(reader)]
                message = proto()
                message.ParseFromString(await reader.readexactly(length))
                for answer in self._answers(message):
                    self._write(writer, answer)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    def _answers(self, message):
        if isinstance(message, pb.HelloRequest):
            return [
                pb.HelloResponse(
                    api_version_major=1, api_version_minor=14, name=self.info["name"]
                )
            ]
        if isinstance(message, pb.AuthenticationRequest):
            return [pb.AuthenticationResponse()]
        if isinstance(message, pb.PingRequest):
            return [pb.PingResponse()]
        if isinstance(message, pb.DisconnectRequest):
            return [pb.DisconnectResponse()]
        if isinstance(message, pb.DeviceInfoRequest):
            return [pb.DeviceInfoResponse(**self.info)]
        if isinstance(message, pb.ListEntitiesRequest):
            return [*self.entities, pb.ListEntitiesDoneResponse()]
        self.received.append(message)
        if isinstance(message, pb.SubscribeStatesRequest):
            return self.states
        return []
