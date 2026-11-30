"""Constants shared by the thin Home Assistant client."""

from __future__ import annotations

import re

DOMAIN = "omniremote"
DEFAULT_TITLE = "OmniRemote"
DEFAULT_SOCKET_PATH = "/share/omniremote/control.sock"
DEFAULT_URL = "http://127.0.0.1:8787"
DEFAULT_TIMEOUT = 10
DEFAULT_SCAN_INTERVAL = 10

CONF_CONNECTION_TYPE = "connection_type"
CONF_SOCKET_PATH = "socket_path"
CONF_URL = "url"
CONNECTION_UNIX = "unix"
CONNECTION_HTTP = "http"
CONNECTION_TYPES = [CONNECTION_UNIX, CONNECTION_HTTP]

STANDARD_KEYS = (
    "up", "down", "left", "right", "ok", "home", "back", "menu",
    "volume_up", "volume_down", "mute", "play_pause", "power",
)

KEY_LABELS = {
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "ok": "OK",
    "home": "Home",
    "back": "Back",
    "menu": "Menu",
    "volume_up": "Volume up",
    "volume_down": "Volume down",
    "mute": "Mute",
    "play_pause": "Play/Pause",
    "power": "Power",
    "wakeup": "Wake up",
    "sleep": "Sleep",
}

KEY_LABELS_ZH = {
    "up": "上",
    "down": "下",
    "left": "左",
    "right": "右",
    "ok": "确定",
    "home": "主页",
    "back": "返回",
    "menu": "菜单",
    "volume_up": "音量加",
    "volume_down": "音量减",
    "mute": "静音",
    "play_pause": "播放/暂停",
    "power": "电源",
    "wakeup": "唤醒",
    "sleep": "休眠",
}

ALIASES = {
    "volup": "volume_up",
    "vol_up": "volume_up",
    "volumeup": "volume_up",
    "voldown": "volume_down",
    "vol_down": "volume_down",
    "volumedown": "volume_down",
    "playpause": "play_pause",
    "play": "play_pause",
    "enter": "ok",
    "select": "ok",
}
EXTRA_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")


def normalize_key(key: object) -> str | None:
    if not isinstance(key, str):
        return None
    candidate = ALIASES.get(key.strip().lower(), key.strip().lower())
    if candidate in KEY_LABELS:
        return candidate
    return candidate if EXTRA_KEY_RE.fullmatch(candidate) else None
