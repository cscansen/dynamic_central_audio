"""Zone device_info parent lookup. Run: python3 tests/test_device_info.py (no HA install needed).

`DeviceRegistry.async_get_device(identifiers=…)` is deprecated and breaks in HA 2027.8; newer
cores have `async_get_device_by_identifier`. `zone_device_info` must use the new call when the
core has it and fall back to the old one on older cores.
"""
import os
import sys
import types

ROOT = os.path.join(os.path.dirname(__file__), "..", "custom_components")
sys.path.insert(0, os.path.abspath(ROOT))

# ── Minimal homeassistant stubs (only if another test file hasn't loaded them already) ──
if "dynamic_central_audio.coordinator" not in sys.modules:
    for name in ["homeassistant", "homeassistant.config_entries", "homeassistant.core",
                 "homeassistant.helpers", "homeassistant.helpers.device_registry",
                 "homeassistant.helpers.event", "homeassistant.helpers.update_coordinator",
                 "homeassistant.util", "homeassistant.util.dt"]:
        sys.modules[name] = types.ModuleType(name)
    sys.modules["homeassistant.config_entries"].ConfigEntry = object
    sys.modules["homeassistant.core"].HomeAssistant = object
    sys.modules["homeassistant.core"].callback = lambda f: f
    _dr = sys.modules["homeassistant.helpers.device_registry"]
    _dr.DeviceInfo = type("DeviceInfo", (), {"__annotations__": {}})
    sys.modules["homeassistant.helpers"].device_registry = _dr
    sys.modules["homeassistant.util"].dt = sys.modules["homeassistant.util.dt"]
    sys.modules["homeassistant.helpers.event"].async_call_later = lambda *a: (lambda: None)

    class DataUpdateCoordinator:
        def __init__(self, hass, logger, name=None, update_interval=None, config_entry=None):
            self.hass = hass
            self.data = None

    sys.modules["homeassistant.helpers.update_coordinator"].DataUpdateCoordinator = DataUpdateCoordinator

    pkg = types.ModuleType("dynamic_central_audio")
    pkg.__path__ = [os.path.join(os.path.abspath(ROOT), "dynamic_central_audio")]
    sys.modules["dynamic_central_audio"] = pkg

import importlib  # noqa: E402
coordinator = importlib.import_module("dynamic_central_audio.coordinator")
DOMAIN = coordinator.DOMAIN
PARENT = (DOMAIN, "system_whole_house")


class Device:
    def __init__(self, id_):
        self.id = id_


class NewRegistry:
    """HA core with `async_get_device_by_identifier`; the deprecated call must not be used."""

    def __init__(self, devices):
        self.devices = devices
        self.calls = []

    def async_get_device_by_identifier(self, identifier, config_entry_id):
        assert config_entry_id == "sys1", config_entry_id
        self.calls.append(identifier)
        return self.devices.get(identifier)

    def async_get_device(self, identifiers=None, connections=None):
        raise AssertionError("deprecated async_get_device(identifiers=…) called")


class OldRegistry:
    """Older HA core: only `async_get_device(identifiers=…)`."""

    def __init__(self, devices):
        self.devices = devices
        self.calls = []

    def async_get_device(self, identifiers=None, connections=None):
        self.calls.append(identifiers)
        for ident in identifiers or ():
            if ident in self.devices:
                return self.devices[ident]
        return None


def make_zone(registry):
    hass = types.SimpleNamespace(data={DOMAIN: {"sys1": types.SimpleNamespace(system_name="Whole House")}})
    zone = object.__new__(coordinator.ZoneCoordinator)
    zone.hass = hass
    zone.zone_name = "Main Floor"
    zone.config = {"system_entry_id": "sys1"}
    return zone


def device_info(registry, has_via_device_id=True):
    saved = (coordinator._HAS_VIA_DEVICE_ID, getattr(coordinator.dr, "async_get", None))
    coordinator._HAS_VIA_DEVICE_ID = has_via_device_id
    coordinator.dr.async_get = lambda hass: registry
    try:
        return make_zone(registry).zone_device_info()
    finally:
        coordinator._HAS_VIA_DEVICE_ID, coordinator.dr.async_get = saved


def test_new_core_uses_get_device_by_identifier():
    reg = NewRegistry({PARENT: Device("dev-parent")})
    info = device_info(reg)
    assert reg.calls == [PARENT], reg.calls
    assert info["via_device_id"] == "dev-parent", info
    assert info["identifiers"] == {(DOMAIN, "zone_main_floor")}
    assert "via_device" not in info


def test_new_core_parent_missing_omits_link():
    reg = NewRegistry({})
    info = device_info(reg)
    assert reg.calls == [PARENT]
    assert "via_device_id" not in info and "via_device" not in info, info


def test_old_core_falls_back_to_identifiers_lookup():
    reg = OldRegistry({PARENT: Device("dev-parent")})
    info = device_info(reg)
    assert reg.calls == [{PARENT}], reg.calls
    assert info["via_device_id"] == "dev-parent", info


def test_old_core_parent_missing_omits_link():
    reg = OldRegistry({})
    info = device_info(reg)
    assert "via_device_id" not in info, info


def test_no_via_device_id_support_uses_tuple_without_lookup():
    reg = NewRegistry({PARENT: Device("dev-parent")})
    info = device_info(reg, has_via_device_id=False)
    assert reg.calls == []
    assert info["via_device"] == PARENT, info


def main():
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as e:
                failed += 1
                print(f"FAIL {name}: {e}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
