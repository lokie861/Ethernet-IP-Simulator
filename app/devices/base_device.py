"""
Base Device – all simulated EtherNet/IP devices inherit from this.
"""
import asyncio
import logging
import time
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass, field

from app.protocol.objects.identity import IdentityObject
from app.protocol.objects.message_router import MessageRouter
from app.protocol.objects.assembly import AssemblyObject
from app.protocol.objects.connection_manager import ConnectionManager
from app.protocol.objects.tcpip_interface import TCPIPInterfaceObject
from app.protocol.explicit import ExplicitServer
from app.protocol.implicit import ImplicitServer
from app.protocol.cip import (
    CIPRequest, CIPResponse,
    SVC_GET_ATTRIBUTE_SINGLE, SVC_SET_ATTRIBUTE_SINGLE, SVC_GET_ATTRIBUTES_ALL,
    STATUS_ATTRIBUTE_NOT_SUPPORTED, STATUS_OBJECT_DOES_NOT_EXIST,
    pack_value, unpack_value,
)

log = logging.getLogger(__name__)


@dataclass
class AttributeDef:
    attr_id: int
    name: str
    dtype: str
    value: Any
    access: str = "read-write"      # read-only | write-only | read-write
    behavior: str = "static"        # static | random_walk | sine | step | script
    behavior_params: dict = field(default_factory=dict)


class DeviceObject:
    """Generic CIP object holding a set of attributes, registered on the router."""

    def __init__(self, class_id: int, instance_id: int = 1):
        self.class_id = class_id
        self.instance_id = instance_id
        self._attrs: Dict[int, AttributeDef] = {}

    def add_attribute(self, attr: AttributeDef):
        self._attrs[attr.attr_id] = attr

    def set_value(self, attr_id: int, value):
        if attr_id in self._attrs:
            self._attrs[attr_id].value = value

    def get_value(self, attr_id: int):
        if attr_id in self._attrs:
            return self._attrs[attr_id].value
        return None

    def attributes(self) -> Dict[int, AttributeDef]:
        return self._attrs

    def handle_request(self, request: CIPRequest) -> bytes:
        attr_id = request.path.attribute_id
        inst_id = request.path.instance_id

        if request.service == SVC_GET_ATTRIBUTES_ALL:
            data = b''
            for a in self._attrs.values():
                data += pack_value(a.dtype, a.value)
            return CIPResponse.success(request.service, data)

        if request.service == SVC_GET_ATTRIBUTE_SINGLE:
            if attr_id not in self._attrs:
                return CIPResponse.error(request.service, STATUS_ATTRIBUTE_NOT_SUPPORTED)
            attr = self._attrs[attr_id]
            if attr.access == "write-only":
                return CIPResponse.error(request.service, STATUS_ATTRIBUTE_NOT_SUPPORTED)
            return CIPResponse.success(request.service, pack_value(attr.dtype, attr.value))

        if request.service == SVC_SET_ATTRIBUTE_SINGLE:
            if attr_id not in self._attrs:
                return CIPResponse.error(request.service, STATUS_ATTRIBUTE_NOT_SUPPORTED)
            attr = self._attrs[attr_id]
            if attr.access == "read-only":
                return CIPResponse.error(request.service, STATUS_ATTRIBUTE_NOT_SUPPORTED)
            try:
                new_val = unpack_value(attr.dtype, request.data)
                attr.value = new_val
                return CIPResponse.success(request.service)
            except Exception:
                return CIPResponse.error(request.service, 0x09)

        return CIPResponse.error(request.service, 0x08)


