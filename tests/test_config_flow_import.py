"""Verify config flow imports without a runtime Zeroconf type dependency."""
import builtins
import pathlib
import unittest
from unittest.mock import MagicMock, patch


class ConfigFlowImportTests(unittest.TestCase):
    def test_import_with_zeroconf_type_unavailable(self):
        source = pathlib.Path("custom_components/hitepro/config_flow.py").read_text()
        original_import = builtins.__import__

        class ConfigFlow:
            def __init_subclass__(cls, **kwargs):
                super().__init_subclass__()

        fake_module = MagicMock()
        fake_module.config_entries = MagicMock(ConfigFlow=ConfigFlow, OptionsFlow=object)
        fake_module.callback = lambda func: func

        def import_module(name, globals=None, locals=None, fromlist=(), level=0):
            if "zeroconf" in name:
                raise ImportError("ZeroconfServiceInfo is unavailable")
            if level or name.startswith("homeassistant") or name in ("aiohttp", "voluptuous"):
                return fake_module
            return original_import(name, globals, locals, fromlist, level)

        namespace = {"__name__": "custom_components.hitepro.config_flow", "__package__": "custom_components.hitepro"}
        with patch("builtins.__import__", side_effect=import_module):
            exec(compile(source, "config_flow.py", "exec"), namespace)
        flow = namespace["HiteProConfigFlow"]
        self.assertEqual(flow.async_step_zeroconf.__annotations__["discovery_info"], "ZeroconfServiceInfo")


if __name__ == "__main__":
    unittest.main()
