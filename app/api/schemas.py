"""
Pydantic schemas for the REST API.
"""
from typing import Any, Optional, List
try:
    from pydantic import BaseModel
except ImportError:
    # Fallback stub if pydantic not available
    class BaseModel:
        pass


class DeviceCreate(BaseModel):
    device_name: str
    device_type: str = "custom"
    ip_address: str = "127.0.0.1"
    port: int = 44818
    vendor_id: str = "0x001D"
    product_code: str = "0x0001"
    revision: str = "1.0"
    serial_number: str = "0x00000001"
    product_name: str = "Simulated Device"


class AttributeSet(BaseModel):
    value: Any


class FaultInject(BaseModel):
    fault_type: str
    value: Any = True


class DeviceInfo(BaseModel):
    name: str
    device_type: str
    ip_address: str
    port: int
    status: str
    uptime: float
    sessions: int


class AttributeInfo(BaseModel):
    attr_id: str
    name: str
    dtype: str
    value: Any
    access: str
