# Dynamic Central Audio — Deferred Work

## Open (2026-10-29, after v0.7.2 "(manual)" fix)
- [ ] v0.7.5 (ATV takeover debounce, 5 s) released + installed via Private HACS 2026-12-05; **needs an HA restart to load**,
  then live check: open an app on the Living Room ATV during AirPlay → Main Floor must stay on; play a show → off after ~5 s.
- [x] Restart-time "(manual)" (bit 2026-11-20) — fixed in v0.7.4: wait for occupancy sensors (≤5 min), then adopt an
  already-on speaker as integration-owned. Trade-off: a speaker someone turned on by hand before a restart is treated as ours.
- [x] Live-verified 2026-11-20 20:49 MST: second_floor was on through the v0.7.4 restart (adopted, not "(manual)"),
  source stopped 20:44:48, source off-delay faded it off at 20:49:55, no `turn_on` after. Same `_deactivate_zone_immediate`
  path as the empty-room off-delay; that trigger itself is covered by tests, not yet watched live.
- [~] (night runner 2026-12-29: patch to review) `coordinator.py` `zone_device_info` uses `dr.async_get_device(identifiers=…)` — deprecated, breaks in HA 2027.8;
  switch to `async_get_device_by_identifier`.
- [x] v0.7.2 released on GitHub (2026-11-15) and installed through **Private HACS**; DCA is no longer in HACS. Release flow: bump manifest + README changelog, tag, push, `gh release create`, then `private_hacs.update` (`full_name: cscansen/dynamic_central_audio`) + HA restart.

## v0.2.0 — Changes after v0.1.0 testing

### UI / Label Fixes
- [~] (night runner 2026-12-29: patch to review) Rename "Reference zone entity" field label in system config flow to something like "Any zone media player" with description clarifying: pick any zone from your audio system — its `source_list` is used to discover available inputs. The current label implies a special entity that doesn't exist.

### Features
- [x] Per-source follow-me switch — integration creates `switch.dynamic_central_audio_<system>_<source>_follow_me` for each source; replaces gate_entity/gate_state config fields; defaults ON; RestoreEntity. Coordinator checks switch state before treating source as active. **Note:** current gate_entity field is optional/skippable in v0.1.0 but is effectively required for sources like LR ATV — the per-source switch fixes this by always creating it.

## v0.3.0 — shipped

- [x] Multi-entity ATV exclusions — `atv_entities` multi-select; `all_stopped` checks the rule's own entity list; backward compat with legacy `atv_entity` single-string via `_excl_entities()` helper.
- [x] ATV restore delay applies to all conditions — `restore_delay_seconds` default changed to 0; always `async_call_later` when > 0; added `_atv_restore_handles` dict to cancel pending restores if ATV resumes mid-delay.
- [x] Amp switch "optional" label removed.

## v0.4.0

- [ ] README: document that zones are fully isolated per system entry — alt/room-specific systems with no HA-exposed source stay idle and don't interact with other systems.

- [x] **App-based exclusion filtering** — shipped in v0.3.14 as `bypass_app_ids` (note the inverted polarity vs. this spec's `excluded_apps`: the configured apps are the ones that *skip* the exclusion). Per exclusion rule, evaluated in `_process_atv_change`.

- [x] **App-gated source condition** — shipped in v0.3.10 as `app_filter_entity` + `app_ids` (not `required_app`), checked in `resolve_routing()`. Matching is exact equality against `app_id`/`app_name`, not substring. Hardened in v0.5.3 after a blank `app_filter_entity` silently disabled the filter for ~weeks.

## Future / v2+

- [~] (night runner 2026-12-29: patch to review) Staircase prewarm: `binary_sensor.stairs_occupied` → pre-activate main_floor + second_floor
- [ ] Sonos group-join zone activation mode
- [~] (night runner 2026-12-29: patch to review) Dynamic runtime `source_list` change detection
- [~] (night runner 2026-12-29: patch to review) Per-zone source_off_delay override
- [~] (night runner 2026-12-29: patch to review) Secondary gate condition per source — "only follow if X entity is in Y state" (e.g. person home, time of day); needed for exotic conditions beyond the per-source follow-me switch
