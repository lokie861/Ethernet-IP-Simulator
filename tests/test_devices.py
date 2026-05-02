"""
Unit tests for simulated device objects.
"""
import asyncio
import pytest
from app.devices.motor import MotorDrive
from app.devices.encoder import Encoder
from app.devices.temperature_sensor import TemperatureSensor
from app.devices.digital_io import DigitalIO
from app.devices.custom_device import CustomDevice
from app.protocol.objects.identity import IdentityObject
from app.protocol.objects.assembly import AssemblyObject
from app.protocol.cip import CIPRequest, SVC_GET_ATTRIBUTES_ALL, SVC_GET_ATTRIBUTE_SINGLE


MOTOR_CFG = {
    "device_name": "TestMotor",
    "device_type": "motor",
    "ip_address":  "127.0.0.1",
    "port":        44818,
    "vendor_id":   "0x001D",
    "product_code": "0x0054",
    "revision":    "3.1",
    "serial_number": "0xDEADBEEF",
    "product_name": "Test Motor",
}


class TestIdentityObject:
    def setup_method(self):
        self.identity = IdentityObject(MOTOR_CFG)

    def test_get_attributes_all(self):
        # Build a minimal CIP request for Get_Attributes_All on Identity (0x01, instance 0x01)
        raw = bytes([SVC_GET_ATTRIBUTES_ALL, 0x02, 0x20, 0x01, 0x24, 0x01])
        req = CIPRequest.from_bytes(raw)
        resp = self.identity.handle_request(req)
        assert resp[0] == SVC_GET_ATTRIBUTES_ALL | 0x80
        assert resp[2] == 0x00  # SUCCESS

    def test_vendor_id_encoded(self):
        raw = bytes([SVC_GET_ATTRIBUTES_ALL, 0x02, 0x20, 0x01, 0x24, 0x01])
        req = CIPRequest.from_bytes(raw)
        resp = self.identity.handle_request(req)
        # First 2 bytes of data = vendor_id (little-endian)
        import struct
        vendor_id = struct.unpack_from("<H", resp, 4)[0]
        assert vendor_id == 0x001D

    def test_reset_service(self):
        from app.protocol.cip import SVC_RESET
        raw = bytes([SVC_RESET, 0x02, 0x20, 0x01, 0x24, 0x01])
        req = CIPRequest.from_bytes(raw)
        resp = self.identity.handle_request(req)
        assert resp[0] == SVC_RESET | 0x80
        assert resp[2] == 0x00

    def test_unsupported_service(self):
        raw = bytes([0xFF, 0x02, 0x20, 0x01, 0x24, 0x01])
        req = CIPRequest.from_bytes(raw)
        resp = self.identity.handle_request(req)
        assert resp[2] != 0x00  # error status


class TestAssemblyObject:
    def setup_method(self):
        self.asm = AssemblyObject()
        self.asm.add_instance(0x64, 8)
        self.asm.add_instance(0xC8, 4)

    def test_get_instance_data(self):
        data = self.asm.get_data(0x64)
        assert len(data) == 8
        assert all(b == 0 for b in data)

    def test_set_instance_data(self):
        self.asm.set_data(0x64, b'\x01\x02\x03\x04\x05\x06\x07\x08')
        data = self.asm.get_data(0x64)
        assert data[0] == 0x01
        assert data[7] == 0x08

    def test_nonexistent_instance(self):
        data = self.asm.get_data(0x99)
        assert len(data) == 0


