# Dynamic Central Audio

A Home Assistant custom integration for **find-me / follow-me** whole-house audio.

Automatically activates and deactivates multi-zone audio systems based on occupancy,
active playback source, and configurable rules — replacing manual automations with
a single, structured integration.

## Features

- **Multi-system support** — configure any number of audio controllers; zones are fully isolated per system
- **Generic media player interface** — works with HTD, Russound, receivers, or any HA media player
- **Dynamic source discovery** — reads `source_list` from a zone entity at setup time to populate input dropdowns
- **Per-source follow-me switch** — enable/disable individual sources from the HA UI without editing config
- **Per-zone follow-me switch** — pull a room out of the rotation instantly; auto-re-enables at 07:00
- **Multi-device ATV exclusions** — one or more local streaming devices can override whole-house follow per zone, with configurable restore conditions and delay
- **App-aware exclusions** — optionally bypass the ATV exclusion for specific apps (e.g. let Apple Music follow-me while video still takes over local audio)
- **Per-source app filter** — restrict a source to only trigger follow-me when a specific app is active (e.g. Apple TV source only routes when Apple Music is playing)
- **Amp-only zones** — manage a dedicated amp switch without a whole-house zone; useful when a local device drives its own amplifier
- **Restore delay for all conditions** — configurable delay before a zone re-follows after a device stops or pauses
- **Amp switch support** — toggle an external amp when a local device takes over
- **Volume management** — per-source base volume + per-zone offset slider (persists across restarts)
- **Reasoning attribute** — every status sensor exposes a `reasoning` attribute explaining the full decision
- **Built-in dashboard** — the `dynamic_central_audio.rebuild_dashboard` action builds a Lovelace dashboard from your systems and zones

## Installation (HACS)

1. Add this repository as a custom HACS repository (Integration type)
2. Install **Dynamic Central Audio**
3. Restart Home Assistant
4. Go to **Settings → Devices & Services → Add Integration → Dynamic Central Audio**

## Setup

### 1. Add an Audio System

- **System name** — display name (e.g. "Whole House HTD")
- **Any zone media player** — pick any zone from your system; its `source_list` is used to discover available inputs (optional — leave blank if your system has no HA-exposed zone player)
- **Source-off delay** — seconds to wait before deactivating zones after playback stops (default 300s)

### 2. Add Sources

For each follow-me source:
- **Display name** — how it appears in HA (e.g. "AirPlay")
- **Input name** — the string passed to `media_player.select_source` (e.g. "AirPlay")
- **Watcher entity** — the HA entity to watch for active playback
- **Active state** — the state that means "playing" (default: `playing`)
- **Base volume** — volume applied when this source is active (0.0–1.0)
- **Priority** — lower number wins when multiple sources are active simultaneously
- **App filter entity** *(optional)* — a media_player entity (typically an Apple TV) to check for active app
- **App filter list** *(optional)* — one or more app names or bundle IDs (e.g. `Music`, `Spotify`, `com.apple.TVMusic`); if set, the source only triggers follow-me when the specified entity is showing one of these apps. Leave blank to follow on any playback.

Each source gets a `switch.<system>_<source>_follow_me` entity created automatically.
Toggle it off to stop that source from triggering whole-house follow without removing the source config.

### 3. Add Zones

For each room:
- **Zone name** — display name (e.g. "Main Floor")
- **Audio system** — which system this zone belongs to
- **Media player entity** — the zone's media_player (receives `turn_on`, `select_source`, `volume_set`). **Leave blank for amp-only zones** — the zone will not route central audio but ATV exclusions will still manage the amp switch based on occupancy and local playback.
- **Occupancy sensors** — one or more binary_sensors; zone activates when any is `on` (leave blank = always occupied)
- **Off delay** — seconds to wait after room empties before turning off (default 600s)
- **ATV exclusions** — optional: one or more local streaming devices that override whole-house follow. Each exclusion rule has:
  - **ATV entities** — one or more media_player entities to watch
  - **Restore condition** — `any_stopped`, `all_stopped`, or `occupied`
  - **Restore delay** — seconds to wait before re-following (pausing also starts the timer)
  - **AirPlay exception** — don't trigger the exclusion when AirPlay is the active source on the device
  - **Amp switch** — optional switch entity to turn on/off alongside the exclusion
  - **Bypass app IDs** — optional list of app names or bundle IDs; when the ATV is showing one of these apps, the exclusion is skipped entirely and central audio routes normally

