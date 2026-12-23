"""Turns a recording into one web page that needs nothing else, not even a connection."""

import base64
import json
import os
import re
import sys

_PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page")


def _text(name):
    with open(os.path.join(_PAGE, name), encoding="utf-8") as f:
        return f.read()


def _font(name):
    with open(os.path.join(_PAGE, name), "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def build(data):
    recording = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    parts = {
        "SEWN": _font("hanken-bold.woff2"), "WORDS": _font("hanken.woff2"), "CODE": _font("code.woff2"),
        "CLOTH": _text("cloth.js"), "PAGE": _text("page.js"), "RECORDING": recording,
    }
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: parts[m.group(1)], _text("index.html"))


def write(data, path):
    """Write the page and return its full path."""
    path = os.path.abspath(path)
    page = build(data)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    return path


def open_page(path):
    """Open it in the browser, unless this is a server without a screen."""
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    import pathlib
    import webbrowser
    try:
        return webbrowser.open(pathlib.Path(path).as_uri())
    except (webbrowser.Error, OSError):
        return False
