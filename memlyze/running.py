"""Runs someone's program as if Python had started it, with the recorder on.

Python notes the whole call stack for every new object while memory is being traced, so every
function of ours underneath the program makes it slower. That is why this is split into prepare(),
a very short call(), and finish(), instead of one function around it all.
"""

import io
import os
import runpy
import signal
import sys
import threading
import traceback
import types

from .recorder import Recorder


class CannotRun(Exception):
    """The program could not be started. Holds the exit code."""


class Program:
    def call(self):
        try:
            exec(self.code, self.space)
        except BaseException as e:
            return e

    def __init__(self, target, args, path, module=False, every=0.02, frames=12):
        self.path = path
        sys.argv = [target] + list(args)
        self.ours = sys.modules["__main__"]
        about = {"__builtins__": __builtins__}
        if module:
            home, name = os.getcwd(), target
            sys.path[0] = home
            try:
                _, spec, self.code = runpy._get_module_details(target)
            except (ImportError, runpy._Error) as e:
                print("memlyze: cannot run the module %r: %s" % (target, e), file=sys.stderr)
                raise CannotRun(2)
            sys.argv[0] = spec.origin
            about.update(__file__=spec.origin, __cached__=spec.cached, __loader__=spec.loader, __package__=spec.parent, __spec__=spec)
        else:
            script = os.path.abspath(target)
            home, name = os.path.dirname(script), os.path.basename(script)
            sys.path[0] = home
            try:
                with io.open_code(script) as f:
                    self.code = compile(f.read(), script, "exec")
            except (SyntaxError, ValueError) as e:
                traceback.print_exception(type(e), e, None)
                raise CannotRun(1)
            except OSError as e:
                print("memlyze: cannot read %r: %s" % (target, e.strerror), file=sys.stderr)
                raise CannotRun(2)
            about.update(__file__=script)
        main = types.ModuleType("__main__")
        main.__dict__.update(about)
        sys.modules["__main__"] = main
        self.space = main.__dict__
        try:                           # stop politely when told to, so the recording is still written
            if signal.getsignal(signal.SIGTERM) == signal.SIG_DFL:
                signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        except ValueError:
            pass
        self.recorder = Recorder(path, every=every, frames=frames, program=name, home=home).start()

    def finish(self, error):
        """Wait for its threads, write the recording. Returns (exit code, path or None)."""
        if error is None:
            try:
                for t in threading.enumerate():
                    if t is not threading.current_thread() and not t.daemon:
                        t.join()
            except (KeyboardInterrupt, SystemExit) as e:
                error = e
        code, ended = 0, "finished"
        if isinstance(error, SystemExit):
            if error.code is None or isinstance(error.code, int):
                code = error.code or 0
            else:
                print(error.code, file=sys.stderr)
                code = 1
        elif isinstance(error, KeyboardInterrupt):
            code, ended = 130, "stopped"
        elif error is not None:
            code, ended = 1, "crashed"
            tb = error.__traceback__
            while tb and tb.tb_frame.f_code.co_filename == __file__:
                tb = tb.tb_next
            traceback.print_exception(type(error), error, tb)
        try:
            written = self.recorder.stop(ended)
        except OSError as e:
            print("memlyze: cannot write %r: %s" % (self.path, e.strerror), file=sys.stderr)
            written, code = None, code or 1
        sys.modules["__main__"] = self.ours
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.flush()
            except (OSError, ValueError):
                pass
        return code, written
