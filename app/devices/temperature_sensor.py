"""
Temperature Sensor – CIP Device Type 0x002B
"""
import math
import random
import logging
from app.devices.base_device import BaseDevice, DeviceObject, AttributeDef

log = logging.getLogger(__name__)


class TemperatureSensor(BaseDevice):
    DEVICE_TYPE = 0x002B

    def _setup_objects(self):
        self.device_object = DeviceObject(class_id=0x72, instance_id=1)
        attrs = [
            AttributeDef(0x01, "Temperature",   "REAL",  25.0),
            AttributeDef(0x02, "Status",        "UINT",  0),
            AttributeDef(0x03, "HighSetpoint",  "REAL",  80.0,  access="read-write"),
            AttributeDef(0x04, "LowSetpoint",   "REAL",  -10.0, access="read-write"),
            AttributeDef(0x05, "Unit",          "USINT", 0,     access="read-write"),  # 0=C 1=F
        ]
        for a in attrs:
            self.device_object.add_attribute(a)
        self.assembly.add_instance(0x64, 6)
        self.assembly.add_instance(0xC8, 2)
        self._t = 0.0
        self._base_temp = 25.0

    def _update_simulation(self):
        obj = self.device_object
        if not obj:
            return
        self._t += 0.05
        # Drift + sine wave noise
        temp = self._base_temp + 5 * math.sin(self._t * 0.3) + random.uniform(-0.2, 0.2)
        high = float(obj.get_value(0x03) or 80.0)
        low  = float(obj.get_value(0x04) or -10.0)
        unit = int(obj.get_value(0x05) or 0)

        display_temp = temp if unit == 0 else temp * 9/5 + 32

        status = 0
        if temp >= high:
            status = 1  # High
        elif temp <= low:
            status = 2  # Low

        obj.set_value(0x01, round(display_temp, 2))
        obj.set_value(0x02, status)