class TestMotorDrive:
    def setup_method(self):
        self.motor = MotorDrive(MOTOR_CFG)

    def test_initial_speed_zero(self):
        speed = self.motor.device_object.get_value(0x01)
        assert speed == 0.0

    def test_start_motor(self):
        self.motor.start_motor(900.0)
        set_speed = self.motor.device_object.get_value(0x07)
        assert set_speed == 900.0

    def test_stop_motor(self):
        self.motor.start_motor(900.0)
        self.motor.stop_motor()
        cmd = self.motor.device_object.get_value(0x08)
        assert cmd & 0x02  # stop bit set

    def test_simulation_update(self):
        self.motor.start_motor(600.0)
        # Run several update cycles
        for _ in range(20):
            self.motor._update_simulation()
        speed = self.motor.device_object.get_value(0x01)
        assert speed > 0  # should have started ramping up

    def test_fault_injection(self):
        self.motor.inject_fault("disconnect")
        assert self.motor.fault_config.get("disconnect") is True
        assert self.motor.get_status() == "fault"

    def test_clear_fault(self):
        self.motor.inject_fault("disconnect")
        self.motor.clear_fault("disconnect")
        assert "disconnect" not in self.motor.fault_config


class TestEncoder:
    def setup_method(self):
        self.enc = Encoder({**MOTOR_CFG, "device_name": "TestEnc", "device_type": "encoder"})

    def test_initial_position(self):
        assert self.enc.device_object.get_value(0x01) == 0

    def test_position_increments(self):
        self.enc.device_object.set_value(0x02, 100.0)  # velocity
        for _ in range(5):
            self.enc._update_simulation()
        pos = self.enc.device_object.get_value(0x01)
        assert pos > 0


class TestTemperatureSensor:
    def setup_method(self):
        self.sensor = TemperatureSensor({**MOTOR_CFG, "device_name": "TestTemp", "device_type": "temperature"})

    def test_initial_temperature(self):
        temp = self.sensor.device_object.get_value(0x01)
        assert temp == 25.0

    def test_temperature_updates(self):
        temps = set()
        for _ in range(10):
            self.sensor._update_simulation()
            temps.add(round(self.sensor.device_object.get_value(0x01), 1))
        assert len(temps) > 1  # should vary


class TestDigitalIO:
    def setup_method(self):
        self.dio = DigitalIO({**MOTOR_CFG, "device_name": "TestDIO", "device_type": "digital_io"})

    def test_initial_state(self):
        assert self.dio.device_object.get_value(0x01) == 0
        assert self.dio.device_object.get_value(0x02) == 0

    def test_force_input_bit(self):
        self.dio.force_input_bit(3, True)
        word = self.dio.device_object.get_value(0x01)
        assert word & (1 << 3)

    def test_set_output_bit(self):
        self.dio.set_output_bit(7, True)
        word = self.dio.device_object.get_value(0x02)
        assert word & (1 << 7)


class TestCustomDevice:
    def setup_method(self):
        cfg = {
            "device_name": "TestCustom",
            "device_type": "custom",
            "ip_address": "127.0.0.1",
            "port": 44818,
            "vendor_id": "0x0001",
            "product_code": "0x0001",
            "revision": "1.0",
            "serial_number": "0x00000001",
            "product_name": "Test Custom",
            "class_id": "0x64",
            "instance_id": "0x01",
            "attributes": [
                {"id": "0x01", "name": "Value1", "type": "INT", "value": 42, "behavior": "static"},
                {"id": "0x02", "name": "Sensor", "type": "REAL", "value": 10.0,
                 "behavior": "random_walk", "behavior_params": {"min": 0, "max": 20, "step": 0.5}},
            ],
            "assembly": {
                "input":  {"instance": "0x64", "size": 4},
                "output": {"instance": "0xC8", "size": 2},
            }
        }
        self.dev = CustomDevice(cfg)

    def test_static_attr_unchanged(self):
        initial = self.dev.device_object.get_value(0x01)
        for _ in range(5):
            self.dev._update_simulation()
        assert self.dev.device_object.get_value(0x01) == initial

    def test_random_walk_attr_changes(self):
        vals = set()
        for _ in range(20):
            self.dev._update_simulation()
            vals.add(round(self.dev.device_object.get_value(0x02), 2))
        assert len(vals) > 1
