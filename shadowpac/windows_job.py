"""Windows-only, fixed synthetic process-tree diagnostic.

Job objects constrain associated processes, not file access, credentials or
network traffic. No provider invocation, caller executable or arbitrary script.
"""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from .cli_transport import CliFailure, CliTransportError

# Win32 documented structures. Windows LLP64 uses pointer-sized SIZE_T and
# ULONG_PTR; LARGE_INTEGER is signed 64-bit. API loading is Windows-only.
class _BasicLimit(C.Structure):
    _fields_ = [("PerProcessUserTimeLimit", C.c_longlong), ("PerJobUserTimeLimit", C.c_longlong),
                ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", C.c_size_t),
                ("MaximumWorkingSetSize", C.c_size_t), ("ActiveProcessLimit", W.DWORD),
                ("Affinity", C.c_size_t), ("PriorityClass", W.DWORD),
                ("SchedulingClass", W.DWORD)]


class _IoCounters(C.Structure):
    _fields_ = [(name, C.c_ulonglong) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _ExtendedLimit(C.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimit), ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", C.c_size_t), ("JobMemoryLimit", C.c_size_t),
                ("PeakProcessMemoryUsed", C.c_size_t), ("PeakJobMemoryUsed", C.c_size_t)]


class _Accounting(C.Structure):
    _fields_ = [(name, C.c_longlong) for name in (
        "TotalUserTime", "TotalKernelTime", "ThisPeriodTotalUserTime", "ThisPeriodTotalKernelTime")] + [
        (name, W.DWORD) for name in ("TotalPageFaultCount", "TotalProcesses", "ActiveProcesses",
                                    "TotalTerminatedProcesses")]