#### Amp-only zones

If your room has a local streaming device (e.g. Apple TV) driving a dedicated amplifier with no whole-house zone to cut over, configure the zone with no media player and an ATV exclusion pointing at the device with the amp switch set. The integration will:
- Turn the amp on when the device starts playing and the room is occupied
- Turn the amp off when the device stops or pauses (after restore delay), or when the room empties (after off delay)

#### Apple TV: music vs. video

A common pattern is an Apple TV that should trigger whole-house follow-me when playing music but take over local audio when playing video. Configure both layers:

1. **Source (system level)** — add the Apple TV as a source with an app filter: set `app_filter_entity` to the ATV and `app_ids` to `com.apple.TVMusic` (and/or `Spotify`, etc.). The source only routes when music is playing.
2. **Zone (zone level)** — add the ATV to the zone's ATV exclusion with `bypass_app_ids: com.apple.TVMusic`. The exclusion only fires for non-music apps.

Result: Apple Music → follow-me everywhere. Video → local audio takes over.

## Entities

### Per system
| Entity | Description |
|--------|-------------|
| `switch.dynamic_central_audio_<system>_active` | Master on/off — disables all zones when off |
| `switch.dynamic_central_audio_<system>_<source>_follow_me` | Per-source follow-me toggle (one per configured source) |
| `sensor.dynamic_central_audio_<system>_status` | Active source name; `reasoning` attribute shows full decision |
| `switch.dynamic_central_audio_<system>_party_mode` | Party Mode — suspends every zone's ATV-exclusion gate so central audio keeps playing there too (see [PARTY_MODE.md](PARTY_MODE.md)) |
| `sensor.dynamic_central_audio_<system>_party_mode_status` | Party Mode status (`party_active`/`idle`) |

### Per zone
| Entity | Description |
|--------|-------------|
| `switch.dynamic_central_audio_<zone>_follow_me` | Enable/disable follow-me for this zone |
| `sensor.dynamic_central_audio_<zone>_status` | Zone state; `reasoning` attribute explains why |
| `switch.dynamic_central_audio_<zone>_party_mode` | Zone-level Party Mode — suspends this zone's own ATV-exclusion gate |
| `number.dynamic_central_audio_<zone>_volume_offset` | Fine-tune zone volume (−0.30 to +0.30, persists across restarts) |

### Party Mode

Lets a zone's local Apple TV play without cutting off central audio to that zone — normally the two are mutually exclusive (see [PARTY_MODE.md](PARTY_MODE.md) for the full design). Central and the local ATV play independently and unsynced (this is **not** AirPlay 2 grouping — an earlier attempt at that was dropped because it required MRP protocol credentials this household's paired Apple TVs don't have). Key points:
- Auto-trigger (system-level only) is app-allowlisted (default: AirPlay, Music) — a video app never starts a party
- A zone's ATV exclusion is only bypassed if none of its exclusion rules use an `amp_switch` (avoids driving the same room's speakers from two amps at once)
- Party Mode clears automatically when the system's Active switch or a zone's Follow Me switch turns off, and always starts off after a restart (not restored)

## ATV Exclusion Restore Conditions

| Condition | Behavior |
|-----------|----------|
| `any_stopped` | Restore as soon as any device in this rule stops |
| `all_stopped` | Restore only when ALL devices in this rule have stopped |
| `occupied` | Restore after `restore_delay_seconds` only if zone is still occupied |

A `restore_delay_seconds` value > 0 applies a delay before re-following regardless of condition.
If a device resumes playing during the delay, the pending restore is cancelled automatically.
Pausing a device is treated the same as stopping — the restore timer starts immediately.

## Dashboard

