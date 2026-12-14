"""Test discovery confirmation without requiring Home Assistant dependencies."""
import ast
import pathlib
import types
import unittest
from unittest.mock import AsyncMock, MagicMock


class ZeroconfTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_shows_form_before_fetch(self):
        source = pathlib.Path("custom_components/hitepro/config_flow.py").read_text()
        tree = ast.parse(source)
        flow = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "HiteProConfigFlow")
        methods = [node for node in flow.body if isinstance(node, ast.AsyncFunctionDef) and node.name in ("async_step_zeroconf", "async_step_zeroconf_confirm")]
        module = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0), *methods], type_ignores=[])
        namespace = {"_LOGGER": MagicMock(), "CONF_URL": "url", "CONF_API_KEY": "key",
                     "DEFAULT_URL": "default", "DEFAULT_API_KEY": "",
                     "vol": MagicMock(), "TextSelector": MagicMock(),
                     "TextSelectorConfig": MagicMock(), "TextSelectorType": MagicMock()}
        exec(compile(ast.fix_missing_locations(module), str(source), "exec"), namespace)
        obj = types.SimpleNamespace(context={}, async_set_unique_id=AsyncMock(),
                                    _abort_if_unique_id_configured=MagicMock(),
                                    async_show_form=MagicMock(return_value="form"),
                                    _async_fetch=AsyncMock())
        obj.async_step_zeroconf_confirm = types.MethodType(namespace["async_step_zeroconf_confirm"], obj)
        result = await namespace["async_step_zeroconf"](obj, types.SimpleNamespace(host="gateway.local", port=80, properties={}))
        self.assertEqual(result, "form")
        obj._async_fetch.assert_not_awaited()
        self.assertEqual(obj.async_show_form.call_args.kwargs["description_placeholders"]["url"], "http://gateway.local:80/mqtt")


if __name__ == "__main__":
    unittest.main()
