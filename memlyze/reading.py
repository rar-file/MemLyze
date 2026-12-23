"""Opens a recording and works out what each line of code did."""

import gzip
import json

from .recorder import FORMAT

GREW, STAYED, WENT = "grew", "stayed", "went"


class BadRecording(Exception):
    """The file is not a recording this version can read."""


def load(path):
    try:
        with open(path, "rb") as f:
            start = f.read(5)
        if start[:2] != b"\x1f\x8b":
            old = start == b"MLYZE" or start[:4] in (b"MLYZ", b"MTRC")
            raise BadRecording("it was made by Memlyze 0.1, record it again" if old else "it is not a Memlyze recording")
        with gzip.open(path, "rt", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, EOFError, ValueError) as e:
        if isinstance(e, FileNotFoundError) or isinstance(e, IsADirectoryError):
            raise
        raise BadRecording("it is damaged or not a Memlyze recording") from None
    if not isinstance(data, dict) or "memlyze" not in data:
        raise BadRecording("it is not a Memlyze recording")
    if data["memlyze"] != FORMAT:
        raise BadRecording("it was made by another version of Memlyze (file format %s, this one reads %s)" % (data["memlyze"], FORMAT))
    most = max(data["most"], default=0)
    for line in data["lines"]:
        line["kind"] = behaviour(data["at"], line["bytes"], data["seconds"], most)
        line["end"] = line["bytes"][-1] if line["bytes"] else 0
        line["top"] = max(line["bytes"], default=0)
    return data


def behaviour(at, held, seconds, most):
    """Did this line only ever grow, fill up once and stay, or come and go?

    "Only grew" means: it ended at (nearly) its highest, it took at least a fifth of the run
    to get there, and it kept rising in at least three different tenths of the run.
    """
    top = max(held, default=0)
    if not top or held[-1] < top * 0.9:
        return WENT
    if top < most * 0.02 or seconds <= 0:
        return STAYED
    low = next(t for t, v in zip(at, held) if v >= top * 0.1)
    high = next(t for t, v in zip(at, held) if v >= top * 0.9)
    if high - low < seconds * 0.2:
        return STAYED
    tenths = [0.0] * 10
    before = 0
    for t, v in zip(at, held):
        if v > before:                 # only new highs count
            tenths[min(9, int(t / seconds * 10))] += v - before
            before = v
    return GREW if sum(rise > top * 0.02 for rise in tenths) >= 3 else STAYED


def size(n):
    """12345678 -> '12.3 MB'"""
    for unit, name in ((1e9, "GB"), (1e6, "MB"), (1e3, "KB")):
        if n >= unit * 0.9995:
            v = n / unit
            return ("%.0f %s" if v >= 99.95 else "%.1f %s") % (v, name)
    return "%d bytes" % n


def span(s):
    if s < 1:
        return "%d ms" % max(1, round(s * 1000))
    if s < 90:
        return "%.1f s" % s
    m = int(round(s / 60))
    return "%d min" % m if m < 90 else "%d h %02d min" % divmod(m, 60)