1. **Settings → Dashboards → Add dashboard → New dashboard from scratch.** Title it "Audio" and set the URL to
   `dashboard-audio`.
2. Run the action **`dynamic_central_audio.rebuild_dashboard`** (Developer Tools → Actions). Pass
   `dashboard: <url>` to target a different URL.

Re-run it after adding, removing or renaming systems, sources or zones. It saves directly; no token, script or HA
restart is needed. It **overwrites the whole dashboard**, so hand edits are lost; change `dashboard.py` instead.

- **Audio tab:** whole-house section (Central audio on/off, whole-house Party Mode, each source's Follow Me, and
  now playing with album art), then one section per zone:
  - Speaker power
  - Follow Me
  - **Volume**, which is the zone's offset from the source's base volume. DCA re-applies base + offset while
    following, so this is the control that sticks.
  - **Include in party**, which is the zone's own Party Mode.
- **Diagnostics tab:** the routing `reasoning` for the system and every zone.

Zone headings use the config entry title, so rename an entry in Settings → Devices & services to change its heading.

### Fancy style (optional)

Pass `style: fancy` (and optionally `theme: <name>`) to `rebuild_dashboard` for a styled layout: a large "who's
playing" header, an album-art card for each playing source, glowing whole-house toggles, and one panel per zone
with Speaker / Follow me / In party toggles and the Volume slider. The Diagnostics tab is the same.

It needs three frontend cards from HACS: **button-card**, **card-mod** and **mini-media-player**. If any is missing
the action logs a warning and builds the standard layout instead.

Colours follow your theme. For full control, define these optional theme variables (each falls back to a standard
HA variable): `glow-card`, `glow-card-hi`, `glow-line`, `glow-accent`, `glow-fill` (background of anything that's
on), `glow-border`, `glow-border-strong`, `glow-shadow`, `glow-card-shadow`, `glow-blur` (e.g.
`blur(20px) saturate(160%)` for a frosted-glass look), `glow-text`, `glow-muted`, `glow-faint`.

## Notes

- Zones are fully isolated per system entry — an alt/room-specific system with no HA-exposed source stays idle and does not interact with other systems
- `select_source` is only called if the input name appears in the zone entity's `source_list`. The list is watched
  at runtime: a configured input that disappears (renamed/removed on the device) logs one warning and shows in the
  zone status sensor's `missing_inputs` attribute; an empty list (speaker off/unavailable) is not treated as missing
- Volume offset is applied on top of the source's base volume and clamped to [0.0, 1.0]
- Follow-me switch states and volume offsets persist across HA restarts (RestoreEntity)
- Disabling a zone's follow-me switch schedules an automatic re-enable at 07:00 local time; toggling it back on manually cancels the timer; the timer survives HA restarts and integration reloads
- ATV exclusion restore triggers on `idle`, `off`, `paused`, and `standby` states

## Changelog

### v0.7.7
- **Fix:** on current Home Assistant, v0.7.6 failed to add any zone entities (all zones showed unavailable).

### v0.7.6
- **New:** runtime `source_list` change detection. If a source's input is renamed or removed on the speaker after
  setup, the zone logs a warning once and lists it in `missing_inputs` on its status sensor (cleared when the input
  comes back). If a speaker only publishes its input list after power-on, the input is now selected when the list
  arrives instead of the speaker staying on whatever input it woke up on.

### v0.7.5
- **Fix:** opening an app on a zone's Apple TV briefly reports "playing" with nothing on screen, which faded the
  zone's speakers off and turned them back on a minute later. An Apple TV now has to keep playing for 5 seconds
  before it takes a zone over (per-exclusion `confirm_seconds`; 0 restores the old instant behaviour).

### v0.7.4
- **Fix:** after a Home Assistant restart, a speaker that was already playing came back as "(manual)" and never
  turned off when its room emptied, because the room sensors hadn't loaded yet. The zone now waits for its room
  sensors (up to 5 minutes) and then treats an already-on speaker as one it turned on, so the off delay applies.

