"""Small standard-library helpers for host-side commands (Python 3.10+)."""
from __future__ import annotations

import json
import os
import signal
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, data: Any, overwrite: bool = False) -> None:
    path = Path(path).expanduser().absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w' if overwrite else 'x', encoding='utf-8', newline='\n') as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write('\n')


def popen_group(argv: list[str], **kwargs: Any) -> subprocess.Popen:
    if os.name == 'nt':
        kwargs['creationflags'] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs['start_new_session'] = True
    return subprocess.Popen(argv, shell=False, **kwargs)


def stop_owned_process(proc: subprocess.Popen, grace: float = 3.0) -> None:
    """Stop only the process/group this command launched, never other Blender jobs."""
    if proc.poll() is not None:
        return
    if os.name == 'nt':
        proc.terminate()
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        if os.name == 'nt':
            proc.kill()
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        proc.wait()


def capture(argv: list[str], timeout: float) -> dict[str, Any]:
    proc = popen_group(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, encoding='utf-8', errors='replace')
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        stop_owned_process(proc)
        stdout, stderr = proc.communicate()
    return {'returncode': proc.returncode, 'timed_out': timed_out,
            'stdout': stdout, 'stderr': stderr}
