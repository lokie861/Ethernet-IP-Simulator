"""
CIP (Common Industrial Protocol) Message Parsing and Building
"""
import struct
import logging
from typing import Optional, Tuple, Dict, Any

log = logging.getLogger(__name__)

# CIP Service Codes
SVC_GET_ATTRIBUTES_ALL   = 0x01
SVC_SET_ATTRIBUTES_ALL   = 0x02
SVC_RESET                = 0x05
SVC_GET_ATTRIBUTE_SINGLE = 0x0E
SVC_SET_ATTRIBUTE_SINGLE = 0x10
SVC_MULTIPLE_SERVICE     = 0x4B
SVC_FORWARD_OPEN         = 0x54  # Large Forward Open
SVC_FORWARD_OPEN_STD     = 0x4C  # Standard Forward Open
SVC_FORWARD_CLOSE        = 0x4E
SVC_UNCONNECTED_SEND     = 0x52

SERVICE_NAMES = {
    SVC_GET_ATTRIBUTES_ALL:   "Get_Attributes_All",
    SVC_SET_ATTRIBUTES_ALL:   "Set_Attributes_All",
    SVC_RESET:                "Reset",
    SVC_GET_ATTRIBUTE_SINGLE: "Get_Attribute_Single",
    SVC_SET_ATTRIBUTE_SINGLE: "Set_Attribute_Single",
    SVC_MULTIPLE_SERVICE:     "Multiple_Service_Packet",
    SVC_FORWARD_OPEN:         "Large_Forward_Open",
    SVC_FORWARD_OPEN_STD:     "Forward_Open",
    SVC_FORWARD_CLOSE:        "Forward_Close",
    SVC_UNCONNECTED_SEND:     "Unconnected_Send",
}

# CIP General Status Codes
STATUS_SUCCESS                  = 0x00
STATUS_SERVICE_NOT_SUPPORTED    = 0x08
STATUS_INVALID_ATTRIBUTE_VALUE  = 0x09
STATUS_ATTRIBUTE_NOT_SUPPORTED  = 0x14
STATUS_OBJECT_DOES_NOT_EXIST    = 0x16
STATUS_INVALID_PARAMETER        = 0x20

STATUS_NAMES = {
    STATUS_SUCCESS:                 "Success",
    STATUS_SERVICE_NOT_SUPPORTED:   "Service Not Supported",
    STATUS_INVALID_ATTRIBUTE_VALUE: "Invalid Attribute Value",
    STATUS_ATTRIBUTE_NOT_SUPPORTED: "Attribute Not Supported",
    STATUS_OBJECT_DOES_NOT_EXIST:   "Object Does Not Exist",
    STATUS_INVALID_PARAMETER:       "Invalid Parameter",
}

# CIP Data Types
DTYPE_BOOL   = 0xC1
DTYPE_SINT   = 0xC2
DTYPE_INT    = 0xC3
DTYPE_DINT   = 0xC4
DTYPE_LINT   = 0xC5
DTYPE_USINT  = 0xC6
DTYPE_UINT   = 0xC7
DTYPE_UDINT  = 0xC8
DTYPE_REAL   = 0xCA
DTYPE_STRING = 0xD0
DTYPE_BYTE   = 0xD1
DTYPE_WORD   = 0xD2
DTYPE_DWORD  = 0xD3

DTYPE_PACK = {
    "BOOL":  ("<B", 1),
    "SINT":  ("<b", 1),
    "INT":   ("<h", 2),
    "DINT":  ("<i", 4),
    "LINT":  ("<q", 8),
    "USINT": ("<B", 1),
    "UINT":  ("<H", 2),
    "UDINT": ("<I", 4),
    "REAL":  ("<f", 4),
    "BYTE":  ("<B", 1),
    "WORD":  ("<H", 2),
    "DWORD": ("<I", 4),
}


def pack_value(dtype: str, value) -> bytes:
    """Pack a value into bytes using its CIP data type."""
    if dtype == "STRING":
        encoded = str(value).encode("ascii")[:82]
        return struct.pack("<H", len(encoded)) + encoded
    if dtype in DTYPE_PACK:
        fmt, _ = DTYPE_PACK[dtype]
        return struct.pack(fmt, int(value) if dtype != "REAL" else float(value))
    return b''


def unpack_value(dtype: str, data: bytes, offset: int = 0):
    """Unpack a value from bytes using its CIP data type."""
    if dtype == "STRING":
        length = struct.unpack_from("<H", data, offset)[0]
        return data[offset + 2: offset + 2 + length].decode("ascii", errors="replace")
    if dtype in DTYPE_PACK:
        fmt, size = DTYPE_PACK[dtype]
        return struct.unpack_from(fmt, data, offset)[0]
    return None


