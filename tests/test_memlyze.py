"""Run with: python -m unittest -v"""

import gzip
import json
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import memlyze
from memlyze import picture, reading, recorder

POSIX = os.name == "posix"


class Case(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.dir = box.name
        self.env = dict(os.environ, PYTHONPATH=ROOT, PYTHONIOENCODING="utf-8")
        for k in ("NO_COLOR", "FORCE_COLOR", "DISPLAY", "WAYLAND_DISPLAY"):
            self.env.pop(k, None)

    def file(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(textwrap.dedent(text).lstrip("\n"))
        return path

    def memlyze(self, *args, **env):
        return subprocess.run([sys.executable, "-m", "memlyze"] + list(args), cwd=self.dir, env=dict(self.env, **env),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=60)

    def record(self, text, *args):
        self.file("app.py", text)
        self.done = self.memlyze("-n", "app.py", *args)
        path = os.path.join(self.dir, "app.mlyze")
        self.assertTrue(os.path.exists(path), self.done.stderr)
        return reading.load(path)

    def line(self, data, code):
        found = [l for l in data["lines"] if code in l["code"]]
        self.assertEqual(len(found), 1, [l["code"] for l in data["lines"]])
        return found[0]


class Finding(Case):
    def test_a_leak_is_found_at_its_line(self):
        data = self.record("""
            import time
            kept = []
            def work():
                for i in range(100):
                    kept.append(bytearray(10_000))
                    scratch = bytearray(300_000)
                    time.sleep(0.006)
            work()
            """)
        leak = self.line(data, "kept.append")
        self.assertEqual((leak["kind"], leak["line"], leak["file"]), ("grew", 5, "app.py"))
        self.assertAlmostEqual(leak["end"], 1_000_000, delta=20_000)
        self.assertEqual([l["line"] for l in data["lines"] if l["kind"] == "grew"], [5])
        self.assertIn("1 line only grew", self.done.stderr)

    def test_memory_freed_in_the_last_moment_is_not_a_leak(self):
        data = self.record("""
            import time
            def main():
                kept = []
                for i in range(100):
                    kept.append(bytearray(10_000))
                    time.sleep(0.005)
                kept.clear()
            main()
            """)
        self.assertEqual(self.line(data, "kept.append")["kind"], "went")
        self.assertEqual(self.line(data, "kept.append")["end"], 0)

    def test_what_main_still_holds_counts_as_held(self):
        data = self.record("""
            import time
            def main():
                kept = []
                for i in range(100):
                    kept.append(bytearray(10_000))
                    time.sleep(0.005)
            main()
            """)
        self.assertEqual(self.line(data, "kept.append")["kind"], "grew")

    def test_loaded_once_is_not_a_leak(self):
        data = self.record("""
            import time
            table = [bytes(5_000) for _ in range(200)]
            time.sleep(0.5)
            """)
        self.assertEqual(self.line(data, "table =")["kind"], "stayed")

    def test_memory_made_inside_a_library_belongs_to_your_line(self):
        data = self.record("""
            import json, time
            text = json.dumps([{"n": i, "name": "x" * 50} for i in range(5000)])
            rows = json.loads(text)
            time.sleep(0.2)
            """)
        self.assertGreater(self.line(data, "rows = json.loads")["end"], 500_000)

    def test_a_library_next_to_your_program_is_not_yours(self):
        self.file("venv/lib/site-packages/lib.py", "def make(): return bytearray(400_000)\n")
        data = self.record("""
            import sys, time
            sys.path.insert(0, "venv/lib/site-packages")
            import lib
            x = lib.make()
            time.sleep(0.1)
            """)
        self.assertGreater(self.line(data, "x = lib.make()")["end"], 399_000)

    def test_whose_code_is_it(self):
        sep = os.sep
        rec = recorder.Recorder("x", home=os.path.join(self.dir, "app"))
        rec._libraries = (os.path.normcase(os.path.join(self.dir, "lib", "python")) + sep,)
        for path, mine in (("app/a.py", True), ("other/b.py", True), ("lib/python/json.py", False), ("app/venv/lib/site-packages/c.py", False), ("x/site-packages/d.py", False)):
            self.assertEqual(rec._is_mine(os.path.join(self.dir, *path.split("/"))), mine, path)
        rec = recorder.Recorder("x", home=os.path.join(self.dir, "lib", "python", "site-packages", "tool"))
        rec._libraries = (os.path.normcase(os.path.join(self.dir, "lib", "python")) + sep,)
        self.assertTrue(rec._is_mine(os.path.join(self.dir, "lib", "python", "site-packages", "tool", "a.py")))
        self.assertFalse(rec._is_mine(os.path.join(self.dir, "lib", "python", "json.py")))
        rec = recorder.Recorder("x", home=self.dir)
        rec._libraries = (os.path.normcase(os.path.join(self.dir, "lib", "python")) + sep,)
        self.assertFalse(rec._is_mine(os.path.join(self.dir, "lib", "python", "json.py")))

    def test_other_threads(self):
        data = self.record("""
            import threading, time
            kept = []
            def work():
                for i in range(60):
                    kept.append(bytearray(10_000))
                    time.sleep(0.008)
            threading.Thread(target=work).start()
            """)
        self.assertAlmostEqual(self.line(data, "kept.append")["end"], 600_000, delta=20_000)

    def test_a_very_short_program(self):
        data = self.record("x = bytearray(200_000)\n")
        self.assertGreater(self.line(data, "x =")["end"], 199_000)

    def test_the_true_peak_is_kept(self):
        data = self.record("""
            import time
            time.sleep(0.1)
            for i in range(5):
                x = bytearray(30_000_000); del x
                time.sleep(0.05)
            """)
        self.assertGreater(max(data["most"]), 29_000_000)


class Running(Case):
    def test_the_program_does_not_notice(self):
        self.record("""
            import os, sys, pickle
            class Thing: pass
            pickle.loads(pickle.dumps(Thing()))
            print(sys.argv, __name__, os.path.basename(__file__), sys.path[0] == os.path.dirname(os.path.abspath(__file__)))
            """, "--name", "a b", "-o", "x")
        self.assertEqual(self.done.stdout, "['app.py', '--name', 'a b', '-o', 'x'] __main__ app.py True\n")
        self.assertEqual(self.done.returncode, 0)

    def test_exit_codes(self):
        self.record("import sys; sys.exit(3)")
        self.assertEqual(self.done.returncode, 3)
        self.record("import sys; sys.exit('no luck')")
        self.assertEqual(self.done.returncode, 1)
        self.assertIn("no luck", self.done.stderr)

    def test_a_crash_is_shown_as_python_shows_it_and_still_recorded(self):
        data = self.record("""
            def f(): return 1 / 0
            f()
            """)
        self.assertEqual((self.done.returncode, data["ended"]), (1, "crashed"))
        self.assertIn("ZeroDivisionError", self.done.stderr)
        self.assertNotIn("running.py", self.done.stderr)
        self.assertNotIn("__main__.py", self.done.stderr)

    def test_a_mistake_in_the_program(self):
        self.file("app.py", "x = = 1\n")
        done = self.memlyze("-n", "app.py")
        self.assertEqual(done.returncode, 1)
        self.assertIn("SyntaxError", done.stderr)
        self.assertNotIn("running.py", done.stderr)

    @unittest.skipUnless(POSIX, "signals")
    def test_stopping_it_still_writes_the_recording(self):
        for sent, code, ended in ((signal.SIGINT, 130, "stopped"), (signal.SIGTERM, 143, "finished")):
            self.file("app.py", "import time\nprint('up', flush=True)\nx = bytearray(200_000)\ntime.sleep(30)\n")
            p = subprocess.Popen([sys.executable, "-m", "memlyze", "-n", "app.py"], cwd=self.dir, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            p.stdout.readline()
            time.sleep(0.3)
            p.send_signal(sent)
            p.communicate(timeout=20)
            self.assertEqual(p.returncode, code)
            data = reading.load(os.path.join(self.dir, "app.mlyze"))
            self.assertEqual(data["ended"], ended)
            self.assertGreater(self.line(data, "x =")["end"], 199_000)

    def test_a_module(self):
        self.file("pack/__init__.py", "")
        self.file("pack/tool.py", "import sys, time\nkeep = bytearray(300_000)\ntime.sleep(0.1)\nprint(sys.argv[1:])\n")
        done = self.memlyze("-n", "-m", "pack.tool", "one")
        self.assertEqual((done.stdout, done.returncode), ("['one']\n", 0), done.stderr)
        self.assertGreater(self.line(reading.load(os.path.join(self.dir, "tool.mlyze")), "keep =")["end"], 299_000)

    @unittest.skipUnless(hasattr(os, "fork"), "fork")
    def test_a_forked_copy_leaves_the_recording_alone(self):
        data = self.record("""
            import os, sys, time
            pid = os.fork()
            if pid == 0:
                sys.exit(0)
            os.waitpid(pid, 0)
            x = bytearray(500_000)
            time.sleep(0.2)
            """)
        self.assertGreater(self.line(data, "x =")["end"], 499_000)
        self.assertEqual(self.done.stderr.count("Recording  "), 1)

    def test_a_module_that_is_not_there(self):
        done = self.memlyze("-n", "-m", "no.such.thing")
        self.assertEqual(done.returncode, 2)
        self.assertIn("cannot run the module 'no.such.thing'", done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_multiprocessing(self):
        self.record("""
            import multiprocessing
            def double(n): return n * 2
            if __name__ == "__main__":
                with multiprocessing.get_context("spawn").Pool(1) as pool:
                    print(pool.map(double, [1, 2]))
            """)
        self.assertEqual(self.done.stdout, "[2, 4]\n", self.done.stderr)

    def test_a_program_that_turns_tracing_off(self):
        self.record("import tracemalloc, time\ntime.sleep(0.1)\ntracemalloc.stop()\ntime.sleep(0.2)\nprint('done')\n")
        self.assertEqual((self.done.stdout, self.done.returncode), ("done\n", 0), self.done.stderr)
        self.assertNotIn("Traceback", self.done.stderr)


class Commands(Case):
    def test_help_and_version(self):
        self.assertIn("usage: memlyze", self.memlyze("--help").stdout)
        self.assertLessEqual(max(map(len, self.memlyze("--help").stdout.splitlines())), 80)
        self.assertEqual(self.memlyze("--version").stdout, "memlyze %s\n" % memlyze.__version__)

    def test_mistakes_get_one_plain_line(self):
        self.file("notes.txt", "hello")
        self.file("old.mlyze", "MLYZE\x01 something")
        with open(os.path.join(self.dir, "half.mlyze"), "wb") as f:
            f.write(gzip.compress(b'{"memlyze": 2, "program": "x"}' * 50)[:40])
        for args, says in ((["nope.py"], "cannot find the program 'nope.py'"), (["show", "nope.mlyze"], "cannot find 'nope.mlyze'"),
                           (["show", "notes.txt"], "not a Memlyze recording"), (["show", "old.mlyze"], "Memlyze 0.1"), (["report", "half.mlyze"], "damaged"),
                           (["old.mlyze"], "memlyze show old.mlyze"), (["--every", "0", "notes.txt"], "--every must be more than 0"),
                           (["--every", "x", "notes.txt"], "Try: memlyze --help"), (["-o", "no/such/place.mlyze", "notes.txt"], "no such folder")):
            done = self.memlyze(*args)
            self.assertEqual(done.returncode, 2, args)
            self.assertIn(says, done.stderr)
            self.assertNotIn("Traceback", done.stderr)

    def test_report(self):
        self.record("import time\nx = bytearray(200_000)\ntime.sleep(0.1)\n")
        self.assertNotIn("\033", self.memlyze("report", "app.mlyze").stdout)
        self.assertNotIn("\033", self.memlyze("report", "app.mlyze", FORCE_COLOR="1", NO_COLOR="1").stdout)
        self.assertIn("\033", self.memlyze("report", "app.mlyze", FORCE_COLOR="1").stdout)
        data = json.loads(self.memlyze("report", "--json", "app.mlyze").stdout)
        self.assertEqual((data["lines"][0]["line"], data["lines"][0]["behaviour"]), (2, "stayed"))

    def test_the_page_needs_nothing_else(self):
        self.record("import time\nx = [bytearray(200_000), '</script><!--']\ntime.sleep(0.1)\n")
        done = self.memlyze("show", "-n", "app.mlyze", "-o", "page.html")
        self.assertEqual(done.stdout, "page.html\n")
        with open(os.path.join(self.dir, "page.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertEqual(page.count("</script>"), 2)
        self.assertNotRegex(page, r"\{\{[A-Z]+\}\}")
        self.assertNotRegex(page.replace("http://www.w3.org/2000/svg", ""), r"https?://")

    def test_no_folder_names_from_your_computer_in_the_page(self):
        self.record("import time\nx = bytearray(200_000)\ntime.sleep(0.1)\n")
        with gzip.open(os.path.join(self.dir, "app.mlyze"), "rt", encoding="utf-8") as f:
            self.assertNotIn(os.path.basename(self.dir), f.read())


class FromCode(Case):
    def test_start_mark_stop(self):
        path = os.path.join(self.dir, "a.mlyze")
        memlyze.start(path)
        with self.assertRaises(RuntimeError):
            memlyze.start(path)
        kept = bytearray(400_000)
        memlyze.mark("made it")
        time.sleep(0.1)
        self.assertEqual(memlyze.stop(), path)
        self.assertIsNone(memlyze.stop())
        data = reading.load(path)
        self.assertEqual(data["marks"][0][1], "made it")
        self.assertGreater(self.line(data, "kept = bytearray(400_000)")["end"], 399_000)
        del kept

    def test_with(self):
        path = os.path.join(self.dir, "b.mlyze")
        with self.assertRaises(KeyError):
            with memlyze.recording(path):
                raise KeyError
        self.assertTrue(os.path.exists(path))

    def test_a_long_run_stays_small(self):
        rec = recorder.Recorder(os.path.join(self.dir, "c.mlyze"), every=0.001)
        rec.looks = [[i, 1000 + (i == 777) * 9000, 1000, {}] for i in range(recorder.KEEP * 2)]
        rec._thin()
        self.assertLessEqual(len(rec.looks), recorder.KEEP + 1)
        self.assertEqual((rec.looks[0][0], rec.looks[-1][0], rec.every), (0, recorder.KEEP * 2 - 1, 0.002))
        self.assertIn(10000, [look[1] for look in rec.looks])      # the spike survived
        self.assertEqual(sorted(l[0] for l in rec.looks), [l[0] for l in rec.looks])

    def test_behaviour(self):
        at = [i / 10 for i in range(101)]
        say = lambda held: reading.behaviour(at, held, 10.0, max(held))
        self.assertEqual(say([i * 100 for i in range(101)]), "grew")
        self.assertEqual(say([0] + [900] * 100), "stayed")
        self.assertEqual(say([(i % 20) * 100 for i in range(101)]), "went")
        self.assertEqual(say([i * 100 for i in range(100)] + [0]), "went")
        self.assertEqual(say([0] * 50 + [500] * 51), "stayed")
        self.assertEqual(say([0] * 101), "went")

    def test_words(self):
        self.assertEqual([reading.size(n) for n in (0, 999, 999_600, 5_270_000, 169_000_000, 2.7e9)], ["0 bytes", "999 bytes", "1.0 MB", "5.3 MB", "169 MB", "2.7 GB"])
        self.assertEqual([reading.span(s) for s in (0.004, 5.83, 600, 7500)], ["4 ms", "5.8 s", "10 min", "2 h 05 min"])


if __name__ == "__main__":
    unittest.main()
