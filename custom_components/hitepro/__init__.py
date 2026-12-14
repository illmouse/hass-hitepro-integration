from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from .const import CONF_API_KEY, CONF_LIGHT_DEVICES, CONF_URL, DEFAULT_SCAN_INTERVAL, DOMAIN, SERVICE_REFRESH
from .discovery import (
    HiteEntity,
    async_publish_discovery,
    async_remove_discovery,
    async_remove_discovery_topics,
    async_trigger_reload,
    build_entities,
    build_gateway_entity,
    build_legacy_cleanup_entities,
    parse_hitepro_js,
)

from .discovery import CLEANUP_VERSION

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[str] = []


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    saved = await store.async_load() or {}
    hass.data[DOMAIN][entry.entry_id] = {
        "entities": [], "topics": set(saved.get("topics", [])),
        "store": store, "unsub": None, "cleanup_version": 0,
        "lock": asyncio.Lock(), "tasks": set(), "active": True,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def handle_refresh(call: ServiceCall) -> None:
        for entry_item in hass.config_entries.async_entries(DOMAIN):
            await _async_refresh_entry(hass, entry_item)

    hass.services.async_register(DOMAIN, SERVICE_REFRESH, handle_refresh)

    _start_refresh_timer(hass, entry)

    data = hass.data[DOMAIN][entry.entry_id]

    @callback
    def _started(_hass: HomeAssistant) -> None:
        if data["active"]:
            hass.async_create_task(_async_refresh_entry(hass, entry, data))

    entry.async_on_unload(async_at_started(hass, _started))

    entry.async_on_unload(
        entry.add_update_listener(_async_options_updated)
    )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    data = hass.data[DOMAIN].get(entry.entry_id)
    if data:
        data["active"] = False
        if data["unsub"]:
            data["unsub"]()
        tasks = list(data["tasks"])
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    elif data:
        data["active"] = True
        _start_refresh_timer(hass, entry)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    saved = await store.async_load()
    if saved is None:
        _LOGGER.warning(
            "No saved HiTE PRO discovery inventory; retained configs from an older "
            "version cannot be removed automatically until a successful refresh"
        )
        return
    await async_remove_discovery_topics(hass, saved.get("topics", []))
    await store.async_remove()


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    _start_refresh_timer(hass, entry)


def _start_refresh_timer(hass: HomeAssistant, entry: ConfigEntry) -> None:
    data = hass.data[DOMAIN].get(entry.entry_id, {})
    unsub = data.get("unsub")
    if unsub:
        unsub()

    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    _LOGGER.info("Starting refresh timer for %s, interval=%ds", entry.entry_id, scan_interval)

    async def _timer_callback(_now):
        _LOGGER.info("Timer fired for %s", entry.entry_id)
        await _async_refresh_entry(hass, entry, data)

    unsub = async_track_time_interval(
        hass,
        _timer_callback,
        timedelta(seconds=scan_interval),
    )
    hass.data[DOMAIN][entry.entry_id]["unsub"] = unsub


async def _async_refresh_entry(
    hass: HomeAssistant, entry: ConfigEntry, expected_data: dict | None = None
) -> None:
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not data or not data["active"] or (expected_data is not None and data is not expected_data):
        return
    task = asyncio.current_task()
    data["tasks"].add(task)
    try:
        async with data["lock"]:
            if data["active"]:
                await _async_refresh_locked(hass, entry, data)
    finally:
        data["tasks"].discard(task)


async def _async_refresh_locked(hass: HomeAssistant, entry: ConfigEntry, data_store: dict) -> None:
    _LOGGER.info("Refreshing entry %s", entry.entry_id)
    url: str = entry.data.get(CONF_URL, "")
    api_key: str = entry.data.get(CONF_API_KEY, "")

    try:
        config_text = await _async_fetch_config(hass, url, api_key)
    except Exception as err:
        _LOGGER.error("Failed to fetch HiTE PRO config (%s)", type(err).__name__)
        return

    try:
        data = parse_hitepro_js(config_text)
    except Exception as err:
        _LOGGER.error("Failed to parse HiTE PRO config (%s)", type(err).__name__)
        return

    cells = data.get("cells") if isinstance(data, dict) else None
    if not isinstance(cells, dict) or not cells or any(
        not isinstance(control_id, str) or not control_id or not isinstance(cell, dict) or not cell
        for control_id, cell in cells.items()
    ):
        _LOGGER.warning("Ignoring HiTE PRO config with missing, empty, or malformed cells")
        return
    url: str = entry.data.get(CONF_URL, "")
    light_devices: list[str] = entry.options.get(CONF_LIGHT_DEVICES, [])
    new_entities = build_entities(cells, light_devices=light_devices)
    gateway_entity = build_gateway_entity(url)
    new_entities.append(gateway_entity)

    old_entities: list[HiteEntity] = data_store.get("entities", [])
    old_ids = {(e.domain, e.object_id) for e in old_entities}
    new_ids = {(e.domain, e.object_id) for e in new_entities}

    removed = [e for e in old_entities if (e.domain, e.object_id) not in new_ids]
    cleanup_entities: list[HiteEntity] = []
    current_version = data_store.get("cleanup_version", 0)
    if current_version < CLEANUP_VERSION:
        cleanup_entities = build_legacy_cleanup_entities(cells, light_devices=light_devices)
        cleanup_entities = [e for e in cleanup_entities if (e.domain, e.object_id) not in new_ids]

    new_topics = {f"homeassistant/{e.domain}/{e.object_id}/config" for e in new_entities}
    old_topics = data_store["topics"]
    # Persist the union before publishing so interrupted refreshes remain removable.
    pending_topics = old_topics | new_topics
    await data_store["store"].async_save({"topics": sorted(pending_topics)})
    data_store["topics"] = pending_topics
    await async_remove_discovery_topics(hass, old_topics - new_topics)

    if cleanup_entities:
        await async_remove_discovery(hass, cleanup_entities)

    await async_publish_discovery(hass, new_entities)
    await data_store["store"].async_save({"topics": sorted(new_topics)})
    data_store["topics"] = new_topics

    if hass.is_running:
        await async_trigger_reload(hass)

    hass.data[DOMAIN][entry.entry_id]["entities"] = new_entities
    if cleanup_entities:
        hass.data[DOMAIN][entry.entry_id]["cleanup_version"] = CLEANUP_VERSION
    _LOGGER.info(
        "HiTE PRO refreshed: %d entities (%d added, %d removed, %d legacy cleaned)",
        len(new_entities),
        len(new_ids - old_ids),
        len(removed),
        len(cleanup_entities),
    )


async def _async_fetch_config(hass: HomeAssistant, url: str, api_key: str) -> str:
    session = async_get_clientsession(hass)
    timeout = aiohttp.ClientTimeout(total=15)
    async with session.get(
        url, params={"key": api_key} if api_key else None, timeout=timeout
    ) as resp:
        resp.raise_for_status()
        return await resp.text()
