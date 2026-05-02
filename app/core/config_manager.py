"""
Config Manager – JSON-based device configuration persistence.
"""
import json
import os
import logging
from typing import List, Dict, Optional

log = logging.getLogger(__name__)

CONFIGS_DIR = "configs"
APP_SETTINGS_FILE = "configs/app_settings.json"

DEFAULT_SETTINGS = {
    "theme": "dark",
    "auto_start": False,
    "api_enabled": True,
    "api_port": 8080,
    "log_level": "INFO",
    "selected_interface": "",
    "window_geometry": None,
}


class ConfigManager:
    def __init__(self):
        os.makedirs(CONFIGS_DIR, exist_ok=True)
        os.makedirs("logs", exist_ok=True)
        self._settings: dict = self._load_settings()

    # ── App Settings ────────────────────────────────────────────────────────

    def _load_settings(self) -> dict:
        if os.path.exists(APP_SETTINGS_FILE):
            try:
                with open(APP_SETTINGS_FILE) as f:
                    data = json.load(f)
                return {**DEFAULT_SETTINGS, **data}
            except Exception as e:
                log.warning("Could not load app settings: %s", e)
        return dict(DEFAULT_SETTINGS)

    def save_settings(self):
        try:
            with open(APP_SETTINGS_FILE, "w") as f:
                json.dump(self._settings, f, indent=2)
        except Exception as e:
            log.error("Failed to save settings: %s", e)

    def get(self, key: str, default=None):
        return self._settings.get(key, default)

    def set(self, key: str, value):
        self._settings[key] = value
        self.save_settings()

    # ── Device Configs ───────────────────────────────────────────────────────

    def save_device(self, config: dict):
        name = config.get("device_name", "unknown")
        path = os.path.join(CONFIGS_DIR, f"{name}.json")
        try:
            with open(path, "w") as f:
                json.dump(config, f, indent=2)
            log.info("Saved device config: %s", path)
        except Exception as e:
            log.error("Failed to save device '%s': %s", name, e)

    def load_device(self, name: str) -> Optional[dict]:
        path = os.path.join(CONFIGS_DIR, f"{name}.json")
        try:
            with open(path) as f:
                return json.load(f)
        except Exception as e:
            log.error("Failed to load device '%s': %s", name, e)
            return None

    def delete_device(self, name: str):
        path = os.path.join(CONFIGS_DIR, f"{name}.json")
        if os.path.exists(path):
            os.remove(path)
            log.info("Deleted device config: %s", path)

    def load_all_devices(self) -> List[dict]:
        configs = []
        for fname in os.listdir(CONFIGS_DIR):
            if fname.endswith(".json") and fname != "app_settings.json":
                path = os.path.join(CONFIGS_DIR, fname)
                try:
                    with open(path) as f:
                        configs.append(json.load(f))
                except Exception as e:
                    log.warning("Skipping %s: %s", fname, e)
        return configs

    def export_all(self, dest_path: str):
        import zipfile
        configs = self.load_all_devices()
        with zipfile.ZipFile(dest_path, "w") as zf:
            for cfg in configs:
                name = cfg.get("device_name", "device")
                zf.writestr(f"{name}.json", json.dumps(cfg, indent=2))
        log.info("Exported %d device configs to %s", len(configs), dest_path)

    def import_archive(self, src_path: str) -> List[dict]:
        import zipfile
        configs = []
        with zipfile.ZipFile(src_path) as zf:
            for name in zf.namelist():
                if name.endswith(".json"):
                    data = json.loads(zf.read(name))
                    self.save_device(data)
                    configs.append(data)
        log.info("Imported %d device configs from %s", len(configs), src_path)
        return configs
