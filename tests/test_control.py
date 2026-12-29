import json
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtWidgets  # noqa: E402

from tuxmeeter import control  # noqa: E402
from tuxmeeter.config import default_config  # noqa: E402
from tuxmeeter.mixer import Mixer  # noqa: E402
from tuxmeeter.ui.window import MainWindow  # noqa: E402


@pytest.fixture
def win():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    cfg = default_config()
    cfg["update_check"] = False
    linker = SimpleNamespace(running_apps={}, defaults={"sink": "", "source": ""}, released=set(), error="",
                             poke=lambda: None)
    engine = Mixer(cfg, 48000)
    engine.xruns = 0
    window = MainWindow(cfg, engine, linker)
    window.save_timer.timeout.disconnect()
    yield window
    window.meter_timer.stop()
    window.status_timer.stop()
    window.deleteLater()
    app.processEvents()


def ask(win, **request):
    return json.loads(control.answer(win, json.dumps(request).encode()))


def channel(reply, key):
    return next(ch for ch in reply["channels"] if ch["key"] == key)


def test_state_lists_only_visible_channels(win):
    reply = ask(win, command="state")
    keys = [ch["key"] for ch in reply["channels"]]
    assert reply["ok"] and "HW1" in keys and "HW3" not in keys
    assert channel(reply, "HW1")["routes"] == ["B1", "B2"]
    assert "solo" not in channel(reply, "A1")


def test_switches_toggle_and_reach_the_mixer(win):
    assert channel(ask(win, command="switch", channel="HW1", switch="mute"), "HW1")["mute"] is True
    assert win.engine.inputs["HW1"].gain_target == 0
    assert channel(ask(win, command="switch", channel="HW1", switch="mute", on=False), "HW1")["mute"] is False
    assert channel(ask(win, command="switch", channel="V1", switch="solo", on=True), "V1")["solo"] is True


def test_routes_and_gain(win):
    reply = ask(win, command="route", channel="HW1", bus="A1")
    assert channel(reply, "HW1")["routes"] == ["A1", "B1", "B2"]
    assert len(win.engine.inputs["HW1"].routes) == 3
    assert channel(ask(win, command="gain", channel="A1", db=-6), "A1")["gain"] == -6
    assert channel(ask(win, command="gain", channel="A1", step=100), "A1")["gain"] == 12


@pytest.mark.parametrize("request_", [
    {"command": "nope", "channel": "HW1"},
    {"command": "switch", "channel": "HW3", "switch": "mute"},
    {"command": "switch", "channel": "A1", "switch": "solo"},
    {"command": "route", "channel": "HW1", "bus": "A5"},
    {"command": "gain", "channel": "HW1", "db": "loud"},
])
def test_wrong_requests_are_rejected(win, request_):
    reply = ask(win, **request_)
    assert reply["ok"] is False and reply["message"]


def test_requests_are_told_apart_from_a_second_instance():
    assert control.is_request(b'{"command": "state"}\n')
    assert not control.is_request(b"show 0.9.0\n")
