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
    Aegis,
    DisclosureClassification,
    EvaluationResult,
    OutboundRequest,
    TrustedLocalEgressPolicy,
    build_outbound_payload,
    evaluate_egress,
)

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
    "Aegis",
    "DisclosureClassification",
    "EvaluationResult",
    "OutboundRequest",
    "TrustedLocalEgressPolicy",
    "build_outbound_payload",
    "evaluate_egress",
]
