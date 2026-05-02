"""
Script Engine – Python-based scripting for device control automation.
"""
import logging
import traceback

log = logging.getLogger(__name__)


class ScriptEngine:
    def __init__(self, device_manager):
        self.dm = device_manager

    def run_python(self, code: str) -> str:
        """Execute a Python snippet with access to device_manager as 'dm'."""
        namespace = {
            "dm": self.dm,
            "devices": {d.name: d for d in self.dm.all_devices()},
            "print": lambda *a: None,  # suppress stdout
            "__output__": [],
        }
        import io
        import contextlib
        output = io.StringIO()
        try:
            with contextlib.redirect_stdout(output):
                exec(compile(code, "<script>", "exec"), namespace)
            return output.getvalue() or "Script executed successfully."
        except Exception:
            return f"Script error:\n{traceback.format_exc()}"

    def run_scenario(self, scenario: dict, loop) -> None:
        """
        Execute a YAML-based scenario asynchronously.
        scenario = { "scenario": str, "steps": [ {at, action, device, ...} ] }
        """
        import asyncio

        async def _run():
            steps = sorted(scenario.get("steps", []), key=lambda s: self._parse_time(s.get("at", "0s")))
            base_time = loop.time()
            for step in steps:
                target_time = base_time + self._parse_time(step.get("at", "0s"))
                await asyncio.sleep(max(0, target_time - loop.time()))
                self._execute_step(step)

        asyncio.run_coroutine_threadsafe(_run(), loop)

    def _parse_time(self, ts: str) -> float:
        ts = str(ts).strip()
        if ts.endswith("ms"):
            return float(ts[:-2]) / 1000.0
        if ts.endswith("s"):
            return float(ts[:-1])
        return float(ts)

    def _execute_step(self, step: dict):
        action = step.get("action", "")
        device_name = step.get("device", "")
        device = self.dm.get_device(device_name)
        if not device and device_name:
            log.warning("Scenario: device '%s' not found", device_name)
            return

        if action == "start_device":
            self.dm.start_device(device_name)
        elif action == "stop_device":
            self.dm.stop_device(device_name)
        elif action == "inject_fault":
            fault = step.get("fault", "disconnect")
            value = step.get("value", True)
            if device:
                device.inject_fault(fault, value=value)
        elif action == "recover":
            if device:
                device.clear_fault()
        elif action == "set_attribute":
            if device and device.device_object:
                attr_id = int(step.get("attribute_id", "0x01"), 16)
                value = step.get("value", 0)
                device.device_object.set_value(attr_id, value)
        elif action == "assert_status":
            expected = step.get("expected", "online")
            actual = device.get_status() if device else "unknown"
            if actual != expected:
                log.warning("ASSERT FAILED: device '%s' status='%s' expected='%s'", device_name, actual, expected)
            else:
                log.info("ASSERT PASSED: device '%s' status='%s'", device_name, actual)
        else:
            log.warning("Unknown scenario action: '%s'", action)
