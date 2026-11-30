"""Offline advisory adapters. Only the broker may select a disclosure payload.

Adapters are trusted local code, not an isolation boundary.
"""
from dataclasses import dataclass, field
from enum import Enum
import re
from types import MappingProxyType
from typing import Iterable, Optional, Protocol

from .aegis import (
    OutboundRequest, TrustedDisclosureContext, TrustedLocalEgressPolicy,
    _canonical_payload_bytes, evaluate_egress,
)
from .records import CostEstimate
from .comptroller import Comptroller


def _provider_id(value: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", value):
        raise ValueError("Invalid provider identifier.")
    return value


def _count(value: Optional[int]) -> None:
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError("Usage must be a nonnegative integer or unknown.")


@dataclass(frozen=True)
class ProviderMetadata:
    provider_id: str
    synthetic: bool = True

    def __post_init__(self):
        _provider_id(self.provider_id)
        if self.synthetic is not True:
            raise ValueError("Only synthetic providers are supported.")


@dataclass(frozen=True)
class ProviderUsage:
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost: Optional[CostEstimate] = None

    def __post_init__(self):
        _count(self.input_tokens)
        _count(self.output_tokens)
        if self.cost is not None:
            if type(self.cost) is not CostEstimate:
                raise ValueError("Invalid cost metadata.")
            object.__setattr__(self, "cost", CostEstimate(
                self.cost.amount, self.cost.currency, self.cost.basis))


@dataclass(frozen=True)
class ProviderResponse:
    provider_id: str
    text: str
    usage: ProviderUsage = field(default_factory=ProviderUsage)
    synthetic: bool = True
    trusted: bool = False

    def __post_init__(self):
        _provider_id(self.provider_id)
        if type(self.text) is not str or not self.text.strip():
            raise ValueError("Invalid advisory response.")
        self.text.encode("utf-8")
        if type(self.usage) is not ProviderUsage:
            raise ValueError("Invalid usage metadata.")
        if self.synthetic is not True or self.trusted is not False:
            raise ValueError("Responses must be synthetic and untrusted.")


class ProviderFailure(str, Enum):
    INVALID_REQUEST = "invalid_request"
    UNKNOWN_PROVIDER = "unknown_provider"
    DISCLOSURE_DENIED = "disclosure_denied"
    EVALUATION_FAILED = "evaluation_failed"
    ADAPTER_FAILED = "adapter_failed"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    PROVIDER_TIMEOUT = "provider_timeout"
    QUOTA_EXHAUSTED = "quota_exhausted"
    INVALID_RESPONSE = "invalid_response"
    RESOURCE_FAILED = "resource_failed"
    RESOURCE_DENIED = "resource_denied"
    RESOURCE_OVERRUN = "resource_overrun"


# Only trusted adapters may raise this typed status, never response text.
ELIGIBLE_AVAILABILITY_FAILURES = frozenset({ProviderFailure.PROVIDER_UNAVAILABLE,
    ProviderFailure.PROVIDER_TIMEOUT, ProviderFailure.QUOTA_EXHAUSTED})


class ProviderUnavailable(Exception):
    def __init__(self, reason: ProviderFailure):
        if type(reason) is not ProviderFailure or reason not in ELIGIBLE_AVAILABILITY_FAILURES:
            raise ValueError("Invalid availability failure.")
        self.reason = reason
        super().__init__(reason.value)


@dataclass(frozen=True)
class ProviderResult:
    response: Optional[ProviderResponse] = None
    failure: Optional[ProviderFailure] = None

    def __post_init__(self):
        if (self.response is None) == (self.failure is None):
            raise ValueError("Exactly one result or failure is required.")
        if self.response is not None and type(self.response) is not ProviderResponse:
            raise ValueError("Invalid response.")
        if self.failure is not None and type(self.failure) is not ProviderFailure:
            raise ValueError("Invalid failure.")


class ProviderAdapter(Protocol):
    @property
    def metadata(self) -> ProviderMetadata: ...

    def advise(self, payload: bytes) -> ProviderResponse: ...


@dataclass(frozen=True)
class MockProvider:
    metadata: ProviderMetadata = field(default_factory=lambda: ProviderMetadata("mock"))

    def advise(self, payload: bytes) -> ProviderResponse:
        # No echo, inference, or invented token usage.
        return ProviderResponse(self.metadata.provider_id, "Synthetic advisory fixture.",
                                ProviderUsage(cost=CostEstimate("0", "USD", "Offline fixture")))


class ProviderBroker:
    def __init__(self, policy: TrustedLocalEgressPolicy, adapters: Iterable[ProviderAdapter],
                 comptroller: Comptroller):
        if type(policy) is not TrustedLocalEgressPolicy:
            raise ValueError("Trusted policy required.")
        if type(comptroller) is not Comptroller:
            raise ValueError("Trusted Comptroller required.")
        self._comptroller = comptroller
        registry = {}
        for adapter in adapters:
            metadata = adapter.metadata
            if type(metadata) is not ProviderMetadata or not callable(getattr(adapter, "advise", None)):
                raise ValueError("Invalid adapter.")
            if metadata.provider_id in registry:
                raise ValueError("Duplicate provider.")
            registry[metadata.provider_id] = adapter
        self._policy = policy
        self._adapters = MappingProxyType(registry)

    def advise(self, request: OutboundRequest, context: TrustedDisclosureContext) -> ProviderResult:
        if type(request) is not OutboundRequest:
            return ProviderResult(failure=ProviderFailure.INVALID_REQUEST)
        adapter = self._adapters.get(request.destination)
        if adapter is None:
            return ProviderResult(failure=ProviderFailure.UNKNOWN_PROVIDER)
        try:
            result = evaluate_egress(self._policy, request, context)
            if not result.allowed:
                return ProviderResult(failure=ProviderFailure.DISCLOSURE_DENIED)
            if (result.decision.destination != request.destination
                    or result.decision.task_type != request.task_type
                    or result.decision.approved_field_names != request.selected_fields):
                return ProviderResult(failure=ProviderFailure.EVALUATION_FAILED)
            payload = _canonical_payload_bytes(dict(result.payload))
        except Exception:
            return ProviderResult(failure=ProviderFailure.EVALUATION_FAILED)
        try:
            metadata = adapter.metadata
            if (type(metadata) is not ProviderMetadata or metadata.synthetic is not True
                    or metadata.provider_id != request.destination):
                return ProviderResult(failure=ProviderFailure.UNKNOWN_PROVIDER)
        except Exception:
            return ProviderResult(failure=ProviderFailure.UNKNOWN_PROVIDER)
        try:
            reservation = self._comptroller.reserve(request.destination, len(payload))
        except Exception:
            return ProviderResult(failure=ProviderFailure.RESOURCE_FAILED)
        if reservation is None:
            return ProviderResult(failure=ProviderFailure.RESOURCE_DENIED)
        # Always settle, including when an adapter raises a BaseException.
        response = None
        failure = ProviderFailure.ADAPTER_FAILED
        valid = False
        try:
            try:
                response = adapter.advise(payload)
            except ProviderUnavailable as error:
                if (type(error) is ProviderUnavailable and type(error.reason) is ProviderFailure
                        and error.reason in ELIGIBLE_AVAILABILITY_FAILURES):
                    failure = error.reason
            except Exception:
                pass
            else:
                failure = ProviderFailure.INVALID_RESPONSE
            if type(response) is ProviderResponse:
                # Reconstruct the contracts rather than trusting a returned instance.
                try:
                    if response.provider_id == request.destination and type(response.usage) is ProviderUsage:
                        usage = ProviderUsage(response.usage.input_tokens, response.usage.output_tokens,
                                              response.usage.cost)
                        response = ProviderResponse(response.provider_id, response.text, usage,
                                                    response.synthetic, response.trusted)
                        valid = True
                except Exception:
                    pass
        finally:
            if valid:
                within_budget = self._comptroller.settle(
                    reservation, response_bytes=len(response.text.encode("utf-8")),
                    input_tokens=response.usage.input_tokens,
                    output_tokens=response.usage.output_tokens, cost=response.usage.cost)
            else:
                within_budget = self._comptroller.settle(reservation)
        if not within_budget:
            return ProviderResult(failure=ProviderFailure.RESOURCE_OVERRUN)
        if not valid:
            return ProviderResult(failure=failure)
        return ProviderResult(response=response)
