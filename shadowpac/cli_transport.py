"""Offline CLI transport contract and fixture implementation.

No subprocess, file, credential or network access. A future live runner must
independently enforce limits and containment, not merely report them.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CliFailure(str, Enum):
    UNAVAILABLE = "unavailable"
    QUOTA_EXHAUSTED = "quota_exhausted"
    TIMEOUT = "timeout"
    OUTPUT_LIMIT = "output_limit"
    NONZERO_EXIT = "nonzero_exit"
    UNCONFIRMED_TERMINATION = "unconfirmed_termination"
    INVALID_FIXTURE = "invalid_fixture"
    LOCAL_PROCESS_FAILED = "local_process_failed"


class CliTransportError(Exception):
    """Fixed reason only; never include prompts, stderr or raw output."""

    def __init__(self, reason: CliFailure):
        self.reason = reason
        super().__init__(reason.value)


def _positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Positive integer required.")


@dataclass(frozen=True)
class CliLimits:
    max_output_bytes: int
    timeout_ms: int

    def __post_init__(self):
        _positive(self.max_output_bytes)
        _positive(self.timeout_ms)


@dataclass(frozen=True)
class CliInvocation:
    """An inert plan, never a command to execute. Payload is not an argument."""
    provider_id: str
    executable: str
    arguments: tuple[str, ...]
    prompt_bytes: bytes = field(repr=False)

    def __post_init__(self):
        if (type(self.provider_id) is not str or not self.provider_id
                or type(self.executable) is not str or not self.executable
                or type(self.arguments) is not tuple
                or any(type(arg) is not str or "\0" in arg for arg in self.arguments)
                or type(self.prompt_bytes) is not bytes):
            raise ValueError("Invalid inert invocation.")


@dataclass(frozen=True)
class FixtureExecution:
    """Synthetic capture, not a verified record of an actual process."""
    stdout: bytes = field(repr=False)
    stderr: bytes = field(default=b"", repr=False)
    exit_code: int = 0
    elapsed_ms: int = 0
    terminated: bool = True
    timed_out: bool = False
    availability_failure: Optional[CliFailure] = None

    def __post_init__(self):
        if (type(self.stdout) is not bytes or type(self.stderr) is not bytes
                or type(self.exit_code) is not int
                or type(self.elapsed_ms) is not int or self.elapsed_ms < 0
                or type(self.terminated) is not bool or type(self.timed_out) is not bool):
            raise ValueError("Invalid synthetic capture.")
        if self.availability_failure is not None and (
                type(self.availability_failure) is not CliFailure
                or self.availability_failure not in (CliFailure.UNAVAILABLE, CliFailure.QUOTA_EXHAUSTED)
                or self.stdout or self.stderr or self.exit_code or self.elapsed_ms
                or not self.terminated or self.timed_out):
            raise ValueError("Invalid synthetic availability state.")


@dataclass(frozen=True)
class FixtureCliTransport:
    """Deterministic replay of a synthetic capture; never launches a command.

    The limit checks validate captured fixture data, not live streaming or
    actual wall-clock time. No arbitrary executor is accepted.
    """
    provider_id: str
    limits: CliLimits
    capture: FixtureExecution

    def __post_init__(self):
        if (type(self.provider_id) is not str or not self.provider_id
                or type(self.limits) is not CliLimits
                or type(self.capture) is not FixtureExecution):
            raise ValueError("Invalid fixture transport.")

    def run(self, invocation: CliInvocation) -> bytes:
        if type(invocation) is not CliInvocation or invocation.provider_id != self.provider_id:
            raise CliTransportError(CliFailure.INVALID_FIXTURE)
        capture = self.capture
        if capture.availability_failure is not None:
            raise CliTransportError(capture.availability_failure)
        if not capture.terminated:
            raise CliTransportError(CliFailure.UNCONFIRMED_TERMINATION)
        if capture.timed_out or capture.elapsed_ms > self.limits.timeout_ms:
            raise CliTransportError(CliFailure.TIMEOUT)
        if len(capture.stdout) + len(capture.stderr) > self.limits.max_output_bytes:
            raise CliTransportError(CliFailure.OUTPUT_LIMIT)
        if capture.exit_code != 0:
            raise CliTransportError(CliFailure.NONZERO_EXIT)
        return capture.stdout