class _Job:
    def __init__(self):
        k = C.WinDLL("kernel32", use_last_error=True)
        self._k = k
        for name, args, result in (
            ("CreateJobObjectW", [C.c_void_p, W.LPCWSTR], W.HANDLE),
            ("SetInformationJobObject", [W.HANDLE, C.c_int, C.c_void_p, W.DWORD], W.BOOL),
            ("QueryInformationJobObject", [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p], W.BOOL),
            ("OpenProcess", [W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
            ("AssignProcessToJobObject", [W.HANDLE, W.HANDLE], W.BOOL),
            ("TerminateJobObject", [W.HANDLE, W.UINT], W.BOOL),
            ("CloseHandle", [W.HANDLE], W.BOOL),
        ):
            fn = getattr(k, name)
            fn.argtypes, fn.restype = args, result
        # Unnamed, non-inheritable handle; no breakaway flags.
        self.handle = k.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError("Job creation failed.")
        try:
            info = _ExtendedLimit()
            # JOB_OBJECT_LIMIT_ACTIVE_PROCESS | JOB_MEMORY | KILL_ON_JOB_CLOSE
            info.BasicLimitInformation.LimitFlags = 0x8 | 0x200 | 0x2000
            info.BasicLimitInformation.ActiveProcessLimit = 2
            info.JobMemoryLimit = 256 * 1024 * 1024
            if not k.SetInformationJobObject(self.handle, 9, C.byref(info), C.sizeof(info)):
                raise OSError("Job configuration failed.")
            actual = _ExtendedLimit()
            if not k.QueryInformationJobObject(self.handle, 9, C.byref(actual), C.sizeof(actual), None):
                raise OSError("Cannot verify job configuration.")
            if (actual.BasicLimitInformation.LimitFlags & info.BasicLimitInformation.LimitFlags
                    != info.BasicLimitInformation.LimitFlags
                    or actual.BasicLimitInformation.ActiveProcessLimit != 2
                    or actual.JobMemoryLimit != info.JobMemoryLimit):
                raise OSError("Job limits could not be confirmed.")
        except BaseException:
            self.close()
            raise

    def assign(self, pid):
        # PROCESS_SET_QUOTA | PROCESS_TERMINATE. The Popen object still owns
        # the exact process handle; fixed child is blocked until assignment.
        handle = self._k.OpenProcess(0x100 | 0x1, False, pid)
        if not handle:
            raise OSError("Cannot open synthetic child.")
        try:
            if not self._k.AssignProcessToJobObject(self.handle, handle):
                raise OSError("Cannot assign synthetic child.")
        finally:
            self._k.CloseHandle(handle)

    def counts(self):
        info = _Accounting()
        if not self._k.QueryInformationJobObject(self.handle, 1, C.byref(info), C.sizeof(info), None):
            raise OSError("Job accounting failed.")
        return int(info.TotalProcesses), int(info.ActiveProcesses)

    def terminate(self):
        if not self._k.TerminateJobObject(self.handle, 1):
            raise OSError("Job termination failed.")

    def close(self):
        if self.handle:
            handle, self.handle = self.handle, None
            if not self._k.CloseHandle(handle):
                raise OSError("Job close failed.")


# This fixed trusted script waits for one byte BEFORE creating descendants.
# This is a cooperative fixture handshake, NOT safe launch of arbitrary code.
_TREE_SCRIPT = """import sys, subprocess, time
if sys.stdin.buffer.read(1) != b'G':
    sys.exit(2)
subprocess.Popen([sys.executable, '-I', '-S', '-c', 'import time; time.sleep(60)'],
                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL, close_fds=True, shell=False)
time.sleep(60)
"""


@dataclass(frozen=True)
class TreeDiagnostic:
    observed_processes: int
    remaining_processes: int
    elapsed_ms: int


def run_tree_diagnostic(timeout_ms=5000):
    """Observe two associated fixed children, terminate job, verify zero active.

    Deadline bounds polling, with a separate two-second teardown grace. Native
    launch/OS cleanup are not independently interruptible. Unsupported or
    incompatible host job policies fail closed. No stdout/stderr is captured.
    """
    if os.name != 'nt' or type(timeout_ms) is not int or not 1 <= timeout_ms <= 30000:
        raise CliTransportError(CliFailure.INVALID_FIXTURE)
    executable = Path(sys.executable)
    root = os.environ.get('SystemRoot')
    if not executable.is_absolute() or not executable.is_file() or not root:
        raise CliTransportError(CliFailure.INVALID_FIXTURE)
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix='shadowpac-tree-') as cwd:
            return _exercise_tree(str(executable), root, cwd, start, timeout_ms)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        raise CliTransportError(CliFailure.LOCAL_PROCESS_FAILED) from None


def _exercise_tree(executable, root, cwd, start, timeout_ms):
    job = _Job()
    process = None
    assigned = False
    observed = 0
    try:
        process = subprocess.Popen([executable, '-I', '-S', '-c', _TREE_SCRIPT],
            shell=False, cwd=cwd, env={'SystemRoot': root}, stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        job.assign(process.pid)
        assigned = True
        # The only release occurs after successful job assignment.
        process.stdin.write(b'G')
        process.stdin.close()
        deadline = start + timeout_ms / 1000
        while time.monotonic() < deadline:
            total, active = job.counts()
            if total >= 2 and active == 2:
                observed = total
                break
            if process.poll() is not None:
                raise CliTransportError(CliFailure.NONZERO_EXIT)
            time.sleep(min(.01, max(0, deadline - time.monotonic())))
        if not observed:
            raise CliTransportError(CliFailure.TIMEOUT)
    finally:
        cleanup_deadline = time.monotonic() + 2
        try:
            if process is not None:
                if assigned:
                    job.terminate()
                elif process.poll() is None:
                    # Gate is still closed; no descendant could have launched.
                    process.kill()
                process.wait(timeout=max(0, cleanup_deadline - time.monotonic()))
            while job.counts()[1] != 0:
                if time.monotonic() >= cleanup_deadline:
                    raise OSError("Job teardown unconfirmed.")
                time.sleep(.01)
        except (OSError, subprocess.SubprocessError):
            raise CliTransportError(CliFailure.UNCONFIRMED_TERMINATION) from None
        finally:
            try:
                if process is not None and process.stdin is not None:
                    process.stdin.close()
            finally:
                # Kill-on-close is a backstop, not proof of successful cleanup.
                try:
                    job.close()
                except OSError:
                    raise CliTransportError(CliFailure.UNCONFIRMED_TERMINATION) from None
    return TreeDiagnostic(observed, 0, int((time.monotonic() - start) * 1000))
