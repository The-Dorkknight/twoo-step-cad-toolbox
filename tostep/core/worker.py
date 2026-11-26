# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
worker — runs ONE job in its own process so the app can cancel it (kill the process) without touching
the app itself.

    python -m tostep.core.worker job.json

job.json: {"plugin": "jetwash", "src": "...", "out": "...", "params": {...}}
Prints the "@@" protocol lines described in tostep/core/job.py.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import traceback

from tostep.core import params as _params
from tostep.core.job import Job, UserError, emit, scale_for


_WATCHDOG = r'''
import os, sys, time
parent, child = int(sys.argv[1]), int(sys.argv[2])
def alive(pid):
    try:
        import psutil
        try:
            return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
        except psutil.Error:
            return False
    except ImportError:
        pass
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
while alive(child):
    if not alive(parent):
        try:
            import signal
            os.kill(child, getattr(signal, "SIGKILL", signal.SIGTERM))
        except Exception:
            pass
        break
    time.sleep(2.0)
'''


def _start_watchdog(parent):
    """(0.11.4) The watch as a tiny process of its own. A thread in this process cannot run while OpenCASCADE is
    busy (it holds Python's interpreter lock for minutes at a time), so on the author's run a piece kept going for
    half an hour after its job was stopped; a separate process does not need that lock."""
    import subprocess
    try:
        flags = 0x08000000 if os.name == "nt" else 0          # (CREATE_NO_WINDOW: no console flashes up on Windows)
        subprocess.Popen([sys.executable, "-E", "-s", "-c", _WATCHDOG, str(parent), str(os.getpid())],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True, creationflags=flags)
    except Exception:  # noqa  (the thread below still covers the time spent in Python)
        pass


def _watch_parent():
    """A piece converted for a sliced job dies with the job that started it (the app cancels a job by killing its
    worker, which would otherwise leave the pieces running)."""
    pid = os.environ.get("TOSTEP_PARENT_PID")
    if not pid:
        return
    _start_watchdog(int(pid))

    def alive():
        try:
            import psutil
            try:
                return psutil.Process(int(pid)).status() != psutil.STATUS_ZOMBIE
            except psutil.Error:
                return False
        except ImportError:
            return os.getppid() == int(pid)

    def run():
        while True:
            time.sleep(2.0)
            if not alive():
                os._exit(3)
    threading.Thread(target=run, daemon=True).start()


def main(path):
    from tostep.core import perf, registry
    perf.apply_nice()
    _watch_parent()
    with open(path, encoding="utf-8") as fh:
        j = json.load(fh)
    log = lambda s: [emit(l=x) for x in (str(s).splitlines() or [""])]
    prog = lambda x: emit(p=float(x))
    try:
        reg = registry.discover()
        plugin = reg.plugins.get(j["plugin"])
        if plugin is None or plugin.problem:
            raise UserError(f"The plugin '{j['plugin']}' is not available"
                            + (f": {plugin.problem}" if plugin else "."))
        m = plugin.m
        p = dict(j["params"]) if m.raw_params else _params.coerce(m, j["params"])
        job = Job(plugin=m.id, kind=m.kind, src=j["src"], out=j["out"], params=p,
                  scale=scale_for(p.get("units", "mm")), log=log, progress=prog)
        rep = plugin.run_function()(job)
        if rep is None:
            return 1
        _finish(rep)
        return 0
    except UserError as e:
        emit(e=str(e))
        return 1
    except Exception as e:  # noqa
        emit(e=str(e) or e.__class__.__name__)
        emit(l=traceback.format_exc())
        return 1


def _finish(rep):
    try:                                   # the report as plain numbers, for the diagnostic code
        from tostep.core import diagcode
        emit(d=diagcode.facts(rep))
    except Exception:                      # never let the extra spoil a finished job
        pass
    emit(s=rep.summary())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
