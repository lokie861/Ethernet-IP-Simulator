"""
CIP Message Router Object (Class 0x02)
Routes CIP requests to the correct object handler.
"""
import struct
import logging
from app.protocol.cip import (
    CIPRequest, CIPResponse,
    STATUS_OBJECT_DOES_NOT_EXIST, STATUS_SERVICE_NOT_SUPPORTED,
    SVC_MULTIPLE_SERVICE,
)

log = logging.getLogger(__name__)


class MessageRouter:
    CLASS_ID = 0x02

    def __init__(self):
        # Map class_id -> handler object
        self._handlers = {}

    def register(self, class_id: int, handler):
        self._handlers[class_id] = handler
        log.debug("Registered handler for class 0x%02X: %s", class_id, type(handler).__name__)

    def route(self, request: CIPRequest) -> bytes:
        if request.service == SVC_MULTIPLE_SERVICE:
            return self._handle_multiple_service(request.data)

        class_id = request.path.class_id
        handler = self._handlers.get(class_id)
        if handler is None:
            log.warning("No handler for class 0x%02X", class_id)
            return CIPResponse.error(request.service, STATUS_OBJECT_DOES_NOT_EXIST)
        try:
            return handler.handle_request(request)
        except Exception as e:
            log.exception("Handler error for class 0x%02X: %s", class_id, e)
            return CIPResponse.error(request.service, 0x08)

    def _handle_multiple_service(self, data: bytes) -> bytes:
        """Handle Multiple Service Packet (service 0x4B)."""
        if len(data) < 2:
            return CIPResponse.error(SVC_MULTIPLE_SERVICE, 0x20)

        svc_count = struct.unpack_from("<H", data, 0)[0]
        if svc_count == 0:
            return CIPResponse.success(SVC_MULTIPLE_SERVICE, struct.pack("<H", 0))

        offsets = []
        for i in range(svc_count):
            off = struct.unpack_from("<H", data, 2 + i * 2)[0]
            offsets.append(off)

        responses = []
        for idx, start in enumerate(offsets):
            end = offsets[idx + 1] if idx + 1 < len(offsets) else len(data)
            sub_data = data[start:end]
            sub_req = CIPRequest.from_bytes(sub_data)
            sub_resp = self.route(sub_req)
            responses.append(sub_resp)

        # Build response: count + offsets + responses
        resp_count = len(responses)
        base = 2 + resp_count * 2
        resp_offsets = []
        running = base
        for r in responses:
            resp_offsets.append(running)
            running += len(r)

        packed = struct.pack("<H", resp_count)
        for o in resp_offsets:
            packed += struct.pack("<H", o)
        for r in responses:
            packed += r

        return CIPResponse.success(SVC_MULTIPLE_SERVICE, packed)