### v0.7.3
- **Fix:** with speakers that fade out when turned off, a zone switched itself straight back on every time its
  off delay ran out, so it never went quiet while music played. The fade-out was mistaken for someone turning the
  speaker on. The zone now waits for the speaker to finish fading and go off before letting go of it. A speaker
  someone turns on by hand is still honoured, and walking back in during the fade turns it back on.
- The zone status explanation no longer says "manually powered on" while an empty room's off delay is counting down.

### v0.7.2
- **Fix:** a zone that turned on because someone was in the room switched to "(manual)" as soon as the room emptied,
  which cancelled its off-delay, so it kept playing until the source stopped. Only a speaker someone powered on
  themselves is treated as manual now; a zone the integration turned on shuts off after the room's off delay.

### v0.7.1
- **Fix:** the zone Volume (offset) slider did nothing unless the zone was following a playing source. Now, if the
  zone's speaker is on and its input matches a configured source, moving the slider sets the speaker to that source's
  base volume + offset right away. Zones under an Apple TV override are left alone.

### v0.7.0
- **Feat:** optional `style: fancy` for `rebuild_dashboard`: album-art now-playing cards, glowing toggles and one
  panel per zone, styled through optional `--glow-*` theme variables. Needs button-card, card-mod and
  mini-media-player; falls back to the standard layout if any is missing. New `theme` field applies a theme to the
  dashboard's views. The standard layout is unchanged and stays the default.

### v0.6.1
- **Fix:** zone devices link to their system's device with `via_device_id` (the parent's registry ID) on HA versions
  that support it. The identifier-tuple `via_device` is deprecated there and stops working in HA 2027.8. Older HA
  keeps using `via_device`. The four copies of the zone device info are now one coordinator method.

### v0.6.0
- **Feat:** the dashboard is built by the integration. The new `dynamic_central_audio.rebuild_dashboard` action builds
  it from the live config and entity registry and saves it through Lovelace, so changes appear on refresh with no
  restart.
- **Feat:** redesigned the dashboard as Sections tiles.
  - Whole-house controls and now playing are at the top. When nothing plays it shows "Nothing playing" instead of an
    empty heading.
  - Each zone has Speaker, Follow Me, Volume (offset) and Include in party.
  - Whole-house Party Mode appears once instead of on every zone card.
  - The reasoning text moved to a Diagnostics tab.
- **Removed:** `create_dashboard.py`. Each zone's speaker now comes from its config (`media_player`) instead of being
  copied over from the live dashboard.

### v0.5.3
- **Fix:** the per-source app filter had silently stopped applying, so Apple TV **video** followed occupancy between rooms just like music. The stored source had `app_ids: ["com.apple.TVMusic"]` but `app_filter_entity: ""`, and `resolve_routing()` required *both* to be set before checking anything — a blank filter entity meant "no filter", allowing every app, with no log line to say so. `resolve_routing()` now treats a populated `app_ids` as authoritative: if the filter entity is blank it falls back to the source's own `watcher_entity` and logs a warning once, rather than routing everything.
- **Fix:** the options flow was what blanked the field. When the pre-existing `entry.data` source dict lacked `app_filter_entity` (it predates v0.3.10), the schema offered the entity field with no default, and on save `user_input.get(...) or ""` persisted an empty string. Both source steps now default the filter entity to the source's watcher whenever an app list is configured, so it can no longer be saved blank.
- **Fix:** `app_ids`, `bypass_app_ids`, and `party_mode_trigger_apps` select-selectors were built only from the target entity's *current* app, so re-saving options while the Apple TV happened to be on a different app could drop the stored allow-list. Their option lists now always include the already-stored values.
- **Added:** config-entry migration (`minor_version` 2) that backfills a blank `app_filter_entity` from `watcher_entity` on any source that has an `app_ids` allow-list, repairing entries already affected.
- **Added:** labels for `app_filter_entity`, `app_ids`, and `bypass_app_ids` in `strings.json`/`translations/en.json` — these fields previously rendered unlabeled, which is how the filter entity got cleared in the first place. Hints now state that matching is exact and that an empty app list means "follow on any app, including video".
- **Added:** the system Status sensor exposes an `app_filters` attribute (per source: `app_ids`, effective `filter_entity`, `filtered`), so a disabled filter is visible in the UI instead of only in `.storage/core.config_entries`.
- **Fix:** per-source Follow Me switches were built from `entry.data["sources"]` (data-first), the opposite precedence from the coordinator and options flow. After a source was renamed in options, the switch was keyed to the old display name and governed nothing — `resolve_routing()` fell back to its `True` default, so that source's Follow Me could not be turned off. Now built from `coordinator.get_sources()`. **Note:** this changes the affected switch's entity id to match the current display name.
- **Docs:** corrected `_app_matches`' docstring, which claimed case-insensitive *substring* matching; it has always been exact equality against `app_id`/`app_name`. `Music` does not match `Apple Music` — use the full `app_id`.

