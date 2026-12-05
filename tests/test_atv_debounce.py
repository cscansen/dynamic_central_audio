"""ATV takeover debounce. Run: python3 tests/test_atv_debounce.py (no HA install needed).

Opening the TV app on the Living Room Apple TV reported "playing" for 2 s with nothing on screen
(2026-12-05 09:03). Before v0.7.5 that faded the Main Floor speaker off at once, then turned it back
on a minute later when the ATV went idle. Now an ATV must keep playing for the confirm delay first.
"""
import asyncio
import os
import sys
import types

sys.path.insert(0, os.path.dirname(__file__))
import test_zone_off_race as base  # noqa: E402  (sets up the HA stubs + fake speaker)

ATV = "media_player.living_room_apple_tv"
CONFIRM = 0.3


def make_zone():
    hass = base.FakeHass()
    system = types.SimpleNamespace(_system_active=True, _party_mode_active=False,
                                   active_source=base.SOURCE, config={})
    hass.data[base.coordinator.DOMAIN] = {"sys": system}
    zone = base.coordinator.ZoneCoordinator(
        hass, "Main Floor",
        {"system_entry_id": "sys", "media_player": base.MP, "occupancy_sensors": [base.OCC],
         "off_delay_seconds": 60,
         "atv_exclusions": [{"atv_entities": [ATV], "confirm_seconds": CONFIRM}]},
        None)
    hass.listeners.append(zone.handle_zone_mp_change)
    hass.set_state(base.OCC, "on")
    hass.set_state(base.MP, "off", {"source_list": ["AirPlay"]})
    hass.set_state(ATV, "idle")
    return hass, zone


def atv(hass, zone, state, app="com.apple.TVWatchList"):
    hass.set_state(ATV, state, {"app_id": app})
    zone.handle_atv_change(types.SimpleNamespace(
        data={"entity_id": ATV, "new_state": hass.states.get(ATV)}))


async def following(hass, zone):
    await zone.async_request_refresh()
    await base.settle()
    assert hass.states.get(base.MP).state == "on" and zone._zone_active


async def test_app_launch_blip_leaves_music_alone():
    hass, zone = make_zone()
    await following(hass, zone)
    atv(hass, zone, "playing")
    await asyncio.sleep(0.1)
    atv(hass, zone, "idle")                      # 2 s blip in real life
    await asyncio.sleep(CONFIRM + 0.3)
    await zone.async_request_refresh()           # the 60 s poll
    await base.settle()
    assert "turn_off" not in hass.calls, hass.calls
    assert hass.states.get(base.MP).state == "on" and not zone._atv_excluded_by
    assert zone.data["status"].startswith("following"), zone.data["status"]


async def test_real_playback_takes_over_after_confirm():
    hass, zone = make_zone()
    await following(hass, zone)
    atv(hass, zone, "playing")
    await asyncio.sleep(CONFIRM / 2)
    assert "turn_off" not in hass.calls, "took over before the confirm delay"
    atv(hass, zone, "playing", app="com.apple.TVWatchList.x")   # app_id change mid-confirm: same timer
    await asyncio.sleep(CONFIRM / 2 + base.FADE_STEPS * base.STEP_SEC + 0.3)
    assert hass.states.get(base.MP).state == "off", hass.calls
    assert zone._atv_excluded_by == {ATV}
    await zone.async_request_refresh()
    assert zone.data["status"].startswith("atv_override"), zone.data["status"]


async def test_stop_after_takeover_restores():
    hass, zone = make_zone()
    await following(hass, zone)
    atv(hass, zone, "playing")
    await asyncio.sleep(CONFIRM + base.FADE_STEPS * base.STEP_SEC + 0.3)
    assert hass.states.get(base.MP).state == "off"
    atv(hass, zone, "idle")
    await base.settle()
    assert not zone._atv_excluded_by and hass.states.get(base.MP).state == "on", hass.calls


async def test_bypassed_app_after_confirm_no_takeover():
    hass, zone = make_zone()
    zone.config["atv_exclusions"][0]["bypass_app_ids"] = ["com.apple.TVMusic"]
    await following(hass, zone)
    atv(hass, zone, "playing", app="com.apple.TVMusic")
    await asyncio.sleep(CONFIRM + 0.3)
    assert "turn_off" not in hass.calls and not zone._atv_excluded_by, hass.calls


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
