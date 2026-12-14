# Changelog

## 1.3.3 (2026-12-14)

### Changed

- Preserve MQTT discovery configurations when the integration is unloaded or reloaded, and persist the discovery topic inventory for cleanup when the integration is removed.
- Schedule the first gateway refresh after Home Assistant starts, without blocking startup.
- Require confirmation before connecting to a gateway discovered through Zeroconf.

### Fixed

- Journal discovery topics before publishing so interrupted refreshes remain eligible for cleanup.
- Reject missing, empty, or malformed gateway control collections rather than removing discovery configurations based on an incomplete response.
- Avoid a runtime Zeroconf import that is unavailable on older Home Assistant versions.

### Limitations

- Existing installations have no historical topic inventory until their first refresh; discovery topics absent from that refresh cannot be reconstructed automatically.
- An empty gateway control collection is ignored as a safety precaution, so deleting the final control does not automatically remove old discovery configurations.
- The gateway state refresh is a request, not a guarantee of current device state. The request can race MQTT entity subscriptions; non-retained state responses may be missed until the next refresh. Verify state synchronization on your hardware after restarting Home Assistant.

## 1.3.2 (2026-12-11)

### Fixed

- Defer gateway fetching and MQTT discovery to the configured refresh timer instead of delaying startup. Request gateway states on the first refresh once HA is running.
- Verify HTTPS certificates using Home Assistant shared HTTP sessions.
- Encode API keys as query parameters in gateway requests.
- Mask API keys in the manual, discovered gateway, and options forms with password selectors.
- Log only exception types for fetch, parse, and unexpected flow errors to prevent API key leaks through URLs or tracebacks.

## 1.3.0 (2026-12-03)

### Changed

- Added MQTT and gateway setup documentation and screenshots.
- Updated HACS and Home Assistant metadata and validation workflows.
- Set the minimum Home Assistant version to 2024.1.0.

## 1.2.1 (2026-08-23)

### Fixed

- **Pushbutton events never firing**: The `event`-domain `value_template` for pushbutton controls rendered a bare `press`/`release` word, but Home Assistant's MQTT event platform requires the templated payload to be JSON with an `event_type` key. Every message was silently discarded as invalid JSON, so `event.*` pushbutton entities stayed stuck on `unknown` forever regardless of real button presses. The template now renders `{"event_type": "press"}` / `{"event_type": "release"}`.

## 1.2.0 (2026-08-17)

### Added

- **Smart RGBW light discovery**: Paired `*_rgb` and `*_brightness` controls are now combined into a single MQTT light entity with both color and brightness control. RGB format is translated between HiTE PRO (`R;G;B`) and Home Assistant (`R,G,B`) automatically.
- **Pushbutton → event entities**: Pushbutton controls are now mapped to MQTT event entities (device class: `button`) with `press`/`release` event types, replacing the previous binary sensor mapping.
- **Relay-Drive → button entities**: `Relay-Drive_*_open` and `Relay-Drive_*_close` controls are now mapped to button entities (Открыть/Закрыть) with a synthetic Stop button that sends `0` to halt motion.
- **Window/окно binary sensor device class**: Windows are now recognized alongside doors.
- **Smart Motion, Smart Water, Checker, power device classes**: Binary sensors now get correct device classes (`motion`, `moisture`, `opening`, `problem`) based on control ID prefix.
- **Illumination percentage sensors**: Text controls with values like `0%` matching illumination keywords are now mapped as numeric measurement sensors with `%` unit.
- **`state_class: measurement`** added to temperature and humidity sensors for long-term statistics.
- **Versioned legacy cleanup**: On upgrade, stale retained MQTT discovery configs for old split RGB lights, old pushbutton binary sensors, and old Relay-Drive switches are automatically removed once. Uses integer `CLEANUP_VERSION` for future-proof migration.

### Changed

- **Entity comparison** now uses `(domain, object_id)` tuples, correctly detecting domain migrations (e.g. pushbutton: binary_sensor → event).
- **Binary sensor default device class** changed from always-`safety` to `None` — only set `device_class` when a keyword match is found.
- **`_slugify`** now falls back to `"entity"` instead of returning empty strings for non-Latin titles.
- **Illumination detection** uses strict `^\d+%$` regex to avoid creating spurious sensors from non-numeric text values.

### Fixed

- **Dimmable light state**: `state_value_template` returned `ON`/`OFF`
  while `payload_on`/`payload_off` held the numeric device values, so the
  rendered state never matched and dimmers stayed `unknown`. The template
  now emits the exact payload strings. Affects `range` controls and
  combined RGB+brightness lights.
- **Post-startup state**: Skip gateway Reload on first load (states arrive before MQTT is ready). Periodic refreshes trigger Reload correctly, so states populate within one refresh cycle after HA restart.

## 1.1.0 (2026-05-27)

- Add light_devices option to override switch→light

## 1.0.1 (2026-05-17)

- Only trigger gateway reload when entities change

## 1.0.0 (2026-05-17)

- Initial public release