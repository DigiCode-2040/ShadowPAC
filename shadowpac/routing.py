"""Deterministic, synthetic-only routing above the unchanged disclosure gate.

Provider identity and implementation provenance are supplied by trusted local
orchestration. No response text or caller-supplied approval changes routing.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional
from .aegis import OutboundRequest
from .providers import (ProviderBroker, ProviderFailure, ProviderResult,
                        ELIGIBLE_AVAILABILITY_FAILURES)


class RoutingMode(str, Enum):
    WORK = "work"
    THINK = "think"
    VALIDATE = "validate"


@dataclass(frozen=True)
class RouteAttempt:
    provider_id: str
    failure: Optional[ProviderFailure]


@dataclass(frozen=True)
class RoutingResult:
    result: ProviderResult
    attempts: tuple[RouteAttempt, ...]


class IntelligenceRouter:
    def __init__(self, broker: ProviderBroker):
        if type(broker) is not ProviderBroker:
            raise ValueError("Trusted broker required.")
        self._broker = broker

    def advise(self, mode, task_type, selected_fields, context, *, implemented_by=None):
        allowed = {RoutingMode.WORK: {"research", "drafting", "analysis"},
                   RoutingMode.THINK: {"analysis"}, RoutingMode.VALIDATE: {"validation"}}
        if (type(mode) is not RoutingMode or type(task_type) is not str
                or task_type not in allowed[mode]
                or (mode is RoutingMode.VALIDATE and (type(implemented_by) is not str
                    or implemented_by not in ("grok", "copilot", "human")))):
            return RoutingResult(ProviderResult(failure=ProviderFailure.INVALID_REQUEST), ())
        routes = ("grok", "copilot") if mode is RoutingMode.WORK else ("codex",)
        # Freeze selection once; no fallback may add fields or mutate task.
        try:
            primary = OutboundRequest(routes[0], task_type, selected_fields)
        except (TypeError, ValueError):
            return RoutingResult(ProviderResult(failure=ProviderFailure.INVALID_REQUEST), ())
        attempts = []
        for provider in routes:
            request = OutboundRequest(provider, primary.task_type, primary.selected_fields)
            result = self._broker.advise(request, context)
            attempts.append(RouteAttempt(provider, result.failure))
            if result.failure not in ELIGIBLE_AVAILABILITY_FAILURES:
                break
        return RoutingResult(result, tuple(attempts))
