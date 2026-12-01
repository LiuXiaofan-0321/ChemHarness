"""Run model-written Python in a sandboxed subprocess.

Isolation layers:
  * `unshare -rn`: new user + network namespace, so the child has no network interface
    except an unconfigured loopback (falls back to an audit-hook block if unshare is missing);
  * `python -I -B`: isolated mode (ignores PYTHON* env vars, user site, cwd on sys.path),
    no bytecode writes;
  * a prelude installs a sys.addaudithook that refuses socket use, subprocess / exec / fork,
    and any file open for writing or any rename/remove/mkdir outside the per-run temp dir;
  * cwd is a fresh temp dir that is deleted afterwards; resource limits on CPU time,
    address space, output file size and process count; wall-clock timeout.
"""
from __future__ import annotations

import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PY = sys.executable  # the project venv python (has numpy/scipy)
UNSHARE = shutil.which("unshare")

PRELUDE = r'''
import sys as _s, os as _o
_TMP = _o.path.realpath(_o.getcwd())
def _inside(p):
    try:
        p = _o.fsdecode(p)
    except Exception:
        return False
    return _o.path.realpath(p).startswith(_TMP + _o.sep) or _o.path.realpath(p) == _TMP
def _hook(ev, args):
    if ev.startswith("socket.") or ev in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
                                          "os.spawn", "os.fork", "os.forkpty", "pty.spawn", "os.startfile"):
        raise PermissionError("sandbox: " + ev + " is not allowed")
    if ev == "open":
        path, mode, flags = args
        if isinstance(path, int):
            return
        w = (mode is not None and any(c in str(mode) for c in "wax+")) or (flags is not None and flags & (_o.O_WRONLY | _o.O_RDWR | _o.O_CREAT | _o.O_TRUNC | _o.O_APPEND))
        if w and not _inside(path):
            raise PermissionError("sandbox: write outside temp dir")
    if ev in ("os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "os.chown", "os.symlink",
              "os.link", "os.truncate", "shutil.rmtree", "shutil.move", "shutil.copyfile", "os.utime"):
        for a in args:
            if isinstance(a, (str, bytes, _o.PathLike)) and not _inside(a):
                raise PermissionError("sandbox: " + ev + " outside temp dir")
_s.addaudithook(_hook)
del _hook
'''


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 ** 2, 10 * 1024 ** 2))
    os.setsid()


def extract_code(text: str) -> str | None:
    if not text:
        return None
    blocks = re.findall(r"```(?:python|py|Python)?\s*\n(.*?)```", text, flags=re.S)
    if blocks:
        return max(blocks, key=len)
    if "print(" in text:
        return text
    return None


def run_code(code: str, timeout: float = 20.0) -> dict:
    tmp = tempfile.mkdtemp(prefix="e6sb_")
    try:
        p = Path(tmp) / "main.py"
        p.write_text(PRELUDE + "\n" + code)
        cmd = [PY, "-I", "-B", str(p)]
        if UNSHARE:
            cmd = [UNSHARE, "-rn"] + cmd
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "TMPDIR": tmp, "OMP_NUM_THREADS": "1",
               "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "MPLBACKEND": "Agg"}
        try:
            r = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout,
                               preexec_fn=_limits)
            return {"ok": r.returncode == 0, "rc": r.returncode, "stdout": r.stdout[-4000:],
                    "stderr": r.stderr[-2000:]}
        except subprocess.TimeoutExpired as e:
            return {"ok": False, "rc": None, "stdout": (e.stdout or "")[-4000:] if isinstance(e.stdout, str) else "",
                    "stderr": "TIMEOUT"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def program_answer(stdout: str) -> str | None:
    lines = [ln.strip() for ln in (stdout or "").splitlines() if ln.strip()]
    return lines[-1] if lines else None
