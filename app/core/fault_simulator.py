"""
Fault Simulator – inject and manage faults on devices.
"""
import logging
import asyncio
from typing import Optional

log = logging.getLogger(__name__)

FAULT_TYPES = [
    "disconnect",
    "delay_ms",
    "invalid_cip",
    "cip_error_status",
    "timeout",
]


class FaultSimulator:
    def __init__(self, device_manager):
        self.dm = device_manager

    def inject(self, device_name: str, fault_type: str, value=True):
        device = self.dm.get_device(device_name)
        if not device:
            log.warning("FaultSim: device '%s' not found", device_name)
            return
        device.fault_config[fault_type] = value
        log.info("Injected fault '%s'=%s on '%s'", fault_type, value, device_name)

    def clear(self, device_name: str, fault_type: Optional[str] = None):
        device = self.dm.get_device(device_name)
        if not device:
            return
        if fault_type:
            device.fault_config.pop(fault_type, None)
        else:
            device.fault_config.clear()
        log.info("Cleared fault(s) on '%s'", device_name)

    def clear_all(self):
        for d in self.dm.all_devices():
            d.fault_config.clear()

    def get_faults(self, device_name: str) -> dict:
        device = self.dm.get_device(device_name)
        return dict(device.fault_config) if device else {}
