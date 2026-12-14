# HiTE PRO Home Assistant Integration

[![GitHub Release][releases-shield]][releases]
[![Project Maintenance][maintenance-shield]][user_profile]

> **Note:** The maintainer does not have access to all varieties of HiTE PRO devices. Only some device types have been tested and confirmed working. If your device is not supported, please share your gateway configuration and report bugs via [Issues](https://github.com/illmouse/hass-hitepro-integration/issues) — I will review them and test when time permits. Pull requests are also welcome and will be reviewed.

Can discover HiTE PRO gateways via mDNS and create their devices as MQTT entities in Home Assistant.

## How It Works

1. **Gateway setup**: Discover a matching gateway via mDNS when available, or enter its URL manually
2. Fetches device configuration from the gateway's HTTP API
3. Parses the `defineVirtualDevice()` config
4. Publishes MQTT Auto-Discovery payloads to HA's broker
5. HA's built-in MQTT integration creates switches, lights, sensors, and binary sensors
6. State flows directly: **Gateway → MQTT Broker → Home Assistant** (no middleman)

## Prerequisites

- The **MQTT** integration configured — the broker must be shared with your HiTE PRO gateway
- The **Zeroconf** integration enabled for automatic discovery; it is optional for manual setup

## Set Up MQTT

Home Assistant and the HiTE PRO gateway must connect to the **same MQTT broker**. If you already have a broker and the MQTT integration configured, create a separate broker login for the gateway and continue to [Configure the HiTE PRO App](#configure-the-hite-pro-app).

1. In Home Assistant, go to **Settings → Devices & Services → Add Integration**, select **MQTT**, and follow the prompts. When offered, install the official **Mosquitto broker** app. Apps require a Home Assistant installation that supports them; otherwise, use an existing compatible broker.
2. In Home Assistant, go to **Settings → People → Users** and create a dedicated user with a strong password for the gateway. If the Users tab is not visible, enable **Advanced Mode** in your Home Assistant profile. Do not use the reserved usernames `homeassistant` or `addons`. The official Mosquitto broker app accepts Home Assistant users automatically; no additional broker login configuration is needed.
3. Note the broker's LAN address and MQTT port (normally `1883`). If Mosquitto runs on Home Assistant, use the Home Assistant host's LAN IP address, not `localhost` or the internal app hostname. Make sure the gateway can reach that address and port.
4. Check that the **MQTT** integration is connected to that broker in **Settings → Devices & Services**.

See the official [Home Assistant MQTT documentation](https://www.home-assistant.io/integrations/mqtt/) and the [Mosquitto broker app documentation](https://github.com/home-assistant/addons/blob/master/mosquitto/DOCS.md) for broker installation, user authentication, and troubleshooting. Port `1883` normally uses unencrypted MQTT; restrict access to a trusted network and do not expose it to the internet.

## Configure the HiTE PRO App

1. Open the HiTE PRO app and select **Settings → Integrations** under **Server settings**.

2. Select **Set** or **Change** next to **Wiren Board**. Despite the name, this is the MQTT connection used by the gateway.
3. Enter the broker details and select **Save**:
   - **Server address**: the broker's LAN IP address or hostname reachable from the gateway (not a URL).
   - **Port**: the broker's MQTT port, normally `1883`.
   - **Login** and **Password**: the dedicated broker credentials created above.

4. Return to **Integrations**. The **Wiren Board** card displays a URL like `https://gateway.example/mqtt/?key=YOUR_API_KEY`. Keep this URL and key private.

5. For the Home Assistant integration, split this address into two fields: **Gateway URL** is the part before `?key=` (for example `https://gateway.example/mqtt/`), and **API Key** is only the value after `?key=`. Do not enter the entire URL in the API key field or include the query string in the gateway URL. A local gateway URL such as `http://192.168.x.x/mqtt/` can also be used if reachable from Home Assistant.

| Setup screenshots ||
|---|---|
| <img src="img/Screenshot_20261203-165857_HiTE%20PRO.png" alt="HiTE PRO server settings with the Integrations option" width="200"> | <img src="img/Screenshot_20261203-165913_HiTE%20PRO.png" alt="Wiren Board MQTT server address, port, login, and password settings" width="200"> |
| <img src="img/Screenshot_20261203-165906_HiTE%20PRO.png" alt="Wiren Board integration and redacted gateway URL" width="200"> | |

The API key is separate from the MQTT login and password. The URL is used to fetch the gateway configuration; MQTT carries device states and commands.

The URL displayed by the app uses the vendor's remote address: if you use it as-is, Home Assistant fetches the gateway configuration through the vendor's servers and requires internet access. For local access, use the gateway's LAN address or mDNS hostname instead, keeping the `/mqtt/` path and the same API key. Home Assistant can also discover the gateway automatically via mDNS and prefill its local address (see [Automatic discovery](#automatic-mdns-discovery)). The local address must be reachable from Home Assistant.

## Installation

### Marketplace / HACS Catalog

Open Marketplace or [HACS][hacs-download], search for **HiTE PRO**, select it, and choose **Download**. Restart Home Assistant after installation. If it does not appear yet, refresh the catalog or use the custom repository method below.

### Custom Repository

[![Open HiTE PRO in HACS or Marketplace][hacs-repository-badge]][hacs-repository]

If HiTE PRO is not in the catalog, add it as a custom repository:

1. Install [HACS][hacs-download] if needed, or open Marketplace if it is available in your Home Assistant version.
2. Open [HiTE PRO in Marketplace or HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=illmouse&repository=hass-hitepro-integration&category=integration), or add `https://github.com/illmouse/hass-hitepro-integration` under **Custom repositories** with category **Integration**.
3. Search for **HiTE PRO** and select **Download**.
4. Restart Home Assistant.

### Manual

1. Download or clone this repository
2. Copy the `custom_components/hitepro/` directory to your HA config:
   ```
   /config/custom_components/hitepro/
   ```
3. Restart Home Assistant

## Configuration

### Automatic (mDNS Discovery)

Automatic discovery requires Zeroconf, working mDNS between Home Assistant and the gateway, and a gateway advertising a matching service. If discovery succeeds:

1. Go to **Settings → Devices & Services**
2. A **"HiTE PRO Gateway"** discovery card will appear
3. Click **Configure** → review the discovered URL, enter the API key from the HiTE PRO app → **Submit**

The integration matches `_hitepro._tcp.local.` services with `model=hitepro-gateway` or `_http._tcp.local.` services named `hitepro*`. Discovery prefills a local gateway URL using the discovered host and port; enter the API key from the app. If discovery is unavailable, enter a reachable gateway URL manually.

### Manual

[![Add Integration][add-integration-badge]][add-integration]

1. Click the button above, or go to **Settings → Devices & Services → Add Integration**
2. Search for **"HiTE PRO"**
3. Enter your gateway URL and API key:
   - **Gateway URL**: `http://192.168.x.x/mqtt/` (LAN) or your remote URL
   - **API Key**: The value after `?key=` in the Wiren Board URL shown in the HiTE PRO app
4. Click **Submit** — the integration validates the connection before saving

## Switches vs Lights

By default, all relay channels are created as **switches** in Home Assistant. You can configure specific channels to appear as **lights** instead:

1. Go to **Settings → Devices & Services → HiTE PRO → Configure**
2. The **Light devices** dropdown lists all switch-type channels fetched from your gateway
3. Select the channels that control lights (e.g. `Relay-4S_9F4CAE93_1`)
4. Click **Submit** — the integration will recreate those entities as MQTT lights

Lights created this way support on/off commands. For brightness and color control, use `range` (dimmer) and `rgb` (RGBW) controls which are automatically discovered as lights. To revert a light back to a switch, simply deselect it from the list.

## Auto-Refresh

- Devices are refreshed every **5 minutes** by default (minimum 60 seconds)
- Change the interval in **Settings → Devices & Services → HiTE PRO → Configure**
- Manual refresh: call the `hitepro.refresh_devices` service

## Device Mapping

| HiTE PRO Type | Home Assistant Domain | Example |
|---|---|---|
| `switch` | `mqtt.switch` | Relay |
| `range` | `mqtt.light` | Dimmer (brightness) |
| `temperature` | `mqtt.sensor` | Smart-Air temperature |
| `rel_humidity` | `mqtt.sensor` | Smart-Air humidity |
| `alarm` | `mqtt.binary_sensor` | Door, window, motion, leak |
| `pushbutton` | `mqtt.event` | Button press/release events |
| `text` | `mqtt.sensor` | Illumination % |
| `rgb` | `mqtt.light` | RGBW controller (paired with `*_brightness`) |
| `Relay-Drive` | `mqtt.button` | Open / Close / Stop |

## MQTT Topics

State and commands follow Wiren Board convention:

- **State**: `/devices/hite-pro/controls/{control_id}`
- **Command**: `/devices/hite-pro/controls/{control_id}/on`
- **Discovery**: `homeassistant/{domain}/{entity_id}/config`

## Known Limitations

### Device states after Home Assistant restart

The integration schedules a gateway refresh after Home Assistant starts and requests current states via the gateway Reload control. Discovery configurations are retained separately from device states; retained state messages may be stale until the gateway publishes current values. State synchronization depends on gateway and MQTT availability and is not guaranteed. A state response can arrive before newly discovered entities have subscribed, leaving non-retained states unknown or stale until a later refresh. Verify state against the physical device if in doubt.

Call `hitepro.refresh_devices` to request another refresh. An empty control collection is ignored to avoid deleting discovery configurations from an incomplete gateway response. Consequently, deleting the last gateway control does not automatically clear its discovery configuration.

When upgrading, historical discovery topics absent from the first new refresh cannot be reconstructed automatically. Removing the integration before a successful refresh may leave retained discovery configurations from earlier versions.

## Troubleshooting

Enable debug logging:

[![Logging service][ha-service-badge]][ha-service]

On the entry page, paste:

```yaml
service: logger.set_level
data:
  custom_components.hitepro: debug
```

Then check the logs:

[![Home Assistant Logs][ha-logs-badge]][ha-logs]

## Removing the Integration

1. Go to **Settings → Devices & Services**
2. Click the three-dot menu on the HiTE PRO card → **Delete**
3. The integration removes retained MQTT discovery topics in its saved inventory. Historical or legacy topics missing from that inventory may remain and require manual removal from the broker.

## Files

```
custom_components/hitepro/
├── __init__.py          # Setup, refresh, service handler
├── config_flow.py       # Config, zeroconf discovery & options flow
├── const.py             # Constants
├── discovery.py         # Config parser & MQTT discovery
├── brand/
│   └── icon.png         # Integration icon
├── manifest.json        # Integration metadata (zeroconf, dependencies)
├── services.yaml        # Service definitions
├── strings.json         # UI strings
└── translations/
    ├── en.json           # English translations
    └── ru.json           # Russian translations
```

[add-integration]: https://my.home-assistant.io/redirect/config_flow_start/?domain=hitepro
[add-integration-badge]: https://my.home-assistant.io/badges/config_flow_start.svg
[hacs-repository]: https://my.home-assistant.io/redirect/hacs_repository/?owner=illmouse&repository=hass-hitepro-integration&category=integration
[hacs-repository-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[hacs-download]: https://hacs.xyz/docs/setup/download
[ha-logs]: https://my.home-assistant.io/redirect/logs
[ha-logs-badge]: https://my.home-assistant.io/badges/logs.svg
[ha-service]: https://my.home-assistant.io/redirect/developer_call_service/?service=logger.set_level
[ha-service-badge]: https://my.home-assistant.io/badges/developer_call_service.svg
[maintenance-shield]: https://img.shields.io/badge/maintained-yes-green.svg?style=flat
[releases-shield]: https://img.shields.io/github/release/illmouse/hass-hitepro-integration.svg?style=flat
[releases]: https://github.com/illmouse/hass-hitepro-integration/releases
[user_profile]: https://github.com/illmouse