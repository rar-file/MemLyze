"""The recording as text, for a terminal or for another program."""

import json
import os
import shutil

from .reading import GREW, STAYED, WENT, size, span

WORDS = {GREW: "only grew", STAYED: "stayed", WENT: "came and went"}


def wants_color(stream, env=os.environ):
    if env.get("NO_COLOR"):
        return False
    if env.get("FORCE_COLOR"):
        return True
    return bool(getattr(stream, "isatty", lambda: False)()) and env.get("TERM") != "dumb"


def _paint(text, code, on):
    return "\033[%sm%s\033[0m" % (code, text) if on else text


def ordered(data):
    """Lines that only grew first, then the rest, biggest first."""
    return sorted(data["lines"], key=lambda l: (l["kind"] != GREW, -(l["end"] if l["kind"] == GREW else l["top"])))


def as_text(data, color=False, limit=8, width=None):
    width = width or shutil.get_terminal_size((100, 24)).columns
    out = ["%s ran for %s and held %s at most." % (data["program"], span(data["seconds"]), size(max(data["most"], default=0)))]
    grew = [l for l in data["lines"] if l["kind"] == GREW]
    if not data["lines"]:
        return out[0] + "\nNo line of your own code held enough memory to show."
    out.append("%s only grew. That is what a leak looks like." % ("1 line" if len(grew) == 1 else "%d lines" % len(grew)) if grew
               else "No line kept growing.")
    out.append("")
    rows = [("", "at most", "at the end", "line", "code")]
    for l in ordered(data)[:limit]:
        rows.append((WORDS[l["kind"]], size(l["top"]), size(l["end"]), "%s:%d" % (l["file"], l["line"]), l["code"]))
    w = [max(len(r[i]) for r in rows) for i in range(4)]
    for i, r in enumerate(rows):
        room = max(12, width - sum(w) - 10)
        code = r[4] if len(r[4]) <= room else r[4][:room - 3] + "..."
        text = "  ".join((r[0].ljust(w[0]), r[1].rjust(w[1]), r[2].rjust(w[2]), r[3].ljust(w[3]), code)).rstrip()
        out.append("  " + _paint(text, "2" if i == 0 else "31" if r[0] == WORDS[GREW] else "0", color and (i == 0 or r[0] == WORDS[GREW])))
    more = len(data["lines"]) - limit
    if more > 0:
        out.append("  and %d more" % more)
    return "\n".join(out)


def as_json(data):
    return json.dumps({
        "program": data["program"], "ended": data["ended"], "seconds": data["seconds"],
        "most_bytes": max(data["most"], default=0), "end_bytes": data["held"][-1] if data["held"] else 0,
        "lines": [{"file": l["file"], "line": l["line"], "code": l["code"], "behaviour": WORDS[l["kind"]],
                   "most_bytes": l["top"], "end_bytes": l["end"], "end_pieces": l["pieces"][-1] if l["pieces"] else 0}
                  for l in ordered(data)],
    }, indent=2)
