"""The memlyze command."""

import argparse
import os
import sys

from . import __version__

HELP = """\
usage: memlyze [options] program.py [its options]
       memlyze [options] -m module [its options]
       memlyze show recording.mlyze
       memlyze report recording.mlyze

Run a Python program and see which lines hold on to memory.

  memlyze program.py        run it, record it, open the picture
  memlyze show FILE         open the picture of a recording again
  memlyze report FILE       print a recording as text (--json for scripts)

options (before the program's name):
  -o, --output FILE         where to write it (default: program.mlyze)
  -n, --no-open             make the picture but do not open the browser
      --every MS            how often to look at memory, in ms (default: 20)
      --frames N            how deep to look for your own code (default: 12)
  -h, --help                show this help
      --version             show the version

example:
  memlyze -o monday.mlyze server.py --port 8000
"""


def say(text=""):
    print(text, file=sys.stderr)


def fail(text, code=2):
    say("memlyze: " + text)
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(HELP, end="")
        return 0 if argv else 2
    if argv[0] == "--version":
        print("memlyze " + __version__)
        return 0
    if argv[0] in ("show", "report") and not os.path.isfile(argv[0]):
        return {"show": show, "report": report}[argv[0]](argv[1:])
    return record(argv)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        say("memlyze: %s\nTry: memlyze --help" % message)
        raise SystemExit(2)


def record(argv):
    p = Parser(add_help=False, allow_abbrev=False)
    p.add_argument("-o", "--output")
    p.add_argument("-n", "--no-open", action="store_true")
    p.add_argument("--every", type=float, default=20)
    p.add_argument("--frames", type=int, default=12)
    p.add_argument("-m", dest="module", action="store_true")
    p.add_argument("target", nargs="?")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    if not a.target:
        return fail("which program should it run? For example: memlyze program.py")
    if a.every <= 0:
        return fail("--every must be more than 0")
    if not 1 <= a.frames <= 100:
        return fail("--frames must be between 1 and 100")
    if not a.module and not os.path.isfile(a.target):
        return fail("cannot find the program %r" % a.target)
    if not a.module and a.target.endswith(".mlyze"):
        return fail("%r is a recording. Open it with: memlyze show %s" % (a.target, a.target))
    name = a.target.split(".")[-1] if a.module else os.path.splitext(os.path.basename(a.target))[0]
    path = os.path.abspath(a.output or name + ".mlyze")
    if not os.path.isdir(os.path.dirname(path)):
        return fail("cannot write %r: there is no such folder" % (a.output,))

    from .running import CannotRun, Program
    try:
        program = Program(a.target, a.rest, path, module=a.module, every=a.every / 1000, frames=a.frames)
    except CannotRun as e:
        return e.args[0]
    program.open = not a.no_open
    return program


def shown(program, error):
    """The program has ended: write everything down and show it."""
    code, written = program.finish(error)
    if not written:
        return code
    from . import picture, reading
    from .report import as_text, wants_color
    data = reading.load(written)
    page = picture.write(data, written + ".html")
    say()
    say(as_text(data, color=wants_color(sys.stderr)))
    say()
    say("Picture    " + _near(page))
    say("Recording  " + _near(written))
    if program.open:
        picture.open_page(page)
    return code


def _load(path):
    from . import reading
    try:
        return reading.load(path)
    except FileNotFoundError:
        raise SystemExit(fail("cannot find %r" % path))
    except IsADirectoryError:
        raise SystemExit(fail("%r is a folder, not a recording" % path))
    except reading.BadRecording as e:
        raise SystemExit(fail("cannot read %r: %s" % (path, e)))


def show(argv):
    p = Parser(prog="memlyze show", description="Open the picture of a recording.")
    p.add_argument("file")
    p.add_argument("-o", "--output", help="where to write the page (default: FILE.html)")
    p.add_argument("-n", "--no-open", action="store_true", help="make the page but do not open the browser")
    a = p.parse_args(argv)
    data = _load(a.file)
    from . import picture
    try:
        page = picture.write(data, a.output or a.file + ".html")
    except OSError as e:
        return fail("cannot write the page: %s" % e.strerror)
    print(_near(page))
    if not a.no_open:
        picture.open_page(page)
    return 0


def report(argv):
    p = Parser(prog="memlyze report", description="Print a recording as text.")
    p.add_argument("file")
    p.add_argument("--json", action="store_true", help="print it as JSON")
    p.add_argument("--all", action="store_true", help="show every line, not just the first 8")
    a = p.parse_args(argv)
    data = _load(a.file)
    from .report import as_json, as_text, wants_color
    print(as_json(data) if a.json else as_text(data, color=wants_color(sys.stdout), limit=10 ** 6 if a.all else 8))
    return 0


def _near(path):
    try:
        near = os.path.relpath(path)
    except ValueError:
        return path
    return path if near.startswith("..") else near


def end(code):
    try:
        sys.stdout.flush()
    except BrokenPipeError:            # memlyze report | head
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    raise SystemExit(code)


def cli():
    try:
        todo = main()
    except BrokenPipeError:
        todo = 0
    if isinstance(todo, int):
        end(todo)
    end(shown(todo, todo.call()))      # kept this short on purpose, see running.py


if __name__ == "__main__":
    cli()
