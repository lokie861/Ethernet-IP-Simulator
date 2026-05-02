"""
CIP Identity Object (Class 0x01)
Handles Get_Attributes_All and Reset services.
"""
import struct
import logging
from app.protocol.cip import CIPRequest, CIPResponse, STATUS_SUCCESS, SVC_GET_ATTRIBUTES_ALL, SVC_RESET

log = logging.getLogger(__name__)


class IdentityObject:
    CLASS_ID = 0x01

    def __init__(self, device_config: dict):
        cfg = device_config
        self.vendor_id    = int(cfg.get("vendor_id", "0x001D"), 16) if isinstance(cfg.get("vendor_id"), str) else int(cfg.get("vendor_id", 0x001D))
        # device_type may be a friendly name like "motor" or a hex string like "0x0002"
        _raw_dt = cfg.get("device_type_code", cfg.get("device_type", "0x0000"))
        try:
            self.device_type = int(_raw_dt, 16) if isinstance(_raw_dt, str) and _raw_dt.startswith("0x") else int(_raw_dt)
        except (ValueError, TypeError):
            self.device_type = 0
        self.product_code = int(cfg.get("product_code", "0x0001"), 16) if isinstance(cfg.get("product_code"), str) else int(cfg.get("product_code", 1))
        self.revision     = self._parse_revision(cfg.get("revision", "1.0"))
        self.status       = int(cfg.get("status", 0))
        serial_raw = cfg.get("serial_number", "0x00000001")
        self.serial_number = int(serial_raw, 16) if isinstance(serial_raw, str) else int(serial_raw)
        name = cfg.get("product_name", "Simulated Device")
        self.product_name = name.encode("ascii")[:32]

    def _parse_revision(self, rev_str) -> tuple:
        try:
            parts = str(rev_str).split(".")
            return int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
        except Exception:
            return 1, 0

    def handle_request(self, request: CIPRequest) -> bytes:
        if request.service == SVC_GET_ATTRIBUTES_ALL:
            return self._get_attributes_all()
        if request.service == SVC_RESET:
            log.info("Identity Reset requested")
            return CIPResponse.success(SVC_RESET)
        from app.protocol.cip import STATUS_SERVICE_NOT_SUPPORTED
        return CIPResponse.error(request.service, 0x08)

    def _get_attributes_all(self) -> bytes:
        name_len = len(self.product_name)
        data = struct.pack(
            "<HHHBB HI B",
            self.vendor_id,
            self.device_type,
            self.product_code,
            self.revision[0],
            self.revision[1],
            self.status,
            self.serial_number,
            name_len,
        ) + self.product_name
        return CIPResponse.success(SVC_GET_ATTRIBUTES_ALL, data)

    def get_list_identity_data(self, ip_address: str, port: int = 44818) -> bytes:
        """Return the data for a List Identity response item."""
        try:
            ip_parts = [int(x) for x in ip_address.split(".")]
        except Exception:
            ip_parts = [0, 0, 0, 0]
        # Encap version=1, socket address item, identity attributes
        socket_addr = struct.pack(">HH4s8s", 2, port, bytes(ip_parts), b'\x00' * 8)
        name_len = len(self.product_name)
        identity = struct.pack(
            "<HHHBBHI B",
            self.vendor_id,
            self.device_type,
            self.product_code,
            self.revision[0],
            self.revision[1],
            self.status,
            self.serial_number,
            name_len,
        ) + self.product_name + b'\x00'  # state byte
        return struct.pack("<H", 1) + socket_addr + identity
