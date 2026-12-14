"""Focused lifecycle tests runnable without a Home Assistant installation."""
import asyncio
import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, MagicMock, patch


def install_stubs():
    for name in ("homeassistant", "homeassistant.config_entries", "homeassistant.const",
                 "homeassistant.core", "homeassistant.helpers",
                 "homeassistant.helpers.aiohttp_client", "homeassistant.helpers.event",
                 "homeassistant.helpers.start", "homeassistant.helpers.storage", "aiohttp"):
        sys.modules.setdefault(name, types.ModuleType(name))
    sys.modules["homeassistant.config_entries"].ConfigEntry = object
    sys.modules["homeassistant.const"].CONF_SCAN_INTERVAL = "scan_interval"
    core = sys.modules["homeassistant.core"]
    core.HomeAssistant = core.ServiceCall = object
    core.callback = lambda func: func
    sys.modules["homeassistant.helpers.aiohttp_client"].async_get_clientsession = MagicMock()
    event = sys.modules["homeassistant.helpers.event"]
    sys.modules["homeassistant.helpers.start"].async_at_started = MagicMock(return_value=lambda: None)
    event.async_track_time_interval = MagicMock(return_value=lambda: None)
    sys.modules["homeassistant.helpers.storage"].Store = MagicMock()


install_stubs()
integration = importlib.import_module("custom_components.hitepro")


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entry = MagicMock(entry_id="entry", data={}, options={})
        self.hass = MagicMock()
        self.hass.data = {}
        self.hass.is_running = False
        self.hass.config_entries.async_forward_entry_setups = AsyncMock()
        self.hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
        self.store = MagicMock()
        self.store.async_load = AsyncMock(return_value={"topics": ["homeassistant/switch/old/config"]})
        self.store.async_save = AsyncMock()
        self.store.async_remove = AsyncMock()
        self.patch_store = patch.object(integration, "Store", return_value=self.store)
        self.patch_store.start()
        self.addCleanup(self.patch_store.stop)

    async def test_unload_preserves_and_remove_uses_saved_topics(self):
        with patch.object(integration, "async_remove_discovery_topics", new_callable=AsyncMock) as remove:
            await integration.async_setup_entry(self.hass, self.entry)
            await integration.async_unload_entry(self.hass, self.entry)
            remove.assert_not_awaited()
            await integration.async_remove_entry(self.hass, self.entry)
            remove.assert_awaited_once_with(self.hass, ["homeassistant/switch/old/config"])
            self.store.async_remove.assert_awaited_once()

    async def test_missing_legacy_inventory_warns(self):
        self.store.async_load.return_value = None
        with self.assertLogs(integration.__name__, level="WARNING"):
            await integration.async_remove_entry(self.hass, self.entry)
        self.store.async_remove.assert_not_awaited()

    async def test_journal_precedes_publication_and_survives_failure(self):
        await integration.async_setup_entry(self.hass, self.entry)
        entity = types.SimpleNamespace(domain="switch", object_id="new")
        with patch.object(integration, "_async_fetch_config", new_callable=AsyncMock, return_value="x"), \
             patch.object(integration, "parse_hitepro_js", return_value={"cells": {"device": {"type": "switch"}}}), \
             patch.object(integration, "build_entities", return_value=[]), \
             patch.object(integration, "build_gateway_entity", return_value=entity), \
             patch.object(integration, "build_legacy_cleanup_entities", return_value=[]), \
             patch.object(integration, "async_remove_discovery_topics", new_callable=AsyncMock), \
             patch.object(integration, "async_publish_discovery", new_callable=AsyncMock, side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                await integration._async_refresh_entry(self.hass, self.entry)
        self.store.async_save.assert_awaited_once_with({"topics": ["homeassistant/switch/new/config", "homeassistant/switch/old/config"]})

    async def test_incomplete_configs_leave_discovery_and_inventory_untouched(self):
        await integration.async_setup_entry(self.hass, self.entry)
        state = self.hass.data[integration.DOMAIN][self.entry.entry_id]
        old_entity = types.SimpleNamespace(domain="switch", object_id="old")
        state["entities"] = [old_entity]
        original_topics = state["topics"].copy()
        responses = (
            "not a gateway config",
            "defineVirtualDevice('hite-pro', {})",
            "defineVirtualDevice('hite-pro', {cells: {}})",
            "defineVirtualDevice('hite-pro', {cells: null})",
            "defineVirtualDevice('hite-pro', {cells: []})",
            "defineVirtualDevice('hite-pro', {cells: {device: null}})",
            "defineVirtualDevice('hite-pro', {cells: {device: {}}})",
            "defineVirtualDevice('hite-pro', {cells: {device: {type: 'switch'}, bad: null}})",
        )
        with patch.object(integration, "_async_fetch_config", new_callable=AsyncMock) as fetch, \
             patch.object(integration, "async_remove_discovery_topics", new_callable=AsyncMock) as remove_topics, \
             patch.object(integration, "async_remove_discovery", new_callable=AsyncMock) as remove_legacy, \
             patch.object(integration, "async_publish_discovery", new_callable=AsyncMock) as publish, \
             patch.object(integration, "async_trigger_reload", new_callable=AsyncMock) as reload:
            for response in responses:
                with self.subTest(response=response):
                    fetch.return_value = response
                    await integration._async_refresh_entry(self.hass, self.entry)
                    self.assertEqual(state["topics"], original_topics)
                    self.assertEqual(state["entities"], [old_entity])
                    self.assertEqual(state["cleanup_version"], 0)
            remove_topics.assert_not_awaited()
            remove_legacy.assert_not_awaited()
            publish.assert_not_awaited()
            reload.assert_not_awaited()
            self.store.async_save.assert_not_awaited()

    async def test_valid_config_still_removes_obsolete_topics(self):
        await integration.async_setup_entry(self.hass, self.entry)
        response = "defineVirtualDevice('hite-pro', {cells: {device: {type: 'switch'}}})"
        with patch.object(integration, "_async_fetch_config", new_callable=AsyncMock, return_value=response), \
             patch.object(integration, "async_remove_discovery_topics", new_callable=AsyncMock) as remove, \
             patch.object(integration, "async_publish_discovery", new_callable=AsyncMock) as publish:
            await integration._async_refresh_entry(self.hass, self.entry)
        remove.assert_awaited_once_with(self.hass, {"homeassistant/switch/old/config"})
        publish.assert_awaited_once()
        self.assertNotIn("homeassistant/switch/old/config",
                         self.hass.data[integration.DOMAIN][self.entry.entry_id]["topics"])
        self.assertEqual(self.store.async_save.await_count, 2)

    async def test_unload_cancels_active_refresh(self):
        await integration.async_setup_entry(self.hass, self.entry)
        entered = asyncio.Event()
        async def fetch(*args):
            entered.set()
            await asyncio.Event().wait()
        with patch.object(integration, "_async_fetch_config", side_effect=fetch):
            task = asyncio.create_task(integration._async_refresh_entry(self.hass, self.entry))
            await entered.wait()
            await integration.async_unload_entry(self.hass, self.entry)
            self.assertTrue(task.cancelled())


if __name__ == "__main__":
    unittest.main()
