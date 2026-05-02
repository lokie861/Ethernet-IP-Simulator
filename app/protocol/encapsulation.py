"""
EtherNet/IP Encapsulation Layer
Handles the 24-byte EtherNet/IP encapsulation header for all TCP commands.
"""
import struct
import logging

log = logging.getLogger(__name__)

# EtherNet/IP Command Codes
CMD_LIST_SERVICES      = 0x0004
CMD_LIST_IDENTITY      = 0x0063
CMD_LIST_INTERFACES    = 0x0064
CMD_REGISTER_SESSION   = 0x0065
CMD_UNREGISTER_SESSION = 0x0066
CMD_SEND_RR_DATA       = 0x006F
CMD_SEND_UNIT_DATA     = 0x0070

ENCAP_HEADER_SIZE = 24

COMMAND_NAMES = {
    CMD_LIST_SERVICES:      "List Services",
    CMD_LIST_IDENTITY:      "List Identity",
    CMD_LIST_INTERFACES:    "List Interfaces",
    CMD_REGISTER_SESSION:   "Register Session",
    CMD_UNREGISTER_SESSION: "Unregister Session",
    CMD_SEND_RR_DATA:       "SendRRData",
    CMD_SEND_UNIT_DATA:     "SendUnitData",
}


class EncapsulationHeader:
    """Parsed EtherNet/IP encapsulation header (24 bytes total).

    Offset  Size  Field
    ------  ----  -----
      0      2    Command
      2      2    Length
      4      4    Session Handle
      8      4    Status
     12      8    Sender Context
     20      4    Options
    """
    FORMAT = "<HHIi8sI"   # 2+2+4+4+8+4 = 24 bytes

    def __init__(self):
        self.command = 0
        self.length = 0
        self.session_handle = 0
        self.status = 0
        self.sender_context = b'\x00' * 8
        self.options = 0
        self.data = b''

    @classmethod
    def from_bytes(cls, raw: bytes):
        if len(raw) < ENCAP_HEADER_SIZE:
            raise ValueError(f"Buffer too short: {len(raw)} < {ENCAP_HEADER_SIZE}")
        hdr = cls()
        (
            hdr.command,
            hdr.length,
            hdr.session_handle,
            hdr.status,
            hdr.sender_context,
            hdr.options,
        ) = struct.unpack_from(cls.FORMAT, raw, 0)
        hdr.data = raw[ENCAP_HEADER_SIZE: ENCAP_HEADER_SIZE + hdr.length]
        return hdr

    def to_bytes(self, data: bytes = b'') -> bytes:
        self.length = len(data)
        header = struct.pack(
            self.FORMAT,
            self.command,
            self.length,
            self.session_handle,
            self.status,
            self.sender_context,
            self.options,
        )
        return header + data

    def command_name(self) -> str:
        return COMMAND_NAMES.get(self.command, f"Unknown(0x{self.command:04X})")

    def __repr__(self):
        return (
            f"<EncapHdr cmd={self.command_name()} "
            f"session=0x{self.session_handle:08X} "
            f"len={self.length}>"
        )


def build_register_session_response(session_handle: int) -> bytes:
    """Build a Register Session response."""
    # Protocol version 1, options 0
    data = struct.pack("<HH", 1, 0)
    hdr = EncapsulationHeader()
    hdr.command = CMD_REGISTER_SESSION
    hdr.session_handle = session_handle
    hdr.status = 0
    hdr.sender_context = b'\x00' * 8
    hdr.options = 0
    return hdr.to_bytes(data)


def build_list_identity_response(identity_data: bytes) -> bytes:
    """Build a List Identity response with one item."""
    # Item count = 1, item type = 0x000C (List Identity item)
    item_type = 0x000C
    item_len = len(identity_data)
    items = struct.pack("<HH", item_type, item_len) + identity_data
    response = struct.pack("<H", 1) + items  # count=1

    hdr = EncapsulationHeader()
    hdr.command = CMD_LIST_IDENTITY
    hdr.session_handle = 0
    hdr.status = 0
    hdr.sender_context = b'\x00' * 8
    return hdr.to_bytes(response)


def build_list_services_response() -> bytes:
    """Build a List Services response advertising Communications service."""
    # Communications service capability
    service_name = b'Communications\x00\x00'  # 16 bytes
    capabilities = 0x0100  # Supports CIP encapsulation over TCP
    item_data = struct.pack("<HH", 1, capabilities) + service_name
    item = struct.pack("<HH", 0x0100, len(item_data)) + item_data
    response = struct.pack("<H", 1) + item

    hdr = EncapsulationHeader()
    hdr.command = CMD_LIST_SERVICES
    hdr.status = 0
    hdr.sender_context = b'\x00' * 8
    return hdr.to_bytes(response)
