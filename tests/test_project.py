"""Tests for the template tooling and the import-safe add-on modules."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
import zipfile
from unittest.mock import patch
from datetime import datetime
from pathlib import Path

import anki_stubs

manager = anki_stubs.install()
ROOT = anki_stubs.ROOT
AQ = sys.modules["aqt"]

# Load submodules without executing addon/__init__.py startup.
package = types.ModuleType("addon")
package.__path__ = [str(ROOT / "addon")]
sys.modules["addon"] = package


def load(name: str, path: Path | None = None):
    full = f"addon.{name}"
    source = path or (ROOT / "addon" / f"{name}.py")
    spec = importlib.util.spec_from_file_location(full, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[full] = module
    spec.loader.exec_module(module)
    return module


import bump  # noqa: E402
import make_ankiaddon as packaging  # noqa: E402
import scaffold  # noqa: E402

constants = load("constants")
config = load("config")
config_io = load("config_io")
logger_mod = load("logger")
browser_hooks = load("browser_hooks")

ui_package = types.ModuleType("addon.config_ui")
ui_package.__path__ = [str(ROOT / "addon" / "config_ui")]
ui_package.ADDON_PACKAGE = constants.ADDON_PACKAGE
sys.modules["addon.config_ui"] = ui_package
main_dialog = load("config_ui.main_dialog", ROOT / "addon" / "config_ui" / "main_dialog.py")


class TestBump(unittest.TestCase):
    def test_increment_rules(self):
        self.assertEqual(bump.increment_version("1.2.3", "patch"), "1.2.4")
        self.assertEqual(bump.increment_version("1.2.3", "minor"), "1.3")
        self.assertEqual(bump.increment_version("1.2.3", "major"), "2.0")
        self.assertEqual(bump.increment_version("1.2", "patch"), "1.2.1")
        self.assertEqual(bump.increment_version("1.2.3", "3.0.0"), "3.0.0")

    def test_sync_and_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifest.json").write_text(
                json.dumps({"name": "X", "package": "x", "version": "0.1.0", "human_version": "0.1.0"}),
                encoding="utf-8",
            )
            bump.sync_version("2.1.0", root)
            self.assertEqual((root / "VERSION").read_text(encoding="utf-8").strip(), "2.1.0")
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["version"], "2.1.0")
            self.assertEqual(manifest["human_version"], "2.1.0")
            self.assertEqual(bump.read_current_version(root), "2.1.0")

    def test_invalid_version_rejected(self):
        with self.assertRaises(ValueError):
            bump.validate_version("v1.2")


class TestPackaging(unittest.TestCase):
    def test_artifact_names(self):
        zip_name, final = packaging.artifact_names("qscroller_touch_scroll", "1.0.0", datetime(2026, 1, 2, 3, 4))
        self.assertEqual(zip_name, "qscroller_touch_scroll_v1.0.0_202601020304.zip")
        self.assertEqual(final, "qscroller_touch_scroll_v1.0.0_202601020304.ankiaddon")

    def test_gitignore_filtering(self):
        root = Path("/project")
        patterns = ["__pycache__/", "addon/meta.json", "addon/meta.json.bak*"]
        self.assertTrue(packaging.is_ignored(root / "addon" / "meta.json", root, patterns))
        self.assertTrue(packaging.is_ignored(root / "addon" / "meta.json.bak.1", root, patterns))
        self.assertFalse(packaging.is_ignored(root / "addon" / "config.json", root, patterns))

    def test_runtime_metadata_is_never_shipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            addon = root / "addon"
            addon.mkdir()
            (addon / "manifest.json").write_text(
                json.dumps({"name": "X", "package": "x", "version": "1.2.3"}),
                encoding="utf-8",
            )
            (addon / "__init__.py").write_text("", encoding="utf-8")
            (addon / "config.json").write_text("{}", encoding="utf-8")
            for filename in ("meta.json", "meta.json.bak", "meta.json.bak.1"):
                (addon / filename).write_text("private", encoding="utf-8")
            with patch.object(packaging, "__file__", str(root / "make_ankiaddon.py")):
                self.assertEqual(packaging.create_ankiaddon("1.2.3"), 0)
            package = next(root.glob("*.ankiaddon"))
            names = zipfile.ZipFile(package).namelist()
            self.assertIn("__init__.py", names)
            self.assertIn("config.json", names)
            self.assertFalse(any("meta.json" in name for name in names))


class TestConfig(unittest.TestCase):
    def setUp(self):
        AQ.mw = AQ._fake_mw
        manager.config = dict(constants.DEFAULTS)
        manager.writes = []
        config.refresh_settings()

    def tearDown(self):
        AQ.mw = None

    def test_defaults(self):
        settings = config.get_settings()
        self.assertTrue(settings.enabled)
        self.assertEqual(settings.greeting, "Hello from QScroller Touch Scroll")
        self.assertEqual(settings.max_items, 5)
        self.assertFalse(settings.debug_logging)
        self.assertTrue(settings.auto_clear_logs)

    def test_coercion_and_clamping(self):
        manager.config = {
            "enabled": "no",
            "greeting": 123,
            "max_items": 999,
            "debug_logging": "yes",
            "auto_clear_logs": 0,
            "config_version": 1,
        }
        settings = config.refresh_settings()
        self.assertFalse(settings.enabled)
        self.assertEqual(settings.greeting, "Hello from QScroller Touch Scroll")
        self.assertEqual(settings.max_items, 50)
        self.assertTrue(settings.debug_logging)
        self.assertFalse(settings.auto_clear_logs)

    def test_ensure_defaults_fills_missing_keys(self):
        manager.config = {"greeting": "Hi"}
        merged = config.ensure_defaults()
        self.assertEqual(merged["greeting"], "Hi")
        self.assertTrue(merged["enabled"])
        self.assertEqual(merged["max_items"], 5)
        self.assertTrue(manager.writes, "missing keys must be persisted")


class TestConfigIO(unittest.TestCase):
    def test_atomic_write_and_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            config_io.atomic_write_json(str(path), {"n": 1})
            self.assertEqual(config_io.read_json_file(str(path)), {"n": 1})

    def test_data_dir_override(self):
        env_key = f"{constants.ADDON_PACKAGE.upper()}_DATA_DIR"
        with tempfile.TemporaryDirectory() as tmp:
            os.environ[env_key] = tmp
            try:
                folder = config_io.addon_data_dir()
                self.assertTrue(folder.endswith(f"{constants.ADDON_PACKAGE}_bin"))
                path = logger_mod._log_path()
                self.assertTrue(path.endswith(f"{constants.ADDON_PACKAGE}.log"))
            finally:
                os.environ.pop(env_key, None)

    def test_preserve_merge_keeps_existing_keys(self):
        from unittest.mock import patch

        AQ.mw = AQ._fake_mw
        manager.config = {}
        try:
            with patch.object(config_io, "read_meta_config", return_value={"kept": "yes", "greeting": "old"}):
                config_io.write_pretty_config_preserve_keys(
                    constants.ADDON_PACKAGE, {"greeting": "new"}
                )
            self.assertEqual(manager.config["kept"], "yes")
            self.assertEqual(manager.config["greeting"], "new")
        finally:
            AQ.mw = None


class TestUpdateWelcome(unittest.TestCase):
    def test_welcome_once_per_version(self):
        self.assertTrue(main_dialog.welcome_needed({}))
        meta = {}
        main_dialog.mark_welcome_seen(meta)
        self.assertEqual(meta["last_seen_version"], main_dialog._current_version())
        self.assertFalse(main_dialog.welcome_needed(meta))

    def test_supporter_opt_out(self):
        self.assertFalse(main_dialog.welcome_needed({"supporter_opt_out": True}))


class TestTouchScrollerRegression(unittest.TestCase):
    def test_cancel_clears_gesture_and_stale_delta(self):
        scroller = browser_hooks._TouchScroller(object(), drag_threshold=6, kinetic=True)
        scroller._touching = True
        scroller._moved = True
        scroller._multi = True
        scroller._axis = "x"
        scroller._velocity_x = 12
        scroller._accum_x = 3.5

        scroller._reset_gesture()

        self.assertFalse(scroller._touching)
        self.assertFalse(scroller._moved)
        self.assertFalse(scroller._multi)
        self.assertIsNone(scroller._axis)
        self.assertEqual(scroller._velocity_x, 0.0)
        self.assertEqual(scroller._accum_x, 0.0)

    def test_horizontal_header_swipe_does_not_emit_sort_click(self):
        from unittest.mock import patch

        scroller = browser_hooks._TouchScroller(types.SimpleNamespace(horizontalHeader=lambda: None), drag_threshold=6, kinetic=False)
        scroller._view.horizontalScrollBar = lambda: types.SimpleNamespace(maximum=lambda: 0, minimum=lambda: 0)
        header = object()
        scroller._header = header
        scroller._view.horizontalHeader = lambda: header
        class Pos:
            def __init__(self, x, y):
                self._x, self._y = x, y
            def x(self): return self._x
            def y(self): return self._y
            def manhattanLength(self): return abs(self._x) + abs(self._y)
            def __sub__(self, other): return Pos(self._x - other.x(), self._y - other.y())
        pos = [Pos(0, 0)]
        event = types.SimpleNamespace(
            type=lambda: browser_hooks.QEvent.Type.TouchBegin,
            points=lambda: [types.SimpleNamespace(position=lambda: pos[0])],
        )
        with patch.object(scroller, "_post_click") as post_click:
            self.assertTrue(scroller.eventFilter(header, event))
            pos[0] = Pos(20, 0)
            event.type = lambda: browser_hooks.QEvent.Type.TouchUpdate
            scroller.eventFilter(header, event)
            event.type = lambda: browser_hooks.QEvent.Type.TouchEnd
            scroller.eventFilter(header, event)
        post_click.assert_not_called()

    def test_subpixel_deltas_are_accumulated(self):
        class Pos:
            def __init__(self, x, y):
                self._x, self._y = x, y
            def x(self): return self._x
            def y(self): return self._y
            def manhattanLength(self): return abs(self._x) + abs(self._y)
            def __sub__(self, other): return Pos(self._x - other.x(), self._y - other.y())

        class Scrollbar:
            def __init__(self):
                self.value_now = 50
                self.calls = []
            def value(self): return self.value_now
            def minimum(self): return 0
            def maximum(self): return 100
            def setValue(self, value):
                self.calls.append(value)
                self.value_now = value

        scrollbar = Scrollbar()
        viewport = object()
        view = types.SimpleNamespace(
            viewport=lambda: viewport,
            horizontalHeader=lambda: None,
            verticalScrollBar=lambda: scrollbar,
        )
        scroller = browser_hooks._TouchScroller(view, drag_threshold=6, kinetic=False)
        pos = [Pos(0, 0)]
        event = types.SimpleNamespace(
            type=lambda: browser_hooks.QEvent.Type.TouchBegin,
            points=lambda: [types.SimpleNamespace(position=lambda: pos[0], id=lambda: 1)],
        )
        scroller.eventFilter(viewport, event)
        event.type = lambda: browser_hooks.QEvent.Type.TouchUpdate
        for index in range(1, 41):
            pos[0] = Pos(0, index * 0.4)
            scroller.eventFilter(viewport, event)
        # Each frame moves only 0.4px; without accumulation int(delta) would
        # be 0 forever. After the 6px tap/drag deadzone, 25 x 0.4px = 10px,
        # which must become ten one-pixel scroll steps.
        self.assertEqual(len(scrollbar.calls), 10)
        self.assertEqual(scrollbar.calls[-1], 40)

    def test_kinetic_uses_velocity_not_per_event_distance(self):
        class Pos:
            def __init__(self, x, y):
                self._x, self._y = x, y
            def x(self): return self._x
            def y(self): return self._y
            def manhattanLength(self): return abs(self._x) + abs(self._y)
            def __sub__(self, other): return Pos(self._x - other.x(), self._y - other.y())

        class Scrollbar:
            def value(self): return 50
            def minimum(self): return 0
            def maximum(self): return 100
            def setValue(self, value): pass
            def setObjectName(self, value): pass

        viewport = object()
        view = types.SimpleNamespace(
            viewport=lambda: viewport,
            horizontalHeader=lambda: None,
            horizontalScrollBar=lambda: Scrollbar(),
            verticalScrollBar=lambda: Scrollbar(),
        )
        scroller = browser_hooks._TouchScroller(view, drag_threshold=6, kinetic=True)
        scroller._touch_clock = types.SimpleNamespace(elapsed=lambda: 16, restart=lambda: None)
        pos = [Pos(0, 0)]
        event = types.SimpleNamespace(
            type=lambda: browser_hooks.QEvent.Type.TouchBegin,
            points=lambda: [types.SimpleNamespace(position=lambda: pos[0], id=lambda: 1)],
        )
        scroller.eventFilter(viewport, event)
        pos[0] = Pos(12, 0)
        event.type = lambda: browser_hooks.QEvent.Type.TouchUpdate
        scroller.eventFilter(viewport, event)
        event.type = lambda: browser_hooks.QEvent.Type.TouchEnd
        scroller.eventFilter(viewport, event)
        self.assertIsNotNone(scroller._anim)

    def test_feature_and_addon_disable_flags_are_honored(self):
        from unittest.mock import patch

        disabled = types.SimpleNamespace(enabled=False, touch_scroll=True)
        with patch.object(browser_hooks, "get_settings", return_value=disabled):
            browser_hooks.enable_browser_touch_scroll(types.SimpleNamespace())

        touch_disabled = types.SimpleNamespace(enabled=True, touch_scroll=False)
        with patch.object(browser_hooks, "get_settings", return_value=touch_disabled):
            browser_hooks.enable_browser_touch_scroll(types.SimpleNamespace())


class TestScaffold(unittest.TestCase):
    def test_mapping_contains_all_placeholders(self):
        mapping = scaffold.build_mapping("Cool Cards", "cool_cards", "999", "0.2.0")
        self.assertEqual(mapping["QScroller Touch Scroll"], "Cool Cards")
        self.assertEqual(mapping["qscroller_touch_scroll"], "cool_cards")
        self.assertEqual(mapping["1234567890"], "999")
        self.assertEqual(mapping[scaffold.TOKEN_VERSION], "0.2.0")

    def test_generated_project_is_replaced(self):
        mapping = scaffold.build_mapping("Cool Cards", "cool_cards", "999", "0.2.0")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "cool-cards"
            self.assertEqual(scaffold.scaffold(dest, mapping), 0)
            manifest = json.loads((dest / "addon" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "Cool Cards")
            self.assertEqual(manifest["package"], "cool_cards")
            self.assertEqual(manifest["version"], "0.2.0")
            self.assertIn("Cool Cards", (dest / "README.md").read_text(encoding="utf-8"))
            self.assertTrue((dest / "addon" / "Support" / "UPI.jpg").exists())
            self.assertFalse((dest / "addon" / "meta.json").exists())
            self.assertFalse(any(dest.glob("addon/meta.json.bak*")))
            # The generated project's test suite imports scaffold, so dropping
            # scaffold.py broke every scaffolded project.
            self.assertTrue((dest / "scaffold.py").exists())

    def test_template_itself_unchanged(self):
        manifest = json.loads((scaffold.TEMPLATE_ROOT / "addon" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "QScroller Touch Scroll")
        self.assertEqual(manifest["package"], "qscroller_touch_scroll")


if __name__ == "__main__":
    unittest.main()
