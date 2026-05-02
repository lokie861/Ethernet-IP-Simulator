"""
Device Manager – lifecycle management for all simulated devices.
"""
import asyncio
import logging
import copy
from typing import Dict, Optional, Callable, List

from app.devices import DEVICE_TYPES, BaseDevice

log = logging.getLogger(__name__)


class DeviceManager:
    def __init__(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop
        self._devices: Dict[str, BaseDevice] = {}
        self.on_status_change: Optional[Callable] = None  # (name, status)

    def _make_device(self, config: dict) -> Optional[BaseDevice]:
        dtype = config.get("device_type", "custom").lower()
        cls = DEVICE_TYPES.get(dtype, DEVICE_TYPES["custom"])
        device = cls(config)
        device.status_change_callback = self._status_changed
        return device

    def add_device(self, config: dict) -> BaseDevice:
        name = config.get("device_name", "Device")
        if name in self._devices:
            raise ValueError(f"Device '{name}' already exists")
        device = self._make_device(config)
        self._devices[name] = device
        log.info("Added device '%s' (%s)", name, config.get("device_type"))
        return device

    def remove_device(self, name: str):
        device = self._devices.get(name)
        if device:
            if device._running:
                asyncio.run_coroutine_threadsafe(device.stop(), self._loop)
            del self._devices[name]
            log.info("Removed device '%s'", name)

    def duplicate_device(self, name: str, new_name: str, new_ip: str) -> BaseDevice:
        device = self._devices.get(name)
        if not device:
            raise ValueError(f"Device '{name}' not found")
        new_cfg = copy.deepcopy(device.config)
        new_cfg["device_name"] = new_name
        new_cfg["ip_address"] = new_ip
        return self.add_device(new_cfg)

    def get_device(self, name: str) -> Optional[BaseDevice]:
        return self._devices.get(name)

    def all_devices(self) -> List[BaseDevice]:
        return list(self._devices.values())

    def start_device(self, name: str):
        device = self._devices.get(name)
        if device:
            asyncio.run_coroutine_threadsafe(device.start(), self._loop)

    def stop_device(self, name: str):
        device = self._devices.get(name)
        if device:
            asyncio.run_coroutine_threadsafe(device.stop(), self._loop)

    def start_all(self):
        for d in self._devices.values():
            if not d._running:
                asyncio.run_coroutine_threadsafe(d.start(), self._loop)

    def stop_all(self):
        for d in self._devices.values():
            if d._running:
                asyncio.run_coroutine_threadsafe(d.stop(), self._loop)

    def _status_changed(self, name: str, status: str):
        if self.on_status_change:
            self.on_status_change(name, status)
