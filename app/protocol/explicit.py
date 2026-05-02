"""
EtherNet/IP Explicit Messaging Server (TCP port 44818)
Handles session management and routes CIP requests.
"""
import asyncio
import struct
import logging
import time
from typing import Dict, Optional

from app.protocol.encapsulation import (
    EncapsulationHeader, ENCAP_HEADER_SIZE,
    CMD_REGISTER_SESSION, CMD_UNREGISTER_SESSION,
    CMD_SEND_RR_DATA, CMD_SEND_UNIT_DATA,
    CMD_LIST_IDENTITY, CMD_LIST_SERVICES,
    build_register_session_response,
    build_list_services_response,
)
from app.protocol.cip import CIPRequest, extract_unconnected_data, build_cpf_unconnected
from app.protocol.objects.message_router import MessageRouter

log = logging.getLogger(__name__)

# Session handle seed
_session_counter = 1000


def _new_session_handle() -> int:
    global _session_counter
    _session_counter += 1
    return _session_counter


class ExplicitSession:
    def __init__(self, handle: int, addr):
        self.handle = handle
        self.addr = addr
        self.created_at = time.time()
        self.packets_recv = 0
        self.packets_sent = 0


class ExplicitServer:
    """Async TCP server for EtherNet/IP explicit messaging."""

    def __init__(self, router: MessageRouter, identity_obj, ip: str = "0.0.0.0", port: int = 44818,
                 packet_callback=None, fault_config: Optional[dict] = None):
        self.router = router
        self.identity_obj = identity_obj
        self.ip = ip
        self.port = port
        self.packet_callback = packet_callback
        self.fault_config = fault_config or {}
        self._sessions: Dict[int, ExplicitSession] = {}
        self._server: Optional[asyncio.AbstractServer] = None

    async def start(self):
        self._server = await asyncio.start_server(
            self._handle_client, self.ip, self.port
        )
        log.info("Explicit server listening on %s:%d", self.ip, self.port)

    async def stop(self):
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        log.info("Explicit server stopped")

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        addr = writer.get_extra_info("peername")
        session_handle = None
        log.info("New connection from %s", addr)
        try:
            while True:
                # Read header
                raw_header = await reader.readexactly(ENCAP_HEADER_SIZE)
                hdr = EncapsulationHeader.from_bytes(raw_header)

                # Read body
                body = b''
                if hdr.length > 0:
                    body = await reader.readexactly(hdr.length)

                # Simulate fault: delayed response
                delay = self.fault_config.get("delay_ms", 0)
                if delay:
                    await asyncio.sleep(delay / 1000.0)

                # Simulate timeout (no response)
                if self.fault_config.get("timeout", False):
                    continue

                response = self._process(hdr, body, addr)

                if response:
                    # Update session handle if just registered
                    if hdr.command == CMD_REGISTER_SESSION and session_handle is None:
                        # Extract session from response
                        resp_hdr = EncapsulationHeader.from_bytes(response)
                        session_handle = resp_hdr.session_handle
                        self._sessions[session_handle] = ExplicitSession(session_handle, addr)

                    writer.write(response)
                    await writer.drain()

                    if self.packet_callback:
                        self.packet_callback("TX", addr, hdr, body, response)

                if hdr.command == CMD_UNREGISTER_SESSION:
                    break

        except asyncio.IncompleteReadError:
            log.debug("Client %s disconnected", addr)
        except ConnectionResetError:
            log.debug("Connection reset by %s", addr)
        except Exception as e:
            log.exception("Error handling client %s: %s", addr, e)
        finally:
            if session_handle and session_handle in self._sessions:
                del self._sessions[session_handle]
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
            log.info("Connection closed: %s", addr)

    def _process(self, hdr: EncapsulationHeader, body: bytes, addr) -> Optional[bytes]:
        cmd = hdr.command

        if cmd == CMD_LIST_IDENTITY:
            return self.identity_obj.get_list_identity_data.__func__(
                self.identity_obj,
                getattr(self, '_device_ip', '0.0.0.0'),
                self.port
            ) if False else build_list_services_response()  # fallback

        if cmd == CMD_LIST_SERVICES:
            return build_list_services_response()

        if cmd == CMD_REGISTER_SESSION:
            session_handle = _new_session_handle()
            log.info("Register Session -> handle=0x%08X from %s", session_handle, addr)
            return build_register_session_response(session_handle)

        if cmd == CMD_UNREGISTER_SESSION:
            log.info("Unregister Session 0x%08X from %s", hdr.session_handle, addr)
            return None

        if cmd == CMD_SEND_RR_DATA:
            return self._handle_send_rr_data(hdr, body)

        if cmd == CMD_SEND_UNIT_DATA:
            return self._handle_send_rr_data(hdr, body)  # simplified

        log.warning("Unknown command 0x%04X from %s", cmd, addr)
        # Return error response
        err_hdr = EncapsulationHeader()
        err_hdr.command = cmd
        err_hdr.session_handle = hdr.session_handle
        err_hdr.status = 0x0001  # Invalid command
        err_hdr.sender_context = hdr.sender_context
        return err_hdr.to_bytes()

    def _handle_send_rr_data(self, hdr: EncapsulationHeader, body: bytes) -> bytes:
        # body: timeout(2) + CPF items
        if len(body) < 6:
            err = EncapsulationHeader()
            err.command = hdr.command
            err.session_handle = hdr.session_handle
            err.status = 0x0065
            return err.to_bytes()

        cpf_data = body[6:]  # skip interface handle(4) + timeout(2)
        cip_data = extract_unconnected_data(cpf_data)

        if cip_data is None:
            err = EncapsulationHeader()
            err.command = hdr.command
            err.session_handle = hdr.session_handle
            err.status = 0x0065
            return err.to_bytes()

        # Simulate invalid CIP data fault
        if self.fault_config.get("invalid_cip", False):
            cip_data = b'\xFF\xFF\xFF\xFF'

        request = CIPRequest.from_bytes(cip_data)
        log.debug("CIP request: %s", request)

        # Simulate CIP error response
        forced_status = self.fault_config.get("cip_error_status")
        if forced_status:
            from app.protocol.cip import CIPResponse
            cip_response = CIPResponse.error(request.service, forced_status)
        else:
            cip_response = self.router.route(request)

        cpf_response = build_cpf_unconnected(cip_response)

        # Wrap in encap header
        resp_hdr = EncapsulationHeader()
        resp_hdr.command = hdr.command
        resp_hdr.session_handle = hdr.session_handle
        resp_hdr.status = 0
        resp_hdr.sender_context = hdr.sender_context

        # Prepend interface handle(4) + timeout(2) to CPF
        payload = struct.pack("<IH", 0, 0) + cpf_response
        return resp_hdr.to_bytes(payload)

    def session_count(self) -> int:
        return len(self._sessions)
