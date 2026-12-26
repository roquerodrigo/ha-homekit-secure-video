"""Real child processes that stand in for ffmpeg and ffprobe."""

import json
import os
import signal
import sys
from pathlib import Path

PROGRAM = """#!{python} -S
import os, signal, sys, time

behavior = "{behavior}"
if "-version" in sys.argv:
    print("ffmpeg version 7.1")
    raise SystemExit
if behavior == "stubborn":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
with open(__file__ + ".pids", "a") as pids:
    pids.write(str(os.getpid()) + "\\n")


def write(kind, body=b"x"):
    data = (8 + len(body)).to_bytes(4, "big") + kind + body
    while data:
        data = data[os.write(1, data):]


if behavior == "crash":
    sys.stderr.write("Error opening input file " + sys.argv[sys.argv.index("-i") + 1])
    raise SystemExit(8)
if behavior == "talkative":
    sys.stderr.write("Opening " + sys.argv[sys.argv.index("-i") + 1] + "\\n")
    sys.stderr.write("Arguments " + " ".join(sys.argv) + "\\n")
    sys.stderr.flush()
if "pipe:1" in sys.argv:
    write(b"ftyp")
    write(b"moov")
    while behavior != "silent":
        write(b"moof")
        write(b"mdat", b"footage")
        time.sleep(0.05)
while True:
    time.sleep(1)
"""

PROBE = """#!{python} -S
import os, sys, time

with open(__file__ + ".pids", "a") as pids:
    pids.write(str(os.getpid()) + "\\n")
while {hangs}:
    time.sleep(1)
sys.stdout.write({answer!r})
"""


class FakeFfmpeg:
    """
    A folder with an ffmpeg and an ffprobe Home Assistant can be configured with.

    ``behavior`` applies to the processes started from then on: ``crash`` (quotes
    its source and leaves), ``silent`` (no footage), ``stubborn`` (ignores the
    request to leave) and ``talkative`` (quotes all of its arguments).
    """

    def __init__(self, folder):
        self.path = folder / "ffmpeg"
        self._probe = folder / "ffprobe"
        self.behave("")
        self.sends([])

    def behave(self, behavior):
        _install(self.path, PROGRAM.format(python=sys.executable, behavior=behavior))

    def sends(self, streams, *, hangs=False):
        """Make ffprobe report these streams, or never answer."""
        answer = json.dumps({"streams": streams}) if streams else ""
        _install(
            self._probe,
            PROBE.format(python=sys.executable, answer=answer, hangs=hangs),
        )

    @property
    def started(self):
        """The process ids of every ffmpeg that was started."""
        return _process_ids(self.path)

    @property
    def running(self):
        """The ones that still exist, a process nobody collected included."""
        return [pid for pid in self.started if _exists(pid)]

    def kill(self, pid):
        """End one of the processes this folder started."""
        assert pid in self.started
        os.kill(pid, signal.SIGKILL)

    @property
    def probes_started(self):
        return _process_ids(self._probe)

    @property
    def probes_running(self):
        return [pid for pid in self.probes_started if _exists(pid)]


def _install(path, program):
    path.write_text(program, encoding="utf-8")
    path.chmod(0o755)


def _process_ids(path):
    log = Path(f"{path}.pids")
    if not log.exists():
        return []
    return [int(pid) for pid in log.read_text(encoding="utf-8").split()]


def _exists(pid):
    return Path(f"/proc/{pid}").exists() and _is_same_process(pid)


def _is_same_process(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True
