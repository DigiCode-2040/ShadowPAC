from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
import re
from typing import Any, Collection, Dict, Mapping, Optional, Tuple

from .objectives import (
    _normalize_string_collection,
    _normalize_utc_datetime,
    _parse_iso_date,
    _parse_iso_datetime,
    _require_nonempty_string,
)


class Disposition(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    DEFERRED = "DEFERRED"
    SAVED = "SAVED"
    IGNORED = "IGNORED"


class OutcomeStatus(str, Enum):
    SUCCESS = "SUCCESS"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    FAILURE = "FAILURE"
    INCONCLUSIVE = "INCONCLUSIVE"


MAX_COST_INTEGER_DIGITS = 18
MAX_COST_FRACTION_DIGITS = 8
MAX_COST_STRING_LENGTH = 64
_DECIMAL_STRING_PATTERN = re.compile(
    r"^[0-9]+(?:\.[0-9]{1,8})?$"
)


def _enum_value(value: Any, enum_type: Any, field_name: str) -> Any:
    if isinstance(value, enum_type):
        return value
    if isinstance(value, str):
        try:
            return enum_type(value)
        except ValueError as error:
            raise ValueError(f"{field_name} is unsupported.") from error
    raise ValueError(f"{field_name} is unsupported.")


def _serialized_mapping(serialized: Any, contract_name: str) -> Mapping[str, Any]:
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
class CostEstimate:
    amount: Decimal
    currency: str
    basis: str

    def __post_init__(self) -> None:
        if isinstance(self.amount, bool) or isinstance(self.amount, float):
            raise ValueError("amount must be a nonnegative decimal.")
        if isinstance(self.amount, str):
            if len(self.amount) > MAX_COST_STRING_LENGTH:
                raise ValueError("amount string exceeds the supported length.")
            if not _DECIMAL_STRING_PATTERN.fullmatch(self.amount):
                raise ValueError(
                    "amount must use a plain ASCII decimal string."
                )
        if isinstance(self.amount, (Decimal, int, str)):
            try:
                amount = Decimal(str(self.amount))
            except (InvalidOperation, TypeError, ValueError) as error:
                raise ValueError("amount must be a valid decimal.") from error
        else:
            raise ValueError("amount must be a nonnegative decimal.")
        if not amount.is_finite():
            raise ValueError("amount must be finite.")
        if amount.is_signed():
            raise ValueError("amount must not have an explicit sign.")
        if amount < 0:
            raise ValueError("amount must be nonnegative.")

        decimal_tuple = amount.as_tuple()
        if decimal_tuple.exponent not in ("F", "n", "N"):
            exponent = decimal_tuple.exponent
        else:
            raise ValueError("amount has an unsupported exponent.")

        integer_digits = max(amount.adjusted() + 1, 0) if amount != 0 else 1
        if integer_digits > MAX_COST_INTEGER_DIGITS:
            raise ValueError("amount exceeds the supported integer digit limit.")
        fractional_digits = max(-exponent, 0)
        if fractional_digits > MAX_COST_FRACTION_DIGITS:
            raise ValueError("amount exceeds the supported fractional digit limit.")
        object.__setattr__(self, "amount", amount)

        if not isinstance(self.currency, str):
            raise ValueError("currency must be a three-letter uppercase code.")
        if len(self.currency) != 3 or not self.currency.isascii():
            raise ValueError("currency must be a three-letter uppercase code.")
        if not self.currency.isalpha() or not self.currency.isupper():
            raise ValueError("currency must be a three-letter uppercase code.")
        object.__setattr__(self, "basis", _require_nonempty_string(
            self.basis, "basis"
        ))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "amount": format(self.amount, "f"),
            "currency": self.currency,
            "basis": self.basis,
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "CostEstimate":
        data = _serialized_mapping(serialized, "cost estimate")
        required = {"amount", "currency", "basis"}
        _check_fields(data, required, required, "cost estimate")
        if not isinstance(data["amount"], str):
            raise ValueError("serialized amount must be a decimal string.")
        return cls(
            amount=data["amount"],
            currency=data["currency"],
            basis=data["basis"],
        )


@dataclass(frozen=True)
class ProposalRecord:
    proposal_id: str
    objective_id: str
    title: str
    summary: str
    proposed_action: str
    rationale: str
    evidence_ids: Tuple[str, ...]
    risks: Tuple[str, ...]
    limitations: Tuple[str, ...]
    created_at: datetime
    estimated_cost: Optional[CostEstimate] = None
    estimated_effort: Optional[str] = None
    target_date: Optional[date] = None

    def __post_init__(self) -> None:
        for field_name in (
            "proposal_id",
            "objective_id",
            "title",
            "summary",
            "proposed_action",
            "rationale",
        ):
            object.__setattr__(
                self,
                field_name,
                _require_nonempty_string(
                    getattr(self, field_name), field_name
                ),
            )
        object.__setattr__(
            self,
            "evidence_ids",
            _normalize_string_collection(self.evidence_ids, "evidence_ids"),
        )
        object.__setattr__(
            self,
            "risks",
            _normalize_string_collection(self.risks, "risks"),
        )
        object.__setattr__(
            self,
            "limitations",
            _normalize_string_collection(self.limitations, "limitations"),
        )
        object.__setattr__(
            self,
            "created_at",
            _normalize_utc_datetime(self.created_at, "created_at"),
        )
        if self.estimated_cost is not None and not isinstance(
            self.estimated_cost, CostEstimate
        ):
            raise ValueError("estimated_cost must be CostEstimate.")
        if self.estimated_effort is not None:
            object.__setattr__(
                self,
                "estimated_effort",
                _require_nonempty_string(
                    self.estimated_effort, "estimated_effort"
                ),
            )
        if self.target_date is not None:
            if isinstance(self.target_date, datetime):
                raise ValueError("target_date must be an ISO 8601 date.")
            if not isinstance(self.target_date, date):
                raise ValueError("target_date must be an ISO 8601 date.")
            if self.target_date < self.created_at.date():
                raise ValueError("target_date cannot precede created_at.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "objective_id": self.objective_id,
            "title": self.title,
            "summary": self.summary,
            "proposed_action": self.proposed_action,
            "rationale": self.rationale,
            "evidence_ids": list(self.evidence_ids),
            "risks": list(self.risks),
            "limitations": list(self.limitations),
            "created_at": self.created_at.isoformat(),
            "estimated_cost": (
                self.estimated_cost.to_dict()
                if self.estimated_cost is not None
                else None
            ),
            "estimated_effort": self.estimated_effort,
            "target_date": (
                self.target_date.isoformat()
                if self.target_date is not None
                else None
            ),
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "ProposalRecord":
        data = _serialized_mapping(serialized, "proposal record")
        required = {
            "proposal_id",
            "objective_id",
            "title",
            "summary",
            "proposed_action",
            "rationale",
            "evidence_ids",
            "risks",
            "limitations",
            "created_at",
        }
        allowed = required | {
            "estimated_cost",
            "estimated_effort",
            "target_date",
        }
        _check_fields(data, required, allowed, "proposal record")

        estimated_cost = data.get("estimated_cost")
        if estimated_cost is not None:
            if not isinstance(estimated_cost, Mapping):
                raise ValueError("estimated_cost must be a serialized CostEstimate.")
            estimated_cost = CostEstimate.from_dict(estimated_cost)

        target_date = data.get("target_date")
        if target_date is not None:
            target_date = _parse_iso_date(target_date, "target_date")

        return cls(
            proposal_id=data["proposal_id"],
            objective_id=data["objective_id"],
            title=data["title"],
            summary=data["summary"],
            proposed_action=data["proposed_action"],
            rationale=data["rationale"],
            evidence_ids=data["evidence_ids"],
            risks=data["risks"],
            limitations=data["limitations"],
            created_at=_parse_iso_datetime(data["created_at"], "created_at"),
            estimated_cost=estimated_cost,
            estimated_effort=data.get("estimated_effort"),
            target_date=target_date,
        )


@dataclass(frozen=True)
class DecisionRecord:
    decision_id: str
    proposal_id: str
    disposition: Disposition
    decided_by: str
    decided_at: datetime
    notes: Optional[str] = None

    def __post_init__(self) -> None:
        for field_name in ("decision_id", "proposal_id", "decided_by"):
            object.__setattr__(
                self,
                field_name,
                _require_nonempty_string(
                    getattr(self, field_name), field_name
                ),
            )
        object.__setattr__(
            self,
            "disposition",
            _enum_value(self.disposition, Disposition, "disposition"),
        )
        object.__setattr__(
            self,
            "decided_at",
            _normalize_utc_datetime(self.decided_at, "decided_at"),
        )
        if self.notes is not None:
            object.__setattr__(
                self,
                "notes",
                _require_nonempty_string(self.notes, "notes"),
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "proposal_id": self.proposal_id,
            "disposition": self.disposition.value,
            "decided_by": self.decided_by,
            "decided_at": self.decided_at.isoformat(),
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "DecisionRecord":
        data = _serialized_mapping(serialized, "decision record")
        required = {
            "decision_id",
            "proposal_id",
            "disposition",
            "decided_by",
            "decided_at",
        }
        allowed = required | {"notes"}
        _check_fields(data, required, allowed, "decision record")
        return cls(
            decision_id=data["decision_id"],
            proposal_id=data["proposal_id"],
            disposition=data["disposition"],
            decided_by=data["decided_by"],
            decided_at=_parse_iso_datetime(data["decided_at"], "decided_at"),
            notes=data.get("notes"),
        )


@dataclass(frozen=True)
class OutcomeRecord:
    outcome_id: str
    objective_id: str
    summary: str
    observed_at: datetime
    outcome_status: OutcomeStatus
    lessons: Tuple[str, ...]
    limitations: Tuple[str, ...]
    proposal_id: Optional[str] = None
    evidence_ids: Tuple[str, ...] = ()
    actual_cost: Optional[CostEstimate] = None

    def __post_init__(self) -> None:
        for field_name in ("outcome_id", "objective_id", "summary"):
            object.__setattr__(
                self,
                field_name,
                _require_nonempty_string(
                    getattr(self, field_name), field_name
                ),
            )
        object.__setattr__(
            self,
            "observed_at",
            _normalize_utc_datetime(self.observed_at, "observed_at"),
        )
        object.__setattr__(
            self,
            "outcome_status",
            _enum_value(
                self.outcome_status,
                OutcomeStatus,
                "outcome_status",
            ),
        )
        object.__setattr__(
            self,
            "lessons",
            _normalize_string_collection(self.lessons, "lessons"),
        )
        object.__setattr__(
            self,
            "limitations",
            _normalize_string_collection(self.limitations, "limitations"),
        )
        if self.proposal_id is not None:
            object.__setattr__(
                self,
                "proposal_id",
                _require_nonempty_string(self.proposal_id, "proposal_id"),
            )
        object.__setattr__(
            self,
            "evidence_ids",
            _normalize_string_collection(
                self.evidence_ids, "evidence_ids"
            ),
        )
        if self.actual_cost is not None and not isinstance(
            self.actual_cost, CostEstimate
        ):
            raise ValueError("actual_cost must be CostEstimate.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "outcome_id": self.outcome_id,
            "objective_id": self.objective_id,
            "summary": self.summary,
            "observed_at": self.observed_at.isoformat(),
            "outcome_status": self.outcome_status.value,
            "lessons": list(self.lessons),
            "limitations": list(self.limitations),
            "proposal_id": self.proposal_id,
            "evidence_ids": list(self.evidence_ids),
            "actual_cost": (
                self.actual_cost.to_dict()
                if self.actual_cost is not None
                else None
            ),
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "OutcomeRecord":
        data = _serialized_mapping(serialized, "outcome record")
        required = {
            "outcome_id",
            "objective_id",
            "summary",
            "observed_at",
            "outcome_status",
            "lessons",
            "limitations",
        }
        allowed = required | {
            "proposal_id",
            "evidence_ids",
            "actual_cost",
        }
        _check_fields(data, required, allowed, "outcome record")

        actual_cost = data.get("actual_cost")
        if actual_cost is not None:
            if not isinstance(actual_cost, Mapping):
                raise ValueError("actual_cost must be a serialized CostEstimate.")
            actual_cost = CostEstimate.from_dict(actual_cost)

        return cls(
            outcome_id=data["outcome_id"],
            objective_id=data["objective_id"],
            summary=data["summary"],
            observed_at=_parse_iso_datetime(
                data["observed_at"], "observed_at"
            ),
            outcome_status=data["outcome_status"],
            lessons=data["lessons"],
            limitations=data["limitations"],
            proposal_id=data.get("proposal_id"),
            evidence_ids=data.get("evidence_ids", []),
            actual_cost=actual_cost,
        )
