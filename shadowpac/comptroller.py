"""Trusted, in-memory resource gate for one synthetic advisory session.

Reservations precede adapter invocation. Reported usage is unverified; this
is not a billing guarantee, timeout mechanism, or persistent treasury.
"""
from dataclasses import dataclass
from threading import Lock
from time import monotonic_ns
from types import MappingProxyType
from typing import Mapping, Optional

from .records import CostEstimate


def _nonnegative(value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError("Resource limits must be nonnegative integers.")


def _units(cost: CostEstimate) -> int:
    # Exact 10^-8 units, independent of the ambient Decimal context.
    if type(cost) is not CostEstimate:
        raise ValueError("CostEstimate required.")
    if not cost.amount:
        return 0
    _, digits, exponent = cost.amount.as_tuple()
    return int(''.join(map(str, digits))) * 10 ** (exponent + 8)


@dataclass(frozen=True)
class ResourceBudget:
    max_attempts: int
    max_payload_bytes: int
    max_response_bytes: int
    max_input_tokens: int
    max_output_tokens: int
    max_cost: CostEstimate
    max_elapsed_ns: int

    def __post_init__(self):
        for value in (self.max_attempts, self.max_payload_bytes, self.max_response_bytes,
                      self.max_input_tokens, self.max_output_tokens, self.max_elapsed_ns):
            _nonnegative(value)
        _units(self.max_cost)


@dataclass(frozen=True)
class ProviderAllowance:
    max_response_bytes: int
    max_input_tokens: int
    max_output_tokens: int
    max_cost: CostEstimate

    def __post_init__(self):
        for value in (self.max_response_bytes, self.max_input_tokens, self.max_output_tokens):
            _nonnegative(value)
        _units(self.max_cost)


@dataclass(frozen=True)
class ResourceSnapshot:
    attempts: int
    payload_bytes: int
    charged_response_bytes: int
    charged_input_tokens: int
    charged_output_tokens: int
    charged_cost_units: int
    currency: str
    reported_response_bytes: int
    reported_input_tokens: int
    reported_output_tokens: int
    reported_cost_units: int
    unknown_response_bytes_calls: int
    unknown_input_token_calls: int
    unknown_output_token_calls: int
    unknown_cost_calls: int
    elapsed_ns: int
    in_flight: bool
    halted: bool


@dataclass(frozen=True, eq=False)
class _Reservation:
    allowance: ProviderAllowance
    started_ns: int


class Comptroller:
    """One explicit session budget; only one adapter call may be in flight.

    Keep this object and its configuration in trusted orchestration. New
    sessions require trusted setup; no caller-controlled reset is provided.
    """
    def __init__(self, budget: ResourceBudget, allowances: Mapping[str, ProviderAllowance]):
        if type(budget) is not ResourceBudget or not isinstance(allowances, Mapping):
            raise ValueError("Trusted resource configuration required.")
        copied = dict(allowances)
        for provider, allowance in copied.items():
            if type(provider) is not str or not provider or type(allowance) is not ProviderAllowance:
                raise ValueError("Invalid provider allowance.")
            if allowance.max_cost.currency != budget.max_cost.currency:
                raise ValueError("Resource currency mismatch.")
        self._budget = budget
        self._allowances = MappingProxyType(copied)
        self._lock = Lock()
        self._active = None
        self._attempts = self._payload = self._elapsed = 0
        self._charged = [0, 0, 0, 0]
        self._reported = [0, 0, 0, 0]
        self._unknown = [0, 0, 0, 0]
        self._halted = False

    def reserve(self, provider: str, payload_bytes: int) -> Optional[_Reservation]:
        _nonnegative(payload_bytes)
        with self._lock:
            allowance = self._allowances.get(provider)
            b = self._budget
            if (allowance is None or self._halted or self._active is not None
                    or self._attempts >= b.max_attempts
                    or self._payload + payload_bytes > b.max_payload_bytes
                    or self._elapsed >= b.max_elapsed_ns):
                return None
            reserved = self._limits(allowance)
            limits = (b.max_response_bytes, b.max_input_tokens, b.max_output_tokens, _units(b.max_cost))
            if any(used + need > limit for used, need, limit in zip(self._charged, reserved, limits)):
                return None
            ticket = _Reservation(allowance, monotonic_ns())
            self._attempts += 1
            self._payload += payload_bytes
            self._charged = [used + need for used, need in zip(self._charged, reserved)]
            self._active = ticket
            return ticket

    @staticmethod
    def _limits(allowance):
        return (allowance.max_response_bytes, allowance.max_input_tokens,
                allowance.max_output_tokens, _units(allowance.max_cost))

    def settle(self, ticket: _Reservation, *, response_bytes: Optional[int] = None,
               input_tokens: Optional[int] = None, output_tokens: Optional[int] = None,
               cost: Optional[CostEstimate] = None) -> bool:
        """Settle once. Unknown usage retains reservation; overruns halt session.

        Return False for invalid accounting or an overrun. Failure settlements
        use unknown values and retain the entire reservation.
        """
        with self._lock:
            if self._active is None or ticket is not self._active:
                raise ValueError("Invalid or settled reservation.")
            try:
                reserved = self._limits(ticket.allowance)
                elapsed = max(0, monotonic_ns() - ticket.started_ns)
                values = [response_bytes, input_tokens, output_tokens, None]
                invalid = False
                if cost is not None:
                    if type(cost) is not CostEstimate or cost.currency != self._budget.max_cost.currency:
                        invalid = True
                    else:
                        values[3] = _units(cost)
                for index, value in enumerate(values):
                    if value is not None and (type(value) is not int or value < 0):
                        invalid = True
                        values[index] = None
            except Exception:
                # No refunds on an unexpected accounting failure. Stop further dispatch.
                self._unknown = [count + 1 for count in self._unknown]
                self._halted = True
                self._active = None
                return False
            for index, value in enumerate(values):
                if value is None:
                    self._unknown[index] += 1
                else:
                    self._reported[index] += value
                    self._charged[index] += value - reserved[index]
                    if value > reserved[index]:
                        invalid = True
            self._elapsed += elapsed
            self._active = None
            if invalid or self._elapsed > self._budget.max_elapsed_ns:
                self._halted = True
            return not self._halted

    def snapshot(self) -> ResourceSnapshot:
        with self._lock:
            return ResourceSnapshot(self._attempts, self._payload, *self._charged,
                                    self._budget.max_cost.currency, *self._reported,
                                    *self._unknown, self._elapsed,
                                    self._active is not None, self._halted)
