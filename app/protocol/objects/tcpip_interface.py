"""
CIP TCP/IP Interface Object (Class 0xF5)
"""
import struct
import logging
from app.protocol.cip import (
    CIPRequest, CIPResponse,
    SVC_GET_ATTRIBUTE_SINGLE, SVC_GET_ATTRIBUTES_ALL,
    STATUS_ATTRIBUTE_NOT_SUPPORTED,
)

log = logging.getLogger(__name__)


class TCPIPInterfaceObject:
    CLASS_ID = 0xF5

    def __init__(self, ip_address: str = "192.168.1.100", gateway: str = "192.168.1.1",
                 subnet: str = "255.255.255.0", hostname: str = "EIP-Simulator"):
        self.ip_address = ip_address
        self.gateway = gateway
        self.subnet = subnet
        self.hostname = hostname

    def handle_request(self, request: CIPRequest) -> bytes:
        if request.service == SVC_GET_ATTRIBUTES_ALL:
            return self._get_attributes_all()
        if request.service == SVC_GET_ATTRIBUTE_SINGLE:
            return self._get_attribute_single(request.path.attribute_id)
        return CIPResponse.error(request.service, 0x08)

    def _pack_ip(self, ip_str: str) -> bytes:
        try:
            parts = [int(x) for x in ip_str.split(".")]
            return struct.pack(">BBBB", *parts)
        except Exception:
            return b'\x00\x00\x00\x00'

    def _get_attributes_all(self) -> bytes:
        status = struct.pack("<I", 0x00000001)  # interface configured
        config_cap = struct.pack("<I", 0x00000010)  # DHCP capable
        config_ctrl = struct.pack("<I", 0x00000000)  # static
        # Interface config struct
        ip   = self._pack_ip(self.ip_address)
        gw   = self._pack_ip(self.gateway)
        sub  = self._pack_ip(self.subnet)
        dns1 = self._pack_ip("0.0.0.0")
        dns2 = self._pack_ip("0.0.0.0")
        hostname_enc = self.hostname.encode("ascii")[:64]
        hostname_data = struct.pack("<H", len(hostname_enc)) + hostname_enc
        iface_cfg = ip + gw + sub + dns1 + dns2 + hostname_data
        data = status + config_cap + config_ctrl + iface_cfg
        return CIPResponse.success(SVC_GET_ATTRIBUTES_ALL, data)

    def _get_attribute_single(self, attr_id) -> bytes:
        if attr_id == 0x04:  # Interface config
            ip  = self._pack_ip(self.ip_address)
            gw  = self._pack_ip(self.gateway)
            sub = self._pack_ip(self.subnet)
            data = ip + gw + sub + b'\x00' * 8
            return CIPResponse.success(SVC_GET_ATTRIBUTE_SINGLE, data)
        if attr_id == 0x06:  # Hostname
            enc = self.hostname.encode("ascii")
            return CIPResponse.success(SVC_GET_ATTRIBUTE_SINGLE, struct.pack("<H", len(enc)) + enc)
        return CIPResponse.error(SVC_GET_ATTRIBUTE_SINGLE, STATUS_ATTRIBUTE_NOT_SUPPORTED)
