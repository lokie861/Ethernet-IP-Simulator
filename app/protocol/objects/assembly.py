"""
CIP Assembly Object (Class 0x04)
Manages Input and Output assembly instances.
"""
import struct
import logging
from app.protocol.cip import (
    CIPRequest, CIPResponse,
    SVC_GET_ATTRIBUTE_SINGLE, SVC_SET_ATTRIBUTE_SINGLE,
    SVC_GET_ATTRIBUTES_ALL,
    STATUS_ATTRIBUTE_NOT_SUPPORTED, STATUS_OBJECT_DOES_NOT_EXIST,
)

log = logging.getLogger(__name__)

ATTR_DATA = 0x03  # Assembly data attribute


class AssemblyObject:
    CLASS_ID = 0x04

    def __init__(self):
        # instance_id -> bytearray
        self._instances: dict[int, bytearray] = {}

    def add_instance(self, instance_id: int, size: int):
        self._instances[instance_id] = bytearray(size)

    def get_data(self, instance_id: int) -> bytearray:
        return self._instances.get(instance_id, bytearray())

    def set_data(self, instance_id: int, data: bytes):
        if instance_id in self._instances:
            size = len(self._instances[instance_id])
            self._instances[instance_id][:min(size, len(data))] = data[:size]

    def handle_request(self, request: CIPRequest) -> bytes:
        inst_id = request.path.instance_id
        attr_id = request.path.attribute_id

        if inst_id not in self._instances:
            return CIPResponse.error(request.service, STATUS_OBJECT_DOES_NOT_EXIST)

        if request.service == SVC_GET_ATTRIBUTE_SINGLE:
            if attr_id == ATTR_DATA:
                return CIPResponse.success(request.service, bytes(self._instances[inst_id]))
            return CIPResponse.error(request.service, STATUS_ATTRIBUTE_NOT_SUPPORTED)

        if request.service == SVC_SET_ATTRIBUTE_SINGLE:
            if attr_id == ATTR_DATA:
                self.set_data(inst_id, request.data)
                return CIPResponse.success(request.service)
            return CIPResponse.error(request.service, STATUS_ATTRIBUTE_NOT_SUPPORTED)

        if request.service == SVC_GET_ATTRIBUTES_ALL:
            return CIPResponse.success(request.service, bytes(self._instances[inst_id]))

        return CIPResponse.error(request.service, 0x08)
