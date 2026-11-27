from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Collection, Dict, Mapping, Optional, Tuple

from .objectives import (
    _normalize_string_collection,
    _normalize_utc_datetime,
    _parse_iso_datetime,
    _require_nonempty_string,
)


class TaskType(str, Enum):
    RESEARCH = "RESEARCH"
    ANALYSIS = "ANALYSIS"
    DRAFTING = "DRAFTING"
    VALIDATION = "VALIDATION"


class SourceType(str, Enum):
    SYNTHETIC = "SYNTHETIC"
    WEB_PAGE = "WEB_PAGE"
    REPOSITORY = "REPOSITORY"
    DOCUMENT = "DOCUMENT"


class EvidenceLevel(str, Enum):
    SYNTHETIC = "SYNTHETIC"
    DOCUMENTATION_REVIEWED = "DOCUMENTATION_REVIEWED"
    SOURCE_INSPECTED = "SOURCE_INSPECTED"
    BEHAVIOR_TESTED = "BEHAVIOR_TESTED"


def _enum_value(value: Any, enum_type: Any, field_name: str) -> Any:
    if isinstance(value, enum_type):
        return value
    if isinstance(value, str):
        try:
            return enum_type(value)
        except ValueError as error:
            raise ValueError(f"{field_name} is unsupported.") from error
    raise ValueError(f"{field_name} is unsupported.")


def _serialized_mapping(
    serialized: Any, contract_name: str
) -> Mapping[str, Any]:
    if not isinstance(serialized, Mapping):
        raise ValueError(f"Serialized {contract_name} must be a mapping.")
    return serialized


def _check_fields(
    serialized: Mapping[str, Any],
    required_fields: Collection[str],
    allowed_fields: Collection[str],
    contract_name: str,
) -> None:
    missing_fields = set(required_fields) - serialized.keys()
    unexpected_fields = serialized.keys() - set(allowed_fields)
    if missing_fields:
        raise ValueError(
            f"Missing serialized {contract_name} fields: "
            + ", ".join(sorted(missing_fields))
            + "."
        )
    if unexpected_fields:
        raise ValueError(
            f"Unexpected serialized {contract_name} fields: "
            + ", ".join(sorted(str(field) for field in unexpected_fields))
            + "."
        )


