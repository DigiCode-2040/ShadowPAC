"""B2A local synthetic process harness; not a provider transport or sandbox."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from enum import Enum
from dataclasses import dataclass, field

from .cli_transport import CliFailure, CliLimits, CliTransportError


class SyntheticCase(str, Enum):
    SUCCESS = 'success'
    NONZERO = 'nonzero'
    SLEEP = 'sleep'
    STDOUT_FLOOD = 'stdout_flood'
    STDERR_FLOOD = 'stderr_flood'
    COMBINED = 'combined'
    ENVIRONMENT = 'environment'


# Fixed, trusted code only. No caller-provided commands, input or filenames.
_CHILD = {
    SyntheticCase.SUCCESS: "import sys; sys.stdout.buffer.write(b'local fixture'); sys.stderr.buffer.write(b'note')",
    SyntheticCase.NONZERO: "import sys; sys.stderr.write('synthetic failure'); sys.exit(7)",
    SyntheticCase.SLEEP: "import time; time.sleep(60)",
    SyntheticCase.STDOUT_FLOOD: "import os\nwhile True: os.write(1, b'x'*4096)",
    SyntheticCase.STDERR_FLOOD: "import os\nwhile True: os.write(2, b'x'*4096)",
    SyntheticCase.COMBINED: "import os; os.write(1,b'a'*32); os.write(2,b'b'*32)",
    SyntheticCase.ENVIRONMENT: "import os; print('clean' if not os.listdir('.') and set(os.environ).issubset({'SYSTEMROOT','SystemRoot','LC_CTYPE'}) else 'unexpected')",
}


@dataclass(frozen=True)
class LocalCapture:
    stdout: bytes = field(repr=False)
    stderr: bytes = field(repr=False)
    elapsed_ms: int


def run_synthetic(case: SyntheticCase, limits: CliLimits) -> LocalCapture:
    """Run one fixed direct child; no descendants or provider dispatch supported.

    Trusted local Python runtime is a prerequisite. Deadline cannot interrupt
    OS process creation; cleanup has a separate bounded grace period.
    """
    if type(case) is not SyntheticCase or type(limits) is not CliLimits:
        raise CliTransportError(CliFailure.INVALID_FIXTURE)
    # Bound caller-selected memory and duration even for diagnostic runs.
    if limits.max_output_bytes > 1024 * 1024 or limits.timeout_ms > 30000:
        raise CliTransportError(CliFailure.INVALID_FIXTURE)
    executable = Path(sys.executable)
    if not executable.is_absolute() or not executable.is_file():
        raise CliTransportError(CliFailure.INVALID_FIXTURE)
    env = {}
    if os.name == 'nt':
        root = os.environ.get('SystemRoot')
        if not root:
            raise CliTransportError(CliFailure.INVALID_FIXTURE)
        env['SystemRoot'] = root
    try:
        with tempfile.TemporaryDirectory(prefix='shadowpac-synthetic-') as cwd:
            return _capture(str(executable), _CHILD[case], env, cwd, limits)
    except (OSError, ValueError, RuntimeError):
        raise CliTransportError(CliFailure.LOCAL_PROCESS_FAILED) from None


def _capture(executable, script, env, cwd, limits):
    start = time.monotonic()
    deadline = start + limits.timeout_ms / 1000
    buffers = [bytearray(), bytearray()]
    lock = threading.Lock()
    fault = threading.Event()
    reasons = []
    remaining = limits.max_output_bytes

    def read(pipe, index):
        nonlocal remaining
        try:
            while True:
                chunk = pipe.read(4096)
                if not chunk:
                    return
                with lock:
                    if fault.is_set():
                        return
                    if len(chunk) > remaining:
                        reasons.append(CliFailure.OUTPUT_LIMIT)
                        fault.set()
                        return
                    buffers[index].extend(chunk)
                    remaining -= len(chunk)
        except (OSError, ValueError):
            with lock:
                if not fault.is_set():
                    reasons.append(CliFailure.LOCAL_PROCESS_FAILED)
                    fault.set()

    process = subprocess.Popen(
        [executable, '-I', '-S', '-c', script], shell=False, cwd=cwd, env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        bufsize=0, close_fds=True,
    )
    threads = []
    reason = None
    try:
        for index, pipe in enumerate((process.stdout, process.stderr)):
            thread = threading.Thread(target=read, args=(pipe, index), daemon=True)
            thread.start()
            threads.append(thread)
        while True:
            if fault.is_set():
                reason = reasons[0]
                break
            if time.monotonic() >= deadline:
                reason = CliFailure.TIMEOUT
                break
            if process.poll() is not None and all(not t.is_alive() for t in threads):
                # Recheck fault after readers have finished to avoid exit/overflow race.
                if fault.is_set():
                    reason = reasons[0]
                elif process.returncode != 0:
                    reason = CliFailure.NONZERO_EXIT
                break
            fault.wait(min(0.01, max(0, deadline - time.monotonic())))
    finally:
        cleanup_deadline = time.monotonic() + 2
        try:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=max(0, cleanup_deadline - time.monotonic()))
        except (OSError, subprocess.TimeoutExpired):
            raise CliTransportError(CliFailure.UNCONFIRMED_TERMINATION) from None
        finally:
            for thread in threads:
                thread.join(max(0, cleanup_deadline - time.monotonic()))
            if any(t.is_alive() for t in threads):
                # Do not block closing a pipe with an outstanding read.
                raise CliTransportError(CliFailure.UNCONFIRMED_TERMINATION)
            process.stdout.close()
            process.stderr.close()
    if reason is not None:
        raise CliTransportError(reason)
    return LocalCapture(bytes(buffers[0]), bytes(buffers[1]), int((time.monotonic()-start)*1000))