class BaseDevice:
    """Base class for all simulated EtherNet/IP devices."""

    DEVICE_TYPE = 0x0000
    DEFAULT_VENDOR_ID = 0x001D

    def __init__(self, config: dict):
        self.config = config
        self.name: str = config.get("device_name", "Device")
        self.ip_address: str = config.get("ip_address", "127.0.0.1")
        self.port: int = int(config.get("port", 44818))
        self._running = False
        self._start_time: Optional[float] = None
        self._update_task: Optional[asyncio.Task] = None
        self._packet_log: list = []
        self.status_change_callback: Optional[Callable] = None
        self.fault_config: dict = {}

        # Build CIP object stack
        self.identity   = IdentityObject(config)
        self.router     = MessageRouter()
        self.assembly   = AssemblyObject()
        self.conn_mgr   = ConnectionManager()
        self.tcpip_iface = TCPIPInterfaceObject(self.ip_address)

        # Device object (class 0x64 by default; subclasses may override)
        self.device_object: Optional[DeviceObject] = None

        # Servers
        self._explicit_server: Optional[ExplicitServer] = None
        self._implicit_server: Optional[ImplicitServer] = None

        self._setup_objects()
        self._register_objects()

    def _setup_objects(self):
        """Subclasses override to add device-specific objects/attributes."""
        pass

    def _register_objects(self):
        self.router.register(0x01, self.identity)
        self.router.register(0x04, self.assembly)
        self.router.register(0x06, self.conn_mgr)
        self.router.register(0xF5, self.tcpip_iface)
        if self.device_object:
            self.router.register(self.device_object.class_id, self.device_object)

    async def start(self):
        if self._running:
            return
        self._running = True
        self._start_time = time.time()

        self._explicit_server = ExplicitServer(
            router=self.router,
            identity_obj=self.identity,
            ip=self.ip_address,
            port=self.port,
            packet_callback=self._on_packet,
            fault_config=self.fault_config,
        )
        # Store device IP for List Identity responses
        self._explicit_server._device_ip = self.ip_address

        try:
            await self._explicit_server.start()
        except OSError as e:
            log.error("Failed to bind %s:%d – %s", self.ip_address, self.port, e)
            self._running = False
            return

        self._update_task = asyncio.create_task(self._simulation_loop())
        log.info("Device '%s' started on %s:%d", self.name, self.ip_address, self.port)
        if self.status_change_callback:
            self.status_change_callback(self.name, "online")

    async def stop(self):
        if not self._running:
            return
        self._running = False
        if self._update_task:
            self._update_task.cancel()
        if self._explicit_server:
            await self._explicit_server.stop()
        log.info("Device '%s' stopped", self.name)
        if self.status_change_callback:
            self.status_change_callback(self.name, "offline")

    async def _simulation_loop(self):
        """Periodic update loop – subclasses implement _update_simulation()."""
        interval = self.config.get("update_interval_ms", 500) / 1000.0
        while self._running:
            try:
                await asyncio.sleep(interval)
                self._update_simulation()
            except asyncio.CancelledError:
                break
            except Exception as e:
                log.exception("Simulation loop error in '%s': %s", self.name, e)

    def _update_simulation(self):
        """Override in subclasses to update simulated attribute values."""
        pass

    def _on_packet(self, direction: str, addr, *args):
        entry = {
            "direction": direction,
            "addr": str(addr),
            "ts": time.time(),
        }
        self._packet_log.append(entry)
        if len(self._packet_log) > 1000:
            self._packet_log.pop(0)

    def get_status(self) -> str:
        if self.fault_config:
            return "fault"
        if not self._running:
            return "offline"
        return "online"

    def uptime(self) -> float:
        if self._start_time:
            return time.time() - self._start_time
        return 0.0

    def session_count(self) -> int:
        if self._explicit_server:
            return self._explicit_server.session_count()
        return 0

    def packet_log(self) -> list:
        return list(self._packet_log)

    def inject_fault(self, fault_type: str, **kwargs):
        self.fault_config[fault_type] = kwargs.get("value", True)
        if self.fault_config.get("disconnect"):
            log.warning("Fault injected: disconnect on '%s'", self.name)
        if self.status_change_callback:
            self.status_change_callback(self.name, "fault")

    def clear_fault(self, fault_type: str = None):
        if fault_type:
            self.fault_config.pop(fault_type, None)
        else:
            self.fault_config.clear()
        if self.status_change_callback:
            self.status_change_callback(self.name, "online" if self._running else "offline")

    def to_dict(self) -> dict:
        return dict(self.config)