### v0.5.2
- **Fix:** System options flow's "Add another source?" checkbox defaulted to `False`, so saving after editing just the first of several sources (the natural action) skipped straight to the Party Mode step with only that one source, which then overwrote `entry.options["sources"]` and silently dropped every other configured input. Reopening options afterward only showed that one surviving source, reading as if existing inputs had vanished. The checkbox now defaults to checked while unvisited existing sources remain, so a plain save walks through and keeps all of them. Added a "source X of Y" progress hint to the step description.

### v0.5.1
- **Fix:** `set_active(False)` cleared `_party_mode_active` *after* calling `async_set_updated_data()`, so the Party Mode switch's listeners refreshed while the flag was still `True` — turning the system off didn't visibly turn Party Mode off. Confirmed live: toggled system Active off, Party Mode switch stayed "on". Now clears the flag before notifying.

### v0.5.0
- **Change:** Party Mode redesigned — dropped AirPlay 2 grouping via `pyatv` (`pyatv_bridge.py` removed, `pyatv` requirement dropped) in favor of the simpler mechanism it needed all along: suspending a zone's ATV-exclusion gate so central audio keeps playing there instead of being cut off. The AirPlay grouping approach required MRP protocol credentials that none of this household's paired Apple TVs actually have, and HA's `apple_tv` integration's reconfigure flow offered no way to add them — confirmed directly against live `core.config_entries` data after four rounds of chasing pyatv API bugs (loop handling, credential protocol-key format, `OutputDevice` property/argument mismatches, wrong field names) that all turned out moot once the underlying MRP requirement was the real blocker.
- **Feat:** Party Mode (system and zone level) now clears automatically when the system's Active switch or a zone's Follow Me switch turns off, instead of staying stuck on. Both switches always start off after a restart — no longer `RestoreEntity`, since a stale "on" from before a restart shouldn't silently resume.
- **Change:** Zone-level Party Mode has no config beyond the switch itself now that target-ATV selection is gone — the "Zone Party Mode" options-flow step was removed.

### v0.4.4
- **Fix:** device matching in `group_atvs` compared against a non-existent `address` field — `pyatv.interface.OutputDevice` only has `identifier`/`name`/`volume`, confirmed by reading pyatv's source directly on the HA host. Also, HA's `apple_tv` config entries store the field as `identifiers` (plural, a list of MAC/UUID/MAC-without-colons formats), not the singular `identifier` this code was reading — so even the intended fix (matching by identifier) was reading a key that never existed, always producing `None`. Now reads `identifiers` and matches against all three formats. Also dropped an `identifier=` filter passed to `pyatv.scan()` that risked excluding the very device it was meant to find, since the wrong format could easily be picked.

### v0.4.3
- **Fix:** `pyatv_bridge.group_atvs`/`ungroup_atvs` misused pyatv's `Audio` interface — `output_devices` is a property returning the current list directly, not an async method (`TypeError: 'list' object is not callable`), and `set_output_devices` takes variadic `*devices`, not a single list argument (`TypeError: bad argument type for built-in operation` deep in pyatv's message builder). Now reads `output_devices` as a property and unpacks the selected devices with `*selected` (empty call to clear the group in `ungroup_atvs`). Confirmed against live HA system log — connection/credentials (fixed in v0.4.1/v0.4.2) now succeed; this was the next failure in the chain.

