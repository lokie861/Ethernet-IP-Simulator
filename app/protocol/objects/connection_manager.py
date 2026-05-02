"""
CIP Connection Manager Object (Class 0x06)
Manages Forward Open / Forward Close for implicit I/O connections.
"""
import struct
import logging
import time
from dataclasses import dataclass, field
from typing import Dict, Optional
from app.protocol.cip import (
    CIPRequest, CIPResponse,
    SVC_FORWARD_OPEN_STD, SVC_FORWARD_OPEN, SVC_FORWARD_CLOSE,
    STATUS_SUCCESS,
)

log = logging.getLogger(__name__)


@dataclass
class Connection:
    connection_serial: int
    originator_vendor_id: int
    originator_serial: int
    ot_connection_id: int  # Originator → Target
    to_connection_id: int  # Target → Originator
    rpi_ot: int           # µs
    rpi_to: int           # µs
    ot_size: int
    to_size: int
    created_at: float = field(default_factory=time.time)
    packets_recv: int = 0
    packets_sent: int = 0


class ConnectionManager:
    CLASS_ID = 0x06

    def __init__(self):
        self._connections: Dict[int, Connection] = {}
        self._next_to_connection_id = 0x10000001

    def handle_request(self, request: CIPRequest) -> bytes:
        if request.service in (SVC_FORWARD_OPEN_STD, SVC_FORWARD_OPEN):
            return self._forward_open(request)
        if request.service == SVC_FORWARD_CLOSE:
            return self._forward_close(request)
        return CIPResponse.error(request.service, 0x08)

    def _forward_open(self, request: CIPRequest) -> bytes:
        data = request.data
        if len(data) < 36:
            return CIPResponse.error(request.service, 0x20)
        try:
            # Parse Forward Open parameters (simplified)
            timeout_ticks  = data[0]
            timeout_size   = data[1]
            ot_conn_id     = struct.unpack_from("<I", data, 2)[0]
            to_conn_id_req = struct.unpack_from("<I", data, 6)[0]
            conn_serial    = struct.unpack_from("<H", data, 10)[0]
            orig_vendor_id = struct.unpack_from("<H", data, 12)[0]
            orig_serial    = struct.unpack_from("<I", data, 14)[0]
            conn_timeout   = data[18]
            rpi_ot         = struct.unpack_from("<I", data, 20)[0]
            # ot_params      = struct.unpack_from("<H", data, 24)[0]
            rpi_to         = struct.unpack_from("<I", data, 26)[0] if len(data) > 30 else rpi_ot
            ot_size        = struct.unpack_from("<H", data, 30)[0] & 0x01FF if len(data) > 32 else 0
            to_size        = struct.unpack_from("<H", data, 32)[0] & 0x01FF if len(data) > 34 else 0

            to_conn_id = self._next_to_connection_id
            self._next_to_connection_id += 1

            conn = Connection(
                connection_serial=conn_serial,
                originator_vendor_id=orig_vendor_id,
                originator_serial=orig_serial,
                ot_connection_id=ot_conn_id,
                to_connection_id=to_conn_id,
                rpi_ot=rpi_ot,
                rpi_to=rpi_to,
                ot_size=ot_size,
                to_size=to_size,
            )
            self._connections[conn_serial] = conn
            log.info("Forward Open: serial=0x%04X OT_ID=0x%08X TO_ID=0x%08X",
                     conn_serial, ot_conn_id, to_conn_id)

            # Build Forward Open response
            resp_data = struct.pack(
                "<IIHHIH",
                ot_conn_id,
                to_conn_id,
                conn_serial,
                orig_vendor_id,
                orig_serial,
                0,  # application reply size
            ) + b'\x00' * 4  # app data
            return CIPResponse.success(request.service, resp_data)

        except Exception as e:
            log.exception("Forward Open error: %s", e)
            return CIPResponse.error(request.service, 0x20)

    def _forward_close(self, request: CIPRequest) -> bytes:
        data = request.data
        if len(data) < 8:
            return CIPResponse.error(request.service, 0x20)
        conn_serial    = struct.unpack_from("<H", data, 2)[0]
        orig_vendor_id = struct.unpack_from("<H", data, 4)[0]
        orig_serial    = struct.unpack_from("<I", data, 6)[0] if len(data) >= 10 else 0

        if conn_serial in self._connections:
            del self._connections[conn_serial]
            log.info("Forward Close: serial=0x%04X", conn_serial)

        resp_data = struct.pack("<HHI", conn_serial, orig_vendor_id, orig_serial) + b'\x00\x00'
        return CIPResponse.success(request.service, resp_data)

    def get_connections(self) -> list:
        return list(self._connections.values())

    def connection_count(self) -> int:
        return len(self._connections)
