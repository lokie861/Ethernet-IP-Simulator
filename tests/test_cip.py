"""
Unit tests for EtherNet/IP encapsulation and CIP protocol.
"""
import struct
import pytest
from app.protocol.encapsulation import (
    EncapsulationHeader, ENCAP_HEADER_SIZE,
    CMD_REGISTER_SESSION, CMD_LIST_SERVICES,
    build_register_session_response, build_list_services_response,
)
from app.protocol.cip import (
    CIPRequest, CIPResponse, CIPPath,
    SVC_GET_ATTRIBUTE_SINGLE, SVC_GET_ATTRIBUTES_ALL,
    STATUS_SUCCESS, STATUS_ATTRIBUTE_NOT_SUPPORTED,
    pack_value, unpack_value,
)


class TestEncapsulationHeader:
    def test_register_session_response(self):
        raw = build_register_session_response(0xABCD1234)
        assert len(raw) >= ENCAP_HEADER_SIZE
        hdr = EncapsulationHeader.from_bytes(raw)
        assert hdr.command == CMD_REGISTER_SESSION
        assert hdr.session_handle == 0xABCD1234
        assert hdr.status == 0

    def test_list_services_response(self):
        raw = build_list_services_response()
        assert len(raw) >= ENCAP_HEADER_SIZE
        hdr = EncapsulationHeader.from_bytes(raw)
        assert hdr.command == CMD_LIST_SERVICES

    def test_header_roundtrip(self):
        hdr = EncapsulationHeader()
        hdr.command = 0x006F
        hdr.session_handle = 0x0000BEEF
        hdr.status = 0
        hdr.sender_context = b'\x01\x02\x03\x04\x05\x06\x07\x08'
        data = b'\xAA\xBB\xCC\xDD'
        raw = hdr.to_bytes(data)
        parsed = EncapsulationHeader.from_bytes(raw)
        assert parsed.command == 0x006F
        assert parsed.session_handle == 0x0000BEEF
        assert parsed.length == 4

    def test_short_buffer_raises(self):
        with pytest.raises(ValueError):
            EncapsulationHeader.from_bytes(b'\x00' * 10)


class TestCIPPath:
    def _make_path(self, class_id: int, instance_id: int, attr_id: int = None) -> bytes:
        """Build a simple EPATH with 8-bit segments."""
        segments = []
        segments += [0x20, class_id]     # logical class 8-bit
        segments += [0x24, instance_id]  # logical instance 8-bit
        if attr_id is not None:
            segments += [0x30, attr_id]  # logical attribute 8-bit
        path_words = len(segments) // 2
        return bytes([path_words] + segments)

    def test_class_instance(self):
        raw = self._make_path(0x01, 0x01)
        path, consumed = CIPPath.from_bytes(raw, 0)
        assert path.class_id == 0x01
        assert path.instance_id == 0x01
        assert path.attribute_id is None

    def test_class_instance_attribute(self):
        raw = self._make_path(0x70, 0x01, 0x03)
        path, _ = CIPPath.from_bytes(raw, 0)
        assert path.class_id == 0x70
        assert path.instance_id == 0x01
        assert path.attribute_id == 0x03


class TestCIPResponse:
    def test_success_no_data(self):
        raw = CIPResponse.success(SVC_GET_ATTRIBUTE_SINGLE)
        assert raw[0] == SVC_GET_ATTRIBUTE_SINGLE | 0x80
        assert raw[2] == STATUS_SUCCESS

    def test_success_with_data(self):
        payload = b'\x01\x02\x03\x04'
        raw = CIPResponse.success(SVC_GET_ATTRIBUTES_ALL, payload)
        assert raw[0] == SVC_GET_ATTRIBUTES_ALL | 0x80
        assert raw[4:] == payload

    def test_error_response(self):
        raw = CIPResponse.error(SVC_GET_ATTRIBUTE_SINGLE, STATUS_ATTRIBUTE_NOT_SUPPORTED)
        assert raw[0] == SVC_GET_ATTRIBUTE_SINGLE | 0x80
        assert raw[2] == STATUS_ATTRIBUTE_NOT_SUPPORTED


class TestDataTypes:
    def test_pack_unpack_uint(self):
        packed = pack_value("UINT", 1234)
        assert len(packed) == 2
        assert unpack_value("UINT", packed) == 1234

    def test_pack_unpack_real(self):
        packed = pack_value("REAL", 3.14)
        result = unpack_value("REAL", packed)
        assert abs(result - 3.14) < 0.001

    def test_pack_unpack_dint(self):
        packed = pack_value("DINT", -100000)
        assert unpack_value("DINT", packed) == -100000

    def test_pack_unpack_bool(self):
        packed = pack_value("BOOL", 1)
        assert unpack_value("BOOL", packed) == 1

    def test_pack_string(self):
        packed = pack_value("STRING", "hello")
        assert len(packed) == 2 + 5
        assert unpack_value("STRING", packed) == "hello"
