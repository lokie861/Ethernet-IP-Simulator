"""
EtherNet/IP Implicit Messaging Server (UDP port 2222)
Handles Class 1 cyclic I/O.
"""
import asyncio
import struct
import logging
import time
from typing import Optional, Callable

log = logging.getLogger(__name__)

UDP_PORT = 2222


class ImplicitProtocol(asyncio.DatagramProtocol):
    def __init__(self, assembly_obj, packet_callback: Optional[Callable] = None):
        self.assembly_obj = assembly_obj
        self.packet_callback = packet_callback
        self.transport = None
        self._sequence = 0
        self.packets_recv = 0
        self.packets_sent = 0

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data: bytes, addr):
        self.packets_recv += 1
        if len(data) < 4:
            return
        # I/O packet: sequence_count(2) + run_idle(4/2) + data
        # Simplified: treat first 2 bytes as sequence, rest as assembly data
        seq = struct.unpack_from("<H", data, 0)[0]
        payload = data[2:]
        if self.packet_callback:
            self.packet_callback("RX_UDP", addr, seq, payload)

    def error_received(self, exc):
        log.warning("UDP error: %s", exc)

    def send_io(self, dest_addr, assembly_data: bytes):
        if self.transport is None:
            return
        self._sequence = (self._sequence + 1) & 0xFFFF
        packet = struct.pack("<H", self._sequence) + assembly_data
        try:
            self.transport.sendto(packet, dest_addr)
            self.packets_sent += 1
        except Exception as e:
            log.debug("UDP send error: %s", e)


class ImplicitServer:
    """UDP server for EtherNet/IP implicit (I/O) messaging."""

    def __init__(self, assembly_obj, input_instance: int = 0x64,
                 ip: str = "0.0.0.0", port: int = UDP_PORT,
                 packet_callback: Optional[Callable] = None):
        self.assembly_obj = assembly_obj
        self.input_instance = input_instance
        self.ip = ip
        self.port = port
        self.packet_callback = packet_callback
        self._protocol: Optional[ImplicitProtocol] = None
        self._transport = None
        self._rpi_task: Optional[asyncio.Task] = None
        self.rpi_ms = 10  # default 10ms

    async def start(self):
        loop = asyncio.get_event_loop()
        self._transport, self._protocol = await loop.create_datagram_endpoint(
            lambda: ImplicitProtocol(self.assembly_obj, self.packet_callback),
            local_addr=(self.ip, self.port),
        )
        log.info("Implicit UDP server listening on %s:%d", self.ip, self.port)

    async def stop(self):
        if self._rpi_task:
            self._rpi_task.cancel()
        if self._transport:
            self._transport.close()
            self._transport = None
        log.info("Implicit server stopped")

    @property
    def packets_recv(self) -> int:
        return self._protocol.packets_recv if self._protocol else 0

    @property
    def packets_sent(self) -> int:
        return self._protocol.packets_sent if self._protocol else 0
