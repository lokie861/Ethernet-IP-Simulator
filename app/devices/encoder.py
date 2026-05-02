"""
Encoder – CIP Device Type 0x0022
"""
import random
import logging
from app.devices.base_device import BaseDevice, DeviceObject, AttributeDef

log = logging.getLogger(__name__)


class Encoder(BaseDevice):
    DEVICE_TYPE = 0x0022

    def _setup_objects(self):
        self.device_object = DeviceObject(class_id=0x71, instance_id=1)
        attrs = [
            AttributeDef(0x01, "Position",   "DINT",  0),
            AttributeDef(0x02, "Velocity",   "REAL",  0.0),
            AttributeDef(0x03, "Resolution", "UDINT", 1024),
            AttributeDef(0x04, "Status",     "UINT",  0),
            AttributeDef(0x05, "Direction",  "UINT",  1,  access="read-write"),
        ]
        for a in attrs:
            self.device_object.add_attribute(a)
        self.assembly.add_instance(0x64, 8)
        self.assembly.add_instance(0xC8, 4)
        self._pos = 0

    def _update_simulation(self):
        obj = self.device_object
        if not obj:
            return
        vel = float(obj.get_value(0x02) or 100.0)
        direction = int(obj.get_value(0x05) or 1)
        res = int(obj.get_value(0x03) or 1024)
        delta = int(vel / 10.0 * direction)
        self._pos = (self._pos + delta) % (res * 1000)
        obj.set_value(0x01, self._pos)
        obj.set_value(0x02, vel + random.uniform(-1, 1))
