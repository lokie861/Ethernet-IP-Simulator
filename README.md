# EtherNet/IP Simulator

A professional-grade desktop application that emulates industrial EtherNet/IP devices
using the Common Industrial Protocol (CIP). Built with Python 3.10+ and PyQt5.

---

## Features

- **Protocol Engine** – Full EtherNet/IP encapsulation over TCP (port 44818) and UDP (port 2222)
- **CIP Object Model** – Identity (0x01), Message Router (0x02), Assembly (0x04), Connection Manager (0x06), TCP/IP Interface (0xF5)
- **Predefined Devices** – Motor Drive (VFD), Encoder, Temperature Sensor, Digital I/O Module
- **Custom Devices** – Build any CIP device with configurable attributes and simulation behaviors
- **Simulation Behaviors** – Static, random walk, sine wave, step sequence
- **Fault Injection** – Disconnect, timeout, delayed response, invalid CIP, CIP error codes, network latency/jitter
- **Packet Monitor** – Live capture with EtherNet/IP decode and Wireshark-compatible `.pcap` export
- **REST API** – FastAPI server on port 8080 with Swagger UI at `/docs`
- **Script Runner** – Python-based automation with access to all devices
- **Test Scenarios** – YAML-based automated test scenario runner
- **Dark/Light Themes** – Professional industrial dark theme by default

---

## Project Structure

```
ethernet_ip_simulator/
├── main.py                    # Entry point
├── app/
│   ├── core/                  # DeviceManager, ConfigManager, FaultSimulator, ScriptEngine
│   ├── protocol/              # EtherNet/IP + CIP stack (encapsulation, cip, explicit, implicit)
│   │   └── objects/           # Identity, MessageRouter, Assembly, ConnectionManager, TCPIPInterface
│   ├── devices/               # MotorDrive, Encoder, TemperatureSensor, DigitalIO, CustomDevice
│   ├── api/                   # FastAPI REST server
│   └── ui/                    # PyQt5 UI (MainWindow, Dashboard, DevicePanel, LogsPanel, PacketMonitor)
│       ├── dialogs/           # AddDeviceDialog, NetworkSettingsDialog
│       └── styles/            # dark_theme.qss, light_theme.qss
├── configs/                   # Saved device configs (JSON) + example scenarios (YAML)
├── logs/                      # Application log files
├── tests/                     # pytest test suite
└── requirements.txt
```

---

## Quick Start

### 1. Install Dependencies

```bash
cd ethernet_ip_simulator
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run the Application

```bash
python main.py
```

### 3. Run Tests

```bash
pytest tests/ -v --tb=short
```

### 4. Build Executable

```bash
# Windows
pyinstaller --onefile --windowed --icon=assets/icon.ico main.py

# macOS
pyinstaller --onefile --windowed --icon=assets/icon.icns main.py

# Linux
pyinstaller --onefile main.py
```

---

## REST API

When running, the API is available at `http://localhost:8080`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/devices` | List all simulated devices |
| POST | `/devices` | Add a new device |
| DELETE | `/devices/{name}` | Remove a device |
| GET | `/devices/{name}/attributes` | Get all attribute values |
| PUT | `/devices/{name}/attributes/{id}` | Set attribute value |
| POST | `/devices/{name}/fault` | Inject a fault |
| POST | `/devices/{name}/start` | Start device simulation |
| POST | `/devices/{name}/stop` | Stop device simulation |
| GET | `/network/interfaces` | List network interfaces |
| GET | `/logs` | Recent log entries |
| GET | `/packets` | Captured packets |

Swagger UI: `http://localhost:8080/docs`

---

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+N` | Add new device |
| `Del` | Delete selected device |
| `F5` | Refresh all device statuses |

---

## Technology Stack

| Component | Library |
|-----------|---------|
| UI | PyQt5 |
| Async I/O | asyncio + qasync |
| REST API | FastAPI + uvicorn |
| Network info | psutil |
| Packet export | scapy |
| Tests | pytest |
| Packaging | PyInstaller |

---

## EtherNet/IP Protocol Notes

- Default TCP port: **44818**
- Default UDP I/O port: **2222**
- Session handles are 32-bit unsigned integers
- All CIP class/attribute IDs follow the ODVA EtherNet/IP specification (Vol. 1 & 2)
- The simulator does NOT require an ODVA EtherNet/IP license for development/testing use

---

## Phased Roadmap

| Phase | Scope | Status |
|-------|-------|--------|
| 1 | Core Protocol Engine | ✅ Complete |
| 2 | UI Foundation + Device Management | ✅ Complete |
| 3 | Predefined Devices | ✅ Complete |
| 4 | Implicit Messaging + Assembly | ✅ Complete |
| 5 | Packet Monitor + Fault Simulation | ✅ Complete |
| 6 | REST API + Custom Devices + Polish | ✅ Complete |

---

*Specification version 1.0 — Python / PyQt5 Desktop Application*
