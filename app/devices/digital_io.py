"""
Digital I/O Module – CIP Device Type 0x0007
"""
import random
import logging
from app.devices.base_device import BaseDevice, DeviceObject, AttributeDef

log = logging.getLogger(__name__)


class DigitalIO(BaseDevice):
    DEVICE_TYPE = 0x0007

    def _setup_objects(self):
        self.device_object = DeviceObject(class_id=0x73, instance_id=1)
        attrs = [
            AttributeDef(0x01, "InputWord",   "WORD", 0x0000),
            AttributeDef(0x02, "OutputWord",  "WORD", 0x0000, access="read-write"),
            AttributeDef(0x03, "InputCount",  "UINT", 16,     access="read-only"),
            AttributeDef(0x04, "OutputCount", "UINT", 16,     access="read-only"),
        ]
        for a in attrs:
            self.device_object.add_attribute(a)
        self.assembly.add_instance(0x64, 4)
        self.assembly.add_instance(0xC8, 2)

    def _update_simulation(self):
        obj = self.device_object
        if not obj:
            return
        # Simulate random input bit changes (low probability)
        current = int(obj.get_value(0x01) or 0)
        for bit in range(16):
            if random.random() < 0.01:
                current ^= (1 << bit)
        obj.set_value(0x01, current & 0xFFFF)

    def set_output_bit(self, bit: int, value: bool):
        obj = self.device_object
        if obj:
            current = int(obj.get_value(0x02) or 0)
            if value:
                current |= (1 << bit)
            else:
                current &= ~(1 << bit)
            obj.set_value(0x02, current & 0xFFFF)

    def force_input_bit(self, bit: int, value: bool):
        obj = self.device_object
        if obj:
            current = int(obj.get_value(0x01) or 0)
            if value:
                current |= (1 << bit)
            else:
                current &= ~(1 << bit)
            obj.set_value(0x01, current & 0xFFFF)