class CIPPath:
    """Decoded EPATH (CIP logical path)."""
    def __init__(self, class_id: int = 0, instance_id: int = 0, attribute_id: Optional[int] = None):
        self.class_id = class_id
        self.instance_id = instance_id
        self.attribute_id = attribute_id

    @classmethod
    def from_bytes(cls, data: bytes, offset: int = 0) -> Tuple['CIPPath', int]:
        path = cls()
        path_words = data[offset]
        path_size = path_words * 2
        offset += 1
        end = offset + path_size
        consumed = 1 + path_size

        i = offset
        while i < end:
            seg_type = data[i]
            seg_class = (seg_type >> 5) & 0x07
            seg_format = seg_type & 0x1F

            if seg_class == 0x01:  # Logical segment
                logical_type = (seg_type >> 2) & 0x07
                logical_format = seg_type & 0x03
                i += 1
                if logical_format == 0x00:  # 8-bit
                    val = data[i]; i += 1
                elif logical_format == 0x01:  # 16-bit
                    i += 1  # pad
                    val = struct.unpack_from("<H", data, i)[0]; i += 2
                else:
                    val = 0; i += 1
                if logical_type == 0x00:
                    path.class_id = val
                elif logical_type == 0x01:
                    path.instance_id = val
                elif logical_type == 0x02:
                    path.attribute_id = val
            else:
                i += 1  # skip unknown segments

        return path, consumed

    def __repr__(self):
        attr = f" attr=0x{self.attribute_id:02X}" if self.attribute_id is not None else ""
        return f"<CIPPath class=0x{self.class_id:02X} inst=0x{self.instance_id:02X}{attr}>"


class CIPRequest:
    """Parsed CIP request message."""
    def __init__(self):
        self.service: int = 0
        self.path: CIPPath = CIPPath()
        self.data: bytes = b''

    @classmethod
    def from_bytes(cls, data: bytes) -> 'CIPRequest':
        req = cls()
        if len(data) < 2:
            return req
        req.service = data[0]
        path, consumed = CIPPath.from_bytes(data, 1)
        req.path = path
        req.data = data[1 + consumed:]
        return req

    def service_name(self) -> str:
        return SERVICE_NAMES.get(self.service, f"Unknown(0x{self.service:02X})")

    def __repr__(self):
        return f"<CIPReq svc={self.service_name()} {self.path}>"


class CIPResponse:
    """CIP response builder."""

    @staticmethod
    def success(service: int, data: bytes = b'') -> bytes:
        """Build a successful CIP response."""
        return bytes([service | 0x80, 0x00, STATUS_SUCCESS, 0x00]) + data

    @staticmethod
    def error(service: int, status: int, ext_status: bytes = b'') -> bytes:
        """Build an error CIP response."""
        add_status_size = len(ext_status) // 2
        return bytes([service | 0x80, 0x00, status, add_status_size]) + ext_status


def extract_unconnected_data(cpf_data: bytes) -> Optional[bytes]:
    """
    Extract CIP request data from a Common Packet Format (CPF) buffer.
    Returns the raw CIP service data portion.
    """
    try:
        # CPF: item_count (UINT), then items
        if len(cpf_data) < 2:
            return None
        item_count = struct.unpack_from("<H", cpf_data, 0)[0]
        offset = 2

        cip_data = None
        for _ in range(item_count):
            if offset + 4 > len(cpf_data):
                break
            item_type = struct.unpack_from("<H", cpf_data, offset)[0]
            item_len  = struct.unpack_from("<H", cpf_data, offset + 2)[0]
            offset += 4
            item_data = cpf_data[offset: offset + item_len]
            offset += item_len
            if item_type == 0x00B2:  # Unconnected data item
                cip_data = item_data
        return cip_data
    except Exception as e:
        log.debug("Error extracting unconnected data: %s", e)
        return None


def build_cpf_unconnected(cip_response: bytes) -> bytes:
    """Wrap a CIP response in a Common Packet Format (CPF) unconnected reply."""
    # Null address item (type=0, len=0) + Unconnected data item (type=0x00B2)
    null_item = struct.pack("<HH", 0x0000, 0x0000)
    data_item = struct.pack("<HH", 0x00B2, len(cip_response)) + cip_response
    return struct.pack("<H", 2) + null_item + data_item
