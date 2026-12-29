import json

from . import __version__
from .config import channel_cfg, is_enabled
from .constants import BUSES, HW_BUSES, INPUTS, VIRT_BUSES
from .labels import channel_name

GAIN_MIN = -60.0
GAIN_MAX = 12.0


class ControlError(Exception):
    pass


def is_request(line):
    """Whether the line on the instance socket is a JSON request instead of a second instance's message."""
    return line.lstrip().startswith(b"{")


def answer(win, line):
    """Runs a request from another program, e.g. a stream deck.

    Args:
        win: The main window.
        line: A JSON object with "command" and its arguments.

    Returns:
        The answer as JSON bytes with "ok" and the new state, or "ok" false and an error message.
    """
    try:
        request = json.loads(line)
        run(win, request)
        reply = {"ok": True, **state(win.cfg)}
    except (ValueError, ControlError) as e:
        reply = {"ok": False, "message": str(e)}
    return json.dumps(reply).encode() + b"\n"


def switches(key):
    """The switches the channel has, besides its routes."""
    if key in INPUTS:
        return ("mute", "solo", "monitor")
    return ("mute", "monitor") if key in VIRT_BUSES else ("mute",)


def state(cfg):
    """All visible channels with their switches, volume and routes."""
    channels = []
    for key in INPUTS + BUSES:
        if not is_enabled(cfg, key):
            continue
        ch = channel_cfg(cfg, key)
        entry = {"key": key, "name": channel_name(ch, key), "gain": ch["gain_db"]}
        entry.update({switch: bool(ch.get(switch)) for switch in switches(key)})
        if key in INPUTS:
            entry["routes"] = list(ch["routes"])
        channels.append(entry)
    return {"version": __version__, "channels": channels, "listen_on": cfg["monitor"]["bus"], "outputs": HW_BUSES}


def run(win, request):
    """Runs the command: state, switch, route or gain. "on" left out or null switches over.
    Everything goes through the strip's own controls, so the window shows it right away.

    Raises:
        ControlError: If the command, the channel or a value doesn't exist.
    """
    command = request.get("command")
    if command == "state":
        return
    key = request.get("channel")
    strip = next((s for s in win.strips if s.key == key), None)
    if strip is None:
        raise ControlError(f"no visible channel {key!r}")
    on = request.get("on")
    if command == "switch":
        name = request.get("switch")
        if name not in switches(key):
            raise ControlError(f"channel {key} has no switch {name!r}")
        press({"mute": strip.mute, "solo": strip.solo_btn, "monitor": strip.monitor_btn}[name], on)
    elif command == "route":
        button = strip.route_buttons.get(request.get("bus"))
        if button is None:
            raise ControlError(f"channel {key} has no route to {request.get('bus')!r}")
        press(button, on)
    elif command == "gain":
        try:
            gain = float(request["db"]) if "db" in request else strip.cfg["gain_db"] + float(request["step"])
        except (KeyError, TypeError, ValueError):
            raise ControlError("gain needs a number as db or step") from None
        strip.fader.setValue(round(min(max(gain, GAIN_MIN), GAIN_MAX) * 10))
    else:
        raise ControlError(f"unknown command {command!r}")


def press(button, on):
    button.setChecked(not button.isChecked() if on is None else bool(on))
