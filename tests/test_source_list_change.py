"""Runtime source_list change detection. Run: python3 tests/test_source_list_change.py (no HA install needed).

Before v0.7.6 a zone read its speaker's source_list only when it selected an input. If an input was
renamed or removed on the device after setup, select_source was silently skipped. If the list only
showed up after power-on, the speaker stayed on whatever input it woke up on.
"""
import asyncio
import logging
import os
import sys
import types

sys.path.insert(0, os.path.dirname(__file__))
import test_zone_off_race as base  # noqa: E402  (sets up the HA stubs + fake speaker)

MP = base.MP


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(record)


def make_zone(initial_list=("AirPlay",)):
    hass = base.FakeHass()
    system = types.SimpleNamespace(
        _system_active=True, _party_mode_active=False, active_source=base.SOURCE,
        config={"sources": [base.SOURCE, {"display_name": "Turntable", "source_name": "Phono"}]})
    hass.data[base.coordinator.DOMAIN] = {"sys": system}
    zone = base.coordinator.ZoneCoordinator(
        hass, "Main Floor",
        {"system_entry_id": "sys", "media_player": MP, "occupancy_sensors": [base.OCC],
         "off_delay_seconds": 60},
        None)
    hass.listeners.append(zone.handle_zone_mp_change)
    hass.set_state(base.OCC, "on")
    hass.set_state(MP, "off", {"source_list": list(initial_list) if initial_list is not None else None})
    return hass, zone


def capture():
    h = Capture()
    base.coordinator._LOGGER.addHandler(h)
    base.coordinator._LOGGER.setLevel(logging.INFO)
    return h


def warnings(h):
    return [r.getMessage() for r in h.records if r.levelno == logging.WARNING]


async def test_missing_input_flagged_once_and_cleared():
    h = capture()
    hass, zone = make_zone(initial_list=("AirPlay", "Phono"))
    await zone.async_request_refresh()
    await base.settle()
    cur = hass.states.get(MP)
    hass.set_state(MP, "on", {**cur.attributes, "source_list": ["AirPlay", "Phono"]})
    assert zone._missing_inputs == set()
    h.records.clear()                   # fake turn_on briefly drops "Phono" from the list

    hass.set_state(MP, "on", {**cur.attributes, "source_list": ["AirPlay", "Vinyl"]})   # renamed on device
    assert zone._missing_inputs == {"Phono"}
    await zone.async_request_refresh()                     # poll must not re-warn
    hass.set_state(MP, "on", {**cur.attributes, "volume_level": 0.5,
                              "source_list": ["AirPlay", "Vinyl"]})
    w = warnings(h)
    assert len(w) == 1 and "Phono" in w[0], w

    hass.set_state(MP, "on", {**cur.attributes, "source_list": ["AirPlay", "Phono"]})
    assert zone._missing_inputs == set()
    base.coordinator._LOGGER.removeHandler(h)


async def test_empty_list_while_off_is_not_missing():
    hass, zone = make_zone(initial_list=("AirPlay", "Phono"))
    hass.set_state(MP, "off", {"source_list": None})
    hass.set_state(MP, "unavailable", {})
    await zone.async_request_refresh()
    assert zone._missing_inputs == set(), zone._missing_inputs


async def test_already_missing_at_startup_found_by_poll():
    hass, zone = make_zone(initial_list=("AirPlay",))        # no event: list never "changes"
    zone._missing_inputs = set()
    await zone.async_request_refresh()
    assert zone._missing_inputs == {"Phono"}, zone._missing_inputs


async def test_input_appearing_after_power_on_gets_selected():
    """Speaker publishes source_list only once it's on: the input selection that was skipped
    at turn_on must happen when the list arrives."""
    hass, zone = make_zone(initial_list=None)

    async def run(service, data):       # power on without a source_list, sitting on "Optical"
        hass.calls.append(service)
        cur = hass.states.get(MP)
        attrs = dict(cur.attributes) if cur else {}
        if service == "turn_on":
            hass.set_state(MP, "on", {**attrs, "source": "Optical", "source_list": None})
        elif service == "select_source" and cur.state == "on":
            hass.set_state(MP, "on", {**attrs, "source": data["source"]})
        elif service == "volume_set" and cur.state == "on":
            hass.set_state(MP, "on", {**attrs, "volume_level": data["volume_level"]})
    hass._run = run

    await zone.async_request_refresh()
    await base.settle(0.1)
    assert zone._zone_active and "select_source" not in hass.calls, hass.calls
    assert hass.states.get(MP).attributes["source"] == "Optical"

    cur = hass.states.get(MP)
    hass.set_state(MP, "on", {**cur.attributes, "source_list": ["Optical", "AirPlay"]})
    await base.settle(0.2)
    assert "select_source" in hass.calls, hass.calls
    assert hass.states.get(MP).attributes["source"] == "AirPlay"


async def test_list_change_on_idle_zone_does_not_activate():
    hass, zone = make_zone(initial_list=("Phono",))
    hass.set_state(base.OCC, "off")
    hass.set_state(MP, "off", {"source_list": ["Phono", "AirPlay"]})
    await base.settle(0.2)
    assert hass.calls == [], hass.calls


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and asyncio.iscoroutinefunction(fn):
            try:
                asyncio.run(fn())
                print(f"PASS {name}")
            except AssertionError as e:
                failed += 1
                print(f"FAIL {name}: {e}")
    sys.exit(1 if failed else 0)
