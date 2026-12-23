"""Watches which lines of a program are holding memory, from start to end."""

import collections
import gzip
import json
import linecache
import os
import sys
import sysconfig
import threading
import time
import tracemalloc

FORMAT = 2
KEEP = 600        # looks kept in a recording; longer runs are thinned out evenly
MAX_LINES = 60    # lines of code kept in a recording, biggest first
SHARE = 15        # rest this many times longer than a look took

_TOOL = 4         # our seat at sys.monitoring; the others are for debuggers and profilers
_HERE = os.path.dirname(os.path.abspath(__file__)) + os.sep


def _library_folders():
    folders = {sysconfig.get_paths().get(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")}
    folders |= {p for p in sys.path if os.path.basename(p) in ("site-packages", "dist-packages")}
    return tuple(os.path.normcase(os.path.abspath(f)) + os.sep for f in folders if f)


class Recorder:
    """Records until stop() is called, then writes one .mlyze file."""

    def __init__(self, path="trace.mlyze", every=0.02, frames=12, program=None, home=None):
        if every <= 0:
            raise ValueError("every must be more than 0 seconds")
        if not 1 <= frames <= 100:
            raise ValueError("frames must be between 1 and 100")
        self.path = os.path.abspath(path)
        self.every = every
        self.frames = frames
        self.program = program or os.path.basename(sys.argv[0] or "python")
        # Code next to the program is yours, even if it lives inside site-packages.
        self.home = os.path.normcase(os.path.abspath(home or os.getcwd())).rstrip(os.sep) + os.sep
        self.looks = []   # [seconds, bytes held, most held since the last look, {line: (bytes, pieces)}]
        self.marks = []
        self.running = False
        self._libraries = _library_folders()
        self._monitor = None  # the function we asked Python to watch
        self._last = None     # when the outermost function last returned
        self._spent = 0.0     # time given to those extra looks
        self._mine = {}
        self._owners = {}

    def start(self):
        if self.running:
            return self
        self._was_tracing = tracemalloc.is_tracing()
        if not self._was_tracing:
            tracemalloc.start(self.frames)
        self._pid = os.getpid()
        self._home_thread = threading.get_ident()
        self._stop = threading.Event()
        self._busy = threading.Lock()
        self._began = time.perf_counter()
        self.running = True
        self._thread = threading.Thread(target=self._watch, name="memlyze", daemon=True)
        self._thread.start()
        return self

    def mark(self, name):
        """Put a named point on the timeline."""
        if self.running:
            self.marks.append([round(time.perf_counter() - self._began, 4), str(name)[:80]])

    def stop(self, ended="finished"):
        """Stop watching and write the recording. Returns its path."""
        if not self.running:
            return None
        self.running = False
        if os.getpid() != self._pid:   # a forked copy of the program: the parent writes the file
            return None
        seconds = time.perf_counter() - self._began
        self._stop.set()
        self._thread.join()
        self._unwatch_return()
        # What main() held is gone once it has returned, so keep the look from just before that.
        # Otherwise look one last time: what is still here now is what the program never let go of.
        fresh = self._last is not None and seconds - self._last < 0.05
        if len(self.looks) < 2 or not fresh:
            try:
                self._look()
            except RuntimeError:       # the program turned tracemalloc off
                self.looks = self.looks or [[seconds, 0, 0, {}]]
        if not self._was_tracing:
            tracemalloc.stop()
        self._write(seconds, ended)
        return self.path

    # -- watching ---------------------------------------------------------

    def _watch(self):
        looked = cost = 0.0            # when the last look ended, and the processor time it took
        size = 1e6
        while not self._stop.wait(self.every if looked else 0):
            try:
                held = tracemalloc.get_traced_memory()[0]
                # A look costs more the more there is to look at, so guess before looking.
                if time.perf_counter() - looked < cost * min(8.0, max(1.0, held / size)) * SHARE:
                    continue
                before = time.thread_time()
                self._watch_return()
                self._look()
            except RuntimeError:       # the program turned tracemalloc off
                return
            cost, looked, size = time.thread_time() - before, time.perf_counter(), max(held, 1e6)

    def _watch_return(self):
        """Ask Python to tell us when the program's outermost function is about to return."""
        frame = sys._current_frames().get(self._home_thread)
        outer = None
        while frame is not None:
            if frame.f_code.co_name == "<module>" and frame.f_globals.get("__name__") == "__main__":
                break
            outer, frame = frame, frame.f_back
        if frame is None or outer is None or outer.f_code is self._monitor or not self._is_mine(outer.f_code.co_filename):
            return
        mon = sys.monitoring
        if self._monitor is None:
            try:
                mon.use_tool_id(_TOOL, "memlyze")
            except ValueError:         # someone else is using it
                self._home_thread = None
                return
            mon.register_callback(_TOOL, mon.events.PY_RETURN, self._returning)
        else:
            mon.set_local_events(_TOOL, self._monitor, 0)
        self._monitor = outer.f_code
        mon.set_local_events(_TOOL, outer.f_code, mon.events.PY_RETURN)

    def _returning(self, code, offset, value):
        began = time.perf_counter()
        since = began - self._began
        if not self.running or self._spent > 0.05 + since * 0.05:
            return sys.monitoring.DISABLE   # called over and over: the watcher is enough
        self._look()
        self._last = time.perf_counter() - self._began
        self._spent += time.perf_counter() - began

    def _unwatch_return(self):
        if self._monitor is not None:
            sys.monitoring.set_local_events(_TOOL, self._monitor, 0)
            sys.monitoring.register_callback(_TOOL, sys.monitoring.events.PY_RETURN, None)
            sys.monitoring.free_tool_id(_TOOL)
            self._monitor = None

    def _look(self):
        with self._busy:
            held, most = tracemalloc.get_traced_memory()
            at = time.perf_counter() - self._began
            snapshot = tracemalloc.take_snapshot()
            tracemalloc.reset_peak()
            # Everything made in this loop is itself recorded, so it makes nothing: it only sorts
            # the sizes that already exist into one list per place.
            places = collections.defaultdict(list)
            for trace in snapshot.traces._traces:
                places[trace[2]].append(trace[1])
            lines, owners, ours = {}, self._owners, 0
            for frames, sizes in places.items():
                line = owners.get(frames)
                if line is None:
                    line = owners[frames] = self._owner(frames)
                if line == "memlyze":
                    ours += sum(sizes)
                    continue
                got = lines.get(line)
                if got is None:
                    lines[line] = [sum(sizes), len(sizes)]
                else:
                    got[0] += sum(sizes)
                    got[1] += len(sizes)
            del places, snapshot
            total = sum(v[0] for v in lines.values())
            self.looks.append([at, total, max(total, most - ours), lines])
            if len(self.looks) >= KEEP * 2:
                self._thin()

    def _thin(self):
        """Keep every other look (the fuller of each pair) and look half as often from now on."""
        looks, kept = self.looks, [self.looks[0]]
        for i in range(1, len(looks) - 2, 2):
            a, b = looks[i], looks[i + 1]
            best = a if a[1] >= b[1] else b
            kept.append([best[0], best[1], max(a[2], b[2]), best[3]])
        kept.append(looks[-1])
        self.looks = kept
        self.every *= 2

    def _owner(self, frames):
        """The newest line of the user's own code in this call stack, or None if there is none."""
        ours = False
        for filename, number in frames:     # newest first
            if filename.startswith(_HERE):
                ours = True
                continue
            if self._is_mine(filename):
                return (filename, number)
        return "memlyze" if ours and frames[0][0].startswith(_HERE) else ("", 0)

    def _is_mine(self, filename):
        mine = self._mine.get(filename)
        if mine is None:
            if filename.startswith("<"):
                mine = filename in ("<string>", "<stdin>") or filename.startswith("<ipython")
            else:
                full = os.path.normcase(os.path.abspath(filename))
                library = self._library(full)
                if full.startswith(self.home):   # yours, unless it is a library kept in your own folder
                    mine = len(library) <= len(self.home)
                else:
                    mine = not library
            self._mine[filename] = mine
        return mine

    def _library(self, full):
        """The library folder this file is in, or nothing."""
        found = [folder for folder in self._libraries if full.startswith(folder)]
        for name in ("site-packages", "dist-packages"):
            end = full.rfind(os.sep + name + os.sep)
            if end >= 0:
                found.append(full[:end + len(name) + 2])
        return max(found, key=len, default="")

    # -- writing ----------------------------------------------------------

    def _write(self, seconds, ended):
        looks = self.looks
        most = {}
        for look in looks:
            for line, (size, _) in look[3].items():
                if size > most.get(line, 0):
                    most[line] = size
        named = sorted((l for l in most if l[0]), key=most.get, reverse=True)[:MAX_LINES]
        floor = max((look[1] for look in looks), default=0) * 0.002
        named = [l for l in named if most[l] >= floor]
        lines = []
        for line in named:
            filename, number = line
            first = max(1, number - 5)
            lines.append({
                "file": _short(filename), "line": number,
                "code": linecache.getline(filename, number).strip()[:200],
                "first": first,
                "around": [linecache.getline(filename, n).rstrip("\r\n")[:200] for n in range(first, number + 6)],
                "bytes": [look[3].get(line, (0, 0))[0] for look in looks],
                "pieces": [look[3].get(line, (0, 0))[1] for look in looks],
            })
        data = {
            "memlyze": FORMAT, "program": self.program, "ended": ended,
            "python": "%d.%d.%d" % sys.version_info[:3], "seconds": round(seconds, 4),
            "at": [round(look[0], 4) for look in looks],
            "held": [look[1] for look in looks],
            "most": [look[2] for look in looks],
            "lines": lines, "marks": self.marks,
        }
        part = "%s.%d.part" % (self.path, os.getpid())
        with gzip.open(part, "wt", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        os.replace(part, self.path)


def _short(filename):
    """A path from where you are, without your home folder in it."""
    if filename.startswith("<"):
        return filename
    try:
        near = os.path.relpath(filename)
    except ValueError:                 # another drive on Windows
        near = filename
    if near.startswith("..") or os.path.isabs(near):
        near = os.path.join(*filename.replace("\\", "/").split("/")[-2:])
    return near.replace("\\", "/")
