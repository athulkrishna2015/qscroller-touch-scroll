"""In-memory stand-ins for ``aqt``/``anki`` so tests run without Anki."""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_FLAG = "_anki_addon_template_stubs_installed"


class _StubMeta(type):
    def __getattr__(cls, name):
        value = type(name, (_Stub,), {})
        setattr(cls, name, value)
        return value


class _Stub(metaclass=_StubMeta):
    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return None

    def __getattr__(self, name):
        value = _Stub()
        setattr(self, name, value)
        return value


class FakeHook(list):
    pass


class FakeAddonManager:
    def __init__(self):
        self.config = {}
        self.meta = {}
        self.config_actions = {}
        self.update_actions = {}
        self.writes = []

    def getConfig(self, package):
        return dict(self.config)

    def writeConfig(self, package, config):
        self.writes.append((package, dict(config)))
        self.config = dict(config)

    def addonMeta(self, package):
        return dict(self.meta)

    def writeAddonMeta(self, package, meta):
        self.meta = dict(meta)

    def addonFromModule(self, module_name):
        return module_name.split(".")[0]

    def addonsFolder(self, module_name):
        return str(ROOT / "addon")

    def setConfigAction(self, package, action):
        self.config_actions[package] = action

    def setConfigUpdatedAction(self, package, action):
        self.update_actions[package] = action


class FakeTaskman:
    def run_in_background(self, worker, on_done):
        try:
            on_done(worker())
        except Exception as exc:
            on_done(exc)


def install() -> FakeAddonManager:
    if sys.modules.get(_FLAG):
        return sys.modules["aqt"]._fake_manager

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    manager = FakeAddonManager()
    mw = types.SimpleNamespace(
        _fake_manager=manager,
        addonManager=manager,
        taskman=FakeTaskman(),
        pm=None,
        col=None,
    )

    aqt = types.ModuleType("aqt")
    aqt.__path__ = []
    aqt.mw = None  # import-safe: addon/__init__.py must not run during tests
    aqt._fake_manager = manager
    aqt._fake_mw = mw
    qt = types.ModuleType("aqt.qt")
    qt.__getattr__ = lambda name: type(name, (_Stub,), {})
    qt.sip = None
    gui_hooks = types.ModuleType("aqt.gui_hooks")
    gui_hooks.__getattr__ = lambda name: FakeHook()
    utils = types.ModuleType("aqt.utils")
    utils.showInfo = lambda *a, **k: None
    utils.tooltip = lambda *a, **k: None
    utils.askUser = lambda *a, **k: True
    utils.openLink = lambda *a, **k: None
    webview = types.ModuleType("aqt.webview")
    webview.AnkiWebView = _Stub
    aqt.webview = webview
    aqt.qt = qt
    aqt.gui_hooks = gui_hooks
    aqt.utils = utils

    anki = types.ModuleType("anki")
    hooks = types.ModuleType("anki.hooks")
    hooks.addHook = lambda *a, **k: None
    hooks.wrap = lambda old, new, mode="around": old
    errors = types.ModuleType("anki.errors")
    errors.NotFoundError = type("NotFoundError", (Exception,), {})
    anki.hooks = hooks
    anki.errors = errors

    sys.modules.update({
        "aqt": aqt,
        "aqt.qt": qt,
        "aqt.gui_hooks": gui_hooks,
        "aqt.utils": utils,
        "aqt.webview": webview,
        "anki": anki,
        "anki.hooks": hooks,
        "anki.errors": errors,
    })
    sys.modules[_FLAG] = True
    return manager
