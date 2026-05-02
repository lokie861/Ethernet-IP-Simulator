from .base_device import BaseDevice, DeviceObject, AttributeDef
from .motor import MotorDrive
from .encoder import Encoder
from .temperature_sensor import TemperatureSensor
from .digital_io import DigitalIO
from .custom_device import CustomDevice

DEVICE_TYPES = {
    "motor":       MotorDrive,
    "encoder":     Encoder,
    "temperature": TemperatureSensor,
    "digital_io":  DigitalIO,
    "custom":      CustomDevice,
}

__all__ = [
    "BaseDevice", "DeviceObject", "AttributeDef",
    "MotorDrive", "Encoder", "TemperatureSensor", "DigitalIO", "CustomDevice",
    "DEVICE_TYPES",
]
