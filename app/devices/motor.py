"""
Motor Drive (VFD) – CIP Device Type 0x0002 (AC Drive)
"""
import math
import random
import logging
from app.devices.base_device import BaseDevice, DeviceObject, AttributeDef

log = logging.getLogger(__name__)


class MotorDrive(BaseDevice):
    DEVICE_TYPE = 0x0002

    def _setup_objects(self):
        self.device_object = DeviceObject(class_id=0x70, instance_id=1)
        attrs = [
            AttributeDef(0x01, "Speed",      "REAL", 0.0),
            AttributeDef(0x02, "Status",     "UINT", 0),
            AttributeDef(0x03, "Current",    "REAL", 0.0),
            AttributeDef(0x04, "Voltage",    "REAL", 0.0),
            AttributeDef(0x05, "Frequency",  "REAL", 0.0),
            AttributeDef(0x06, "FaultCode",  "UINT", 0),
            AttributeDef(0x07, "SetSpeed",   "REAL", 0.0, access="read-write"),
            AttributeDef(0x08, "RunCmd",     "UINT", 0,   access="read-write"),
        ]
        for a in attrs:
            self.device_object.add_attribute(a)
        self.assembly.add_instance(0x64, 16)  # input
        self.assembly.add_instance(0xC8, 8)   # output

        self._target_speed = 0.0
        self._running_motor = False
        self._t = 0.0

    def _update_simulation(self):
        obj = self.device_object
        if not obj:
            return

        cmd = obj.get_value(0x08) or 0
        self._target_speed = float(obj.get_value(0x07) or 0.0)

        if cmd & 0x01:
            self._running_motor = True
        if cmd & 0x02:
            self._running_motor = False
            self._target_speed = 0.0

        current_speed = float(obj.get_value(0x01) or 0.0)
        if self._running_motor:
            # Ramp towards target
            diff = self._target_speed - current_speed
            step = min(abs(diff), max(5.0, abs(diff) * 0.1))
            current_speed += math.copysign(step, diff)
            status = 0x0005  # running
        else:
            # Ramp down
            current_speed = max(0.0, current_speed - 20.0)
            status = 0x0001 if current_speed > 0 else 0x0000

        # Add small noise
        current_speed += random.uniform(-0.5, 0.5)
        current_speed = max(0.0, min(1800.0, current_speed))
        freq = current_speed / 1800.0 * 60.0
        current = (current_speed / 1800.0) * 10.0 + random.uniform(-0.1, 0.1)
        voltage = 400.0 + random.uniform(-2, 2)

        obj.set_value(0x01, round(current_speed, 1))
        obj.set_value(0x02, status)
        obj.set_value(0x03, round(max(0, current), 2))
        obj.set_value(0x04, round(voltage, 1))
        obj.set_value(0x05, round(freq, 2))

    def start_motor(self, speed: float = None):
        if speed is not None and self.device_object:
            self.device_object.set_value(0x07, speed)
        if self.device_object:
            self.device_object.set_value(0x08, 0x01)
        self._running_motor = True

    def stop_motor(self):
        if self.device_object:
            self.device_object.set_value(0x08, 0x02)
        self._running_motor = False

    def reset_fault(self):
        if self.device_object:
            self.device_object.set_value(0x06, 0)
