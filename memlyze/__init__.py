"""See which lines of your Python program hold on to memory."""

import contextlib

__version__ = "0.2.0"
__all__ = ["start", "stop", "mark", "recording", "__version__"]

_current = None


def start(path="trace.mlyze", every=0.02, frames=12):
    """Start recording. Call stop() to write the file."""
    global _current
    from .recorder import Recorder
    if _current is not None and _current.running:
        raise RuntimeError("Memlyze is already recording to %r. Call memlyze.stop() first." % _current.path)
    _current = Recorder(path, every=every, frames=frames).start()


def stop():
    """Stop recording and write the file. Returns its path, or None if nothing was recording."""
    global _current
    recorder, _current = _current, None
    return recorder.stop() if recorder else None


def mark(name):
    """Name this moment on the timeline. Does nothing when nothing is recording."""
    if _current is not None:
        _current.mark(name)


@contextlib.contextmanager
def recording(path="trace.mlyze", every=0.02, frames=12):
    """Record only the code inside the with block."""
    start(path, every=every, frames=frames)
    try:
        yield
    finally:
        stop()
