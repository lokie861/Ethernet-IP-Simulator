"""
Custom Device – user-defined CIP device from JSON config.
Supports static, random_walk, sine, and step simulation behaviors.
"""
import math
import random
import logging
from app.devices.base_device import BaseDevice, DeviceObject, AttributeDef

log = logging.getLogger(__name__)


class CustomDevice(BaseDevice):

    def _setup_objects(self):
        cfg = self.config
        class_id = int(cfg.get("class_id", "0x64"), 16) if isinstance(cfg.get("class_id"), str) else int(cfg.get("class_id", 0x64))
        instance_id = int(cfg.get("instance_id", "0x01"), 16) if isinstance(cfg.get("instance_id"), str) else int(cfg.get("instance_id", 1))
        self.device_object = DeviceObject(class_id=class_id, instance_id=instance_id)

        for attr_def in cfg.get("attributes", []):
            attr_id = int(attr_def["id"], 16) if isinstance(attr_def["id"], str) else int(attr_def["id"])
            attr = AttributeDef(
                attr_id=attr_id,
                name=attr_def.get("name", f"Attr_{attr_id}"),
                dtype=attr_def.get("type", "INT"),
                value=attr_def.get("value", 0),
                access=attr_def.get("access", "read-write"),
                behavior=attr_def.get("behavior", "static"),
                behavior_params=attr_def.get("behavior_params", {}),
            )
            self.device_object.add_attribute(attr)

        asm = cfg.get("assembly", {})
        inp = asm.get("input", {})
        out = asm.get("output", {})
        inp_inst = int(inp.get("instance", "0x64"), 16) if isinstance(inp.get("instance"), str) else int(inp.get("instance", 0x64))
        out_inst = int(out.get("instance", "0xC8"), 16) if isinstance(out.get("instance"), str) else int(out.get("instance", 0xC8))
        self.assembly.add_instance(inp_inst, int(inp.get("size", 4)))
        self.assembly.add_instance(out_inst, int(out.get("size", 4)))

        self._step_indices: dict = {}
        self._t = 0.0

    def _update_simulation(self):
        if not self.device_object:
            return
        self._t += 0.05
        for attr_id, attr in self.device_object.attributes().items():
            if attr.behavior == "static":
                continue
            p = attr.behavior_params
            val = attr.value
            if attr.behavior == "random_walk":
                mn  = p.get("min", 0)
                mx  = p.get("max", 100)
                step = p.get("step", 1)
                val = float(val) + random.uniform(-step, step)
                val = max(mn, min(mx, val))
            elif attr.behavior == "sine":
                mn   = p.get("min", 0)
                mx   = p.get("max", 100)
                freq = p.get("freq", 1.0)
                amp  = (mx - mn) / 2
                mid  = (mx + mn) / 2
                val  = mid + amp * math.sin(2 * math.pi * freq * self._t)
            elif attr.behavior == "step":
                steps = p.get("steps", [0, 1])
                idx   = self._step_indices.get(attr_id, 0)
                self._step_indices[attr_id] = (idx + 1) % len(steps)
                val   = steps[idx]
            attr.value = val
