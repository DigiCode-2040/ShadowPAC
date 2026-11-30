"""ShadowPAC offline prototype."""

__version__ = "0.1.0"

from .objectives import Objective, ObjectiveStatus, WorkType
from .delegation import (
    DelegatedTicket,
    Evidence,
    EvidenceLevel,
    SourceProvenance,
    SourceType,
    TaskType,
)
from .records import (
    CostEstimate,
    DecisionRecord,
    Disposition,
    OutcomeRecord,
    OutcomeStatus,
    ProposalRecord,
)
from .archive import Archive, SCHEMA_VERSION
from .aegis import (
    ClassifiedDisclosureValue,
    DisclosureClassification,
    DisclosureDecision,
    DisclosureDisposition,
    EvaluationResult,
    OutboundRequest,
    TrustedDisclosureContext,
    TrustedLocalEgressPolicy,
    evaluate_egress,
)

from .comptroller import Comptroller, ProviderAllowance, ResourceBudget, ResourceSnapshot
from .providers import (
    MockProvider, ProviderAdapter, ProviderBroker, ProviderFailure,
    ProviderMetadata, ProviderResponse, ProviderResult, ProviderUsage, ProviderUnavailable,
)

from .cli_transport import CliLimits, FixtureCliTransport, FixtureExecution
from .grok import GrokFixtureAdapter
from .copilot import CopilotFixtureAdapter
from .codex import CodexFixtureAdapter
from .routing import IntelligenceRouter, RoutingMode, RoutingResult, RouteAttempt
from .lifecycle import Lifecycle, CollectedAdvice
from .royal_seal import RoyalSeal, ApprovalAction, ApprovalCard, DecisionCard

__all__ = [
    "Objective",
    "ObjectiveStatus",
    "WorkType",
    "DelegatedTicket",
    "TaskType",
    "SourceProvenance",
    "SourceType",
    "Evidence",
    "EvidenceLevel",
    "CostEstimate",
    "ProposalRecord",
    "DecisionRecord",
    "Disposition",
    "OutcomeRecord",
    "OutcomeStatus",
    "Archive",
    "SCHEMA_VERSION",
    "ClassifiedDisclosureValue",
    "DisclosureClassification",
    "DisclosureDecision",
    "DisclosureDisposition",
    "EvaluationResult",
    "OutboundRequest",
    "TrustedDisclosureContext",
    "TrustedLocalEgressPolicy",
    "evaluate_egress",
    "Comptroller",
    "ProviderAllowance",
    "ResourceBudget",
    "ResourceSnapshot",
    "MockProvider",
    "ProviderAdapter",
    "ProviderBroker",
    "ProviderFailure",
    "ProviderMetadata",
    "ProviderResponse",
    "ProviderResult",
    "ProviderUsage",
    "CliLimits",
    "FixtureCliTransport",
    "FixtureExecution",
    "GrokFixtureAdapter",
    "ProviderUnavailable",
    "CopilotFixtureAdapter",
    "CodexFixtureAdapter",
    "IntelligenceRouter",
    "RoutingMode",
    "RoutingResult",
    "RouteAttempt",
    "Lifecycle",
    "CollectedAdvice",
    "RoyalSeal",
    "ApprovalAction",
    "ApprovalCard",
    "DecisionCard",
]