### v0.4.2
- **Fix:** `pyatv_bridge.connect_atv` looked up credential protocol keys by name (`Protocol[protocol.upper()]`), but HA's `apple_tv` config entries store them as numeric enum values (e.g. `"3"` for AirPlay). Every lookup raised `KeyError`, silently swallowed by a bare `except`, so no credentials were ever actually applied to the pyatv connection — leaving it unauthenticated and unable to expose the multi-room audio interface (`pyatv.exceptions.NotSupportedError: output_devices is not supported`, surfaced as `party_error`). Now converts by numeric value first, falls back to name lookup, and logs a warning instead of failing silently if a key is unrecognized.

### v0.4.1
- **Fix:** `pyatv_bridge.connect_atv` passed `loop=None` to `pyatv.scan()`/`pyatv.connect()`, which crashed (`AttributeError: 'NoneType' object has no attribute 'create_datagram_endpoint'`) instead of using the running event loop. This made every Party Mode connection attempt fail silently, which is why a zone's Party Mode switch would flip on and immediately back off. Now passes the actual running loop.

### v0.4.0
- **Feat:** Party Mode — groups Apple TVs into an AirPlay 2 multi-room set so local ATVs and HTD central zones can play together instead of the local ATV excluding the zone. New `switch.dynamic_central_audio_<system>_party_mode` (system, multi-select target ATVs) and `switch.dynamic_central_audio_<zone>_party_mode` (zone-level, targets this zone's own ATV as source). Auto-trigger is app-allowlisted (default AirPlay, Music) so a video app never starts a party. See [PARTY_MODE.md](PARTY_MODE.md).
- **Feat:** A zone's ATV exclusion is only bypassed during Party Mode if none of its exclusion rules use an `amp_switch` — avoids driving the same room's speakers from two amps simultaneously. Zones with an `amp_switch` keep their existing exclusion behavior and still get synced party audio through it once their ATV is grouped.
- **Feat:** New `sensor.dynamic_central_audio_<system>_party_mode_status` reports grouping status (`party_active`/`idle`/`grouping`/`party_error`); zone status sensor reasoning now shows a `(party mode)` suffix when following with the exclusion bypassed.
- **Feat:** `create_dashboard.py` now adds Party Mode controls to both the system card and every zone card (so it's reachable without navigating away from a zone), and groups zone cards by HA floor when the area/floor registry gives a confident name match, falling back to a flat "Zones" list otherwise.
- **Chore:** Requires `pyatv` (added to `manifest.json` requirements); reuses existing `apple_tv` integration pairings for credentials — no re-pairing needed.
- **Known limitation:** ATV-to-ATV sync is automatic via AirPlay 2's grouping protocol, but there is no mechanism to sync an HTD zone's own central-audio playback against the AirPlay group — expect a slight, uncorrected lag between the two when both are active in the same zone simultaneously.

### v0.3.18
- **Feat:** Manual zone power-on now bypasses occupancy detection and activates source routing. When a zone's media player is powered on from the dashboard while the room is unoccupied, the coordinator immediately detects the state change, cancels any pending deactivation timers, selects the active source, and sets volume — exactly as if the zone were occupied. Status reports `following: <source> (manual override)`. Disabling Follow Me powers the zone back off as normal.
- **Feat:** Zone coordinators now subscribe to their own media player's state changes. Manual power-on triggers an immediate coordinator refresh rather than waiting for the 60-second polling interval, preventing race conditions where a pending occupancy-deactivate timer could shut the zone back off before the coordinator detected the manual activation.
- **Feat:** Zone status sensor reasoning now surfaces a distinct `following (manual override)` message when a zone is active but unoccupied, showing source, base volume, and offset — replacing the previous "Will activate when occupancy detected" text that gave no indication the manual override was working.

### v0.3.17
- **Fix:** Zone and system options flows now read existing config from `entry.options` first (falling back to `entry.data`). Previously, re-editing a zone or system would show stale original setup values instead of the most recently saved settings, causing all edits after the first to appear to reset.

### v0.3.16
- **Fix:** ATV override state now reconciled from current HA states on startup. Previously, if an ATV was already playing when HA restarted, the zone would briefly activate central audio before the first state-change event re-established the override, causing both central audio and local audio to play simultaneously.

### v0.3.15
- **Fix:** Amp no longer activates on zone entry when the ATV is paused or stopped. Previously, walking into a room while the ATV was mid-restore-delay (paused, override still tracked) would turn the amp on for a device that wasn't playing.

### v0.3.14
- **Feat:** ATV exclusion rules now support `bypass_app_ids` — when the ATV is playing an app in this list (matched against `app_id` or `app_name`), the exclusion is skipped and central audio routes normally. Combine with a source-level app filter to make the Apple TV follow-me for music but take over local audio for video.

### v0.3.13
- **Feat:** App filter list now pre-populates with the entity's current `app_id` and `app_name` when editing an existing source — no need to look up bundle IDs manually
- **Fix:** `source_off_delay_seconds` no longer silently dropped when saving system options

### v0.3.12
- **Fix:** All `async_call_later` timer callbacks now use `@callback`-decorated methods instead of bare lambdas. HA 2025.x+ raises `RuntimeError` on plain lambda callbacks and silently drops the scheduled task, causing occupancy deactivation timers, source-stop timers, follow-me reset timers, and ATV restore-delay timers to never fire.

### v0.3.11
- **Fix:** ATV playing while zone is unoccupied no longer causes both central audio and ATV to play simultaneously when someone enters. Override is now always tracked immediately; amp and zone player actions are deferred until occupancy. When the room empties, the exclusion is only cleared for ATVs that have stopped — streaming ATVs keep their override so the amp re-enables correctly on next entry.

### v0.3.10
- **Feat:** Per-source app filter — optionally restrict a source to only trigger follow-me when a specified media player (e.g. an Apple TV) is showing certain apps. Configure an app filter entity and one or more app names or bundle IDs; leave blank to follow on any playback. App state changes trigger immediate re-evaluation.

### v0.3.9
- **Feat:** Amp-only zones — media player is now optional. Leave it blank to create a zone that manages only an amp switch via ATV exclusions, with no central audio routing. Useful when a local streaming device drives a dedicated amplifier with no whole-house zone to cut over.

### v0.3.8
- **Fix:** Occupancy deactivation now reliably clears zones stuck in ATV override. Previously, if `media_player.turn_off` had no effect on the device (e.g. an active AirPlay stream), `_atv_excluded_by` was never cleared and the zone stayed in `atv_override` indefinitely with the amp switch left on. New `_clear_atv_overrides()` path forcibly cancels restore timers, turns off amp switches, and clears the exclusion state without waiting for the device to report a stop.

### v0.3.6
- **Feat:** Follow-me 07:00 reset timer now survives HA restarts and integration reloads (re-scheduled on startup)

### v0.3.5
- **Feat:** Per-source follow-me switch — disable individual sources from triggering whole-house follow without removing config
- **Feat:** Restore delay applies to all restore conditions (not just `occupied`)

### v0.3.4
- **Feat:** Multi-device ATV exclusions — a single rule can list multiple ATV entities
- **Feat:** `all_stopped` restore condition — wait until every device in the rule has stopped

### v0.3.3
- **Feat:** Volume offset `number` entity per zone — persists across restarts, applied on top of source base volume
- **Feat:** AirPlay exception flag on ATV exclusion rules — AirPlay from the same device does not trigger override

### v0.3.2
- **Feat:** Amp switch support in ATV exclusion rules — turn on/off an external amp when local device takes over
- **Fix:** Restore delay timer now cancelled if device resumes playing before delay expires

### v0.3.1
- **Feat:** ATV exclusion with restore conditions (`any_stopped`, `occupied`) and configurable restore delay
- **Feat:** `reasoning` attribute on all status sensors

### v0.3.0
- Initial HACS-installable release: multi-zone follow-me, per-zone follow-me switch, occupancy gating, source priority
