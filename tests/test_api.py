"""
Unit tests for the REST API layer (no server started – uses FastAPI TestClient).
"""
import pytest

try:
    from fastapi.testclient import TestClient
    from app.api.rest_api import create_app
    from app.core.device_manager import DeviceManager
    from app.core.config_manager import ConfigManager
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

import asyncio


@pytest.fixture
def client():
    if not FASTAPI_AVAILABLE:
        pytest.skip("FastAPI not installed")
    loop = asyncio.new_event_loop()
    dm = DeviceManager(loop)
    cm = ConfigManager()
    app = create_app(dm, cm)
    return TestClient(app), dm


class TestDeviceEndpoints:
    def test_list_devices_empty(self, client):
        tc, dm = client
        resp = tc.get("/devices")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_add_device(self, client):
        tc, dm = client
        payload = {
            "device_name": "API_Motor",
            "device_type": "motor",
            "ip_address": "127.0.0.1",
            "port": 44820,
            "vendor_id": "0x001D",
            "product_code": "0x0054",
            "revision": "1.0",
            "serial_number": "0x00000001",
            "product_name": "API Test Motor",
        }
        resp = tc.post("/devices", json=payload)
        assert resp.status_code == 201
        assert "API_Motor" in resp.json()["message"]

    def test_add_duplicate_device(self, client):
        tc, dm = client
        payload = {
            "device_name": "DupDevice",
            "device_type": "motor",
            "ip_address": "127.0.0.1",
            "port": 44821,
            "vendor_id": "0x001D",
            "product_code": "0x0001",
            "revision": "1.0",
            "serial_number": "0x00000002",
            "product_name": "Dup Device",
        }
        tc.post("/devices", json=payload)
        resp = tc.post("/devices", json=payload)
        assert resp.status_code == 409

    def test_get_attributes(self, client):
        tc, dm = client
        payload = {
            "device_name": "AttrDevice",
            "device_type": "motor",
            "ip_address": "127.0.0.1",
            "port": 44822,
            "vendor_id": "0x001D",
            "product_code": "0x0001",
            "revision": "1.0",
            "serial_number": "0x00000003",
            "product_name": "Attr Device",
        }
        tc.post("/devices", json=payload)
        resp = tc.get("/devices/AttrDevice/attributes")
        assert resp.status_code == 200
        attrs = resp.json()
        assert len(attrs) > 0
        assert any(a["name"] == "Speed" for a in attrs)

    def test_set_attribute(self, client):
        tc, dm = client
        payload = {
            "device_name": "SetAttrDevice",
            "device_type": "motor",
            "ip_address": "127.0.0.1",
            "port": 44823,
            "vendor_id": "0x001D",
            "product_code": "0x0001",
            "revision": "1.0",
            "serial_number": "0x00000004",
            "product_name": "SetAttr Device",
        }
        tc.post("/devices", json=payload)
        resp = tc.put("/devices/SetAttrDevice/attributes/0x07", json={"value": 1200.0})
        assert resp.status_code == 200
        device = dm.get_device("SetAttrDevice")
        assert device.device_object.get_value(0x07) == 1200.0

    def test_delete_device(self, client):
        tc, dm = client
        payload = {
            "device_name": "DeleteMe",
            "device_type": "custom",
            "ip_address": "127.0.0.1",
            "port": 44824,
            "vendor_id": "0x0001",
            "product_code": "0x0001",
            "revision": "1.0",
            "serial_number": "0x00000005",
            "product_name": "Delete Me",
        }
        tc.post("/devices", json=payload)
        resp = tc.delete("/devices/DeleteMe")
        assert resp.status_code == 200
        resp2 = tc.delete("/devices/DeleteMe")
        assert resp2.status_code == 404

    def test_inject_fault(self, client):
        tc, dm = client
        payload = {
            "device_name": "FaultDevice",
            "device_type": "motor",
            "ip_address": "127.0.0.1",
            "port": 44825,
            "vendor_id": "0x001D",
            "product_code": "0x0001",
            "revision": "1.0",
            "serial_number": "0x00000006",
            "product_name": "Fault Device",
        }
        tc.post("/devices", json=payload)
        resp = tc.post("/devices/FaultDevice/fault",
                       json={"fault_type": "disconnect", "value": True})
        assert resp.status_code == 200
        device = dm.get_device("FaultDevice")
        assert device.fault_config.get("disconnect") is True

    def test_network_interfaces(self, client):
        tc, _ = client
        resp = tc.get("/network/interfaces")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)
