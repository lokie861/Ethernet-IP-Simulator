"""
REST API – FastAPI server running in a background thread.
Default port: 8080. Swagger UI at /docs.
"""
import threading
import logging
from typing import Optional

log = logging.getLogger(__name__)

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    log.warning("FastAPI/uvicorn not installed – REST API disabled")

if FASTAPI_AVAILABLE:
    from app.api.schemas import DeviceCreate, AttributeSet, FaultInject


def create_app(device_manager, config_manager):
    if not FASTAPI_AVAILABLE:
        return None

    app = FastAPI(
        title="EtherNet/IP Simulator API",
        description="REST API for controlling simulated EtherNet/IP devices",
        version="1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    dm = device_manager
    cm = config_manager

    @app.get("/devices")
    def list_devices():
        return [
            {
                "name": d.name,
                "device_type": d.config.get("device_type", "custom"),
                "ip_address": d.ip_address,
                "port": d.port,
                "status": d.get_status(),
                "uptime": round(d.uptime(), 1),
                "sessions": d.session_count(),
            }
            for d in dm.all_devices()
        ]

    @app.post("/devices", status_code=201)
    def add_device(body: DeviceCreate):
        try:
            cfg = body.dict()
            device = dm.add_device(cfg)
            cm.save_device(cfg)
            return {"message": f"Device '{device.name}' created"}
        except ValueError as e:
            raise HTTPException(status_code=409, detail=str(e))

    @app.delete("/devices/{name}")
    def delete_device(name: str):
        if not dm.get_device(name):
            raise HTTPException(status_code=404, detail="Device not found")
        dm.remove_device(name)
        cm.delete_device(name)
        return {"message": f"Device '{name}' deleted"}

    @app.get("/devices/{name}/attributes")
    def get_attributes(name: str):
        device = dm.get_device(name)
        if not device:
            raise HTTPException(status_code=404, detail="Device not found")
        obj = device.device_object
        if not obj:
            return []
        return [
            {
                "attr_id": f"0x{aid:02X}",
                "name": a.name,
                "dtype": a.dtype,
                "value": a.value,
                "access": a.access,
            }
            for aid, a in obj.attributes().items()
        ]

    @app.put("/devices/{name}/attributes/{attr_id}")
    def set_attribute(name: str, attr_id: str, body: AttributeSet):
        device = dm.get_device(name)
        if not device or not device.device_object:
            raise HTTPException(status_code=404, detail="Device not found")
        try:
            aid = int(attr_id, 16) if attr_id.startswith("0x") else int(attr_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid attribute ID")
        device.device_object.set_value(aid, body.value)
        return {"message": "Attribute updated"}

    @app.post("/devices/{name}/fault")
    def inject_fault(name: str, body: FaultInject):
        device = dm.get_device(name)
        if not device:
            raise HTTPException(status_code=404, detail="Device not found")
        device.inject_fault(body.fault_type, value=body.value)
        return {"message": f"Fault '{body.fault_type}' injected"}

    @app.post("/devices/{name}/start")
    def start_device(name: str):
        if not dm.get_device(name):
            raise HTTPException(status_code=404, detail="Device not found")
        dm.start_device(name)
        return {"message": f"Device '{name}' starting"}

    @app.post("/devices/{name}/stop")
    def stop_device(name: str):
        if not dm.get_device(name):
            raise HTTPException(status_code=404, detail="Device not found")
        dm.stop_device(name)
        return {"message": f"Device '{name}' stopping"}

    @app.get("/network/interfaces")
    def get_interfaces():
        try:
            import psutil
            result = []
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for name, addr_list in addrs.items():
                ipv4 = next((a.address for a in addr_list if a.family.name in ("AF_INET", "2")), "")
                stat = stats.get(name)
                result.append({
                    "name": name,
                    "ip": ipv4,
                    "up": stat.isup if stat else False,
                    "speed": stat.speed if stat else 0,
                })
            return result
        except ImportError:
            return []

    @app.get("/logs")
    def get_logs():
        try:
            with open("logs/simulator.log") as f:
                lines = f.readlines()[-200:]
            return [l.rstrip() for l in lines]
        except Exception:
            return []

    @app.get("/packets")
    def get_packets(device: Optional[str] = None):
        if device:
            d = dm.get_device(device)
            return d.packet_log() if d else []
        all_packets = []
        for d in dm.all_devices():
            all_packets.extend(d.packet_log())
        all_packets.sort(key=lambda p: p.get("ts", 0))
        return all_packets[-500:]

    return app


class APIServer:
    def __init__(self, device_manager, config_manager, port: int = 8080):
        self.port = port
        self.app = create_app(device_manager, config_manager)
        self._thread: Optional[threading.Thread] = None
        self._server = None

    def start(self):
        if not FASTAPI_AVAILABLE or self.app is None:
            log.warning("REST API not available")
            return

        def _run():
            import uvicorn
            config = uvicorn.Config(self.app, host="0.0.0.0", port=self.port, log_level="warning")
            self._server = uvicorn.Server(config)
            self._server.run()

        self._thread = threading.Thread(target=_run, daemon=True, name="APIServer")
        self._thread.start()
        log.info("REST API started on http://0.0.0.0:%d/docs", self.port)

    def stop(self):
        if self._server:
            self._server.should_exit = True