@dataclass(frozen=True)
class DelegatedTicket:
    ticket_id: str
    objective_id: str
    requested_by: str
    task_type: TaskType
    instruction: str
    constraints: Tuple[str, ...]
    expected_output: str
    created_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "ticket_id",
            _require_nonempty_string(self.ticket_id, "ticket_id")
        )
        object.__setattr__(
            self, "objective_id",
            _require_nonempty_string(self.objective_id, "objective_id")
        )
        object.__setattr__(
            self, "requested_by",
            _require_nonempty_string(self.requested_by, "requested_by")
        )
        object.__setattr__(
            self, "instruction",
            _require_nonempty_string(self.instruction, "instruction")
        )
        object.__setattr__(
            self, "expected_output",
            _require_nonempty_string(self.expected_output, "expected_output")
        )
        object.__setattr__(
            self, "task_type",
            _enum_value(self.task_type, TaskType, "task_type")
        )
        object.__setattr__(
            self, "constraints",
            _normalize_string_collection(self.constraints, "constraints")
        )
        object.__setattr__(
            self, "created_at",
            _normalize_utc_datetime(self.created_at, "created_at")
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ticket_id": self.ticket_id,
            "objective_id": self.objective_id,
            "requested_by": self.requested_by,
            "task_type": self.task_type.value,
            "instruction": self.instruction,
            "constraints": list(self.constraints),
            "expected_output": self.expected_output,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "DelegatedTicket":
        data = _serialized_mapping(serialized, "delegated ticket")
        required = {
            "ticket_id", "objective_id", "requested_by", "task_type",
            "instruction", "constraints", "expected_output", "created_at",
        }
        _check_fields(data, required, required, "delegated ticket")
        return cls(
            ticket_id=data["ticket_id"],
            objective_id=data["objective_id"],
            requested_by=data["requested_by"],
            task_type=data["task_type"],
            instruction=data["instruction"],
            constraints=data["constraints"],
            expected_output=data["expected_output"],
            created_at=_parse_iso_datetime(data["created_at"], "created_at"),
        )


@dataclass(frozen=True)
class SourceProvenance:
    source_type: SourceType
    source_ref: str
    title: str
    retrieved_at: Optional[datetime] = None
    revision: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "source_type",
            _enum_value(self.source_type, SourceType, "source_type")
        )
        object.__setattr__(
            self, "source_ref",
            _require_nonempty_string(self.source_ref, "source_ref")
        )
        object.__setattr__(
            self, "title",
            _require_nonempty_string(self.title, "title")
        )
        if self.retrieved_at is not None:
            object.__setattr__(
                self, "retrieved_at",
                _normalize_utc_datetime(self.retrieved_at, "retrieved_at")
            )
        if self.revision is not None:
            object.__setattr__(
                self, "revision",
                _require_nonempty_string(self.revision, "revision")
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_type": self.source_type.value,
            "source_ref": self.source_ref,
            "title": self.title,
            "retrieved_at": (
                self.retrieved_at.isoformat()
                if self.retrieved_at is not None
                else None
            ),
            "revision": self.revision,
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "SourceProvenance":
        data = _serialized_mapping(serialized, "source provenance")
        required = {"source_type", "source_ref", "title"}
        allowed = required | {"retrieved_at", "revision"}
        _check_fields(data, required, allowed, "source provenance")
        retrieved_at = data.get("retrieved_at")
        if retrieved_at is not None:
            retrieved_at = _parse_iso_datetime(retrieved_at, "retrieved_at")
        revision = data.get("revision")
        return cls(
            source_type=data["source_type"],
            source_ref=data["source_ref"],
            title=data["title"],
            retrieved_at=retrieved_at,
            revision=revision,
        )


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    ticket_id: str
    summary: str
    provenance: SourceProvenance
    evidence_level: EvidenceLevel
    limitations: Tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "evidence_id",
            _require_nonempty_string(self.evidence_id, "evidence_id")
        )
        object.__setattr__(
            self, "ticket_id",
            _require_nonempty_string(self.ticket_id, "ticket_id")
        )
        object.__setattr__(
            self, "summary",
            _require_nonempty_string(self.summary, "summary")
        )
        if not isinstance(self.provenance, SourceProvenance):
            raise ValueError("provenance must be SourceProvenance.")
        object.__setattr__(
            self, "evidence_level",
            _enum_value(
                self.evidence_level,
                EvidenceLevel,
                "evidence_level",
            )
        )
        object.__setattr__(
            self, "limitations",
            _normalize_string_collection(self.limitations, "limitations")
        )

        synthetic_provenance = (
            self.provenance.source_type == SourceType.SYNTHETIC
        )
        synthetic_evidence = (
            self.evidence_level == EvidenceLevel.SYNTHETIC
        )
        if synthetic_provenance != synthetic_evidence:
            raise ValueError(
                "Synthetic provenance and synthetic evidence levels must agree."
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "ticket_id": self.ticket_id,
            "summary": self.summary,
            "provenance": self.provenance.to_dict(),
            "evidence_level": self.evidence_level.value,
            "limitations": list(self.limitations),
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "Evidence":
        data = _serialized_mapping(serialized, "evidence")
        required = {
            "evidence_id", "ticket_id", "summary", "provenance",
            "evidence_level", "limitations",
        }
        _check_fields(data, required, required, "evidence")
        provenance = data["provenance"]
        if not isinstance(provenance, Mapping):
            raise ValueError("provenance must be a serialized SourceProvenance.")
        return cls(
            evidence_id=data["evidence_id"],
            ticket_id=data["ticket_id"],
            summary=data["summary"],
            provenance=SourceProvenance.from_dict(provenance),
            evidence_level=data["evidence_level"],
            limitations=data["limitations"],
        )
