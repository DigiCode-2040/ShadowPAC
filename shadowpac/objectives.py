from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Collection, Dict, Mapping, Tuple


class WorkType(str, Enum):
    TASK = "TASK"
    PROJECT = "PROJECT"
    INITIATIVE = "INITIATIVE"


class ObjectiveStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


def _require_nonempty_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_name} cannot be empty.")
    return normalized


def _normalize_string_collection(
    value: Collection[str], field_name: str
) -> Tuple[str, ...]:
    if isinstance(value, (str, bytes, bytearray)):
        raise ValueError(f"{field_name} must be a collection of nonempty strings.")
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{field_name} must be a collection of nonempty strings.")

    normalized = []
    for item in value:
        normalized.append(_require_nonempty_string(item, f"{field_name} item"))
    return tuple(normalized)


@dataclass(frozen=True)
class Objective:
    objective_id: str
    title: str
    description: str
    work_type: WorkType
    status: ObjectiveStatus = ObjectiveStatus.DRAFT
    constraints: Tuple[str, ...] = ()
    success_criteria: Tuple[str, ...] = ()
    created_at: datetime = None
    target_date: date = None
    review_interval_days: int = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "objective_id",
            _require_nonempty_string(self.objective_id, "objective_id"),
        )
        object.__setattr__(
            self,
            "title",
            _require_nonempty_string(self.title, "title"),
        )
        object.__setattr__(
            self,
            "description",
            _require_nonempty_string(self.description, "description"),
        )

        if isinstance(self.work_type, WorkType):
            work_type = self.work_type
        elif isinstance(self.work_type, str):
            try:
                work_type = WorkType(self.work_type)
            except ValueError as error:
                raise ValueError("work_type is unsupported.") from error
        else:
            raise ValueError("work_type is unsupported.")
        object.__setattr__(self, "work_type", work_type)

        if isinstance(self.status, ObjectiveStatus):
            status = self.status
        elif isinstance(self.status, str):
            try:
                status = ObjectiveStatus(self.status)
            except ValueError as error:
                raise ValueError("status is unsupported.") from error
        else:
            raise ValueError("status is unsupported.")
        object.__setattr__(self, "status", status)

        object.__setattr__(
            self,
            "constraints",
            _normalize_string_collection(self.constraints, "constraints"),
        )
        object.__setattr__(
            self,
            "success_criteria",
            _normalize_string_collection(
                self.success_criteria, "success_criteria"
            ),
        )

        if not isinstance(self.created_at, datetime):
            raise ValueError("created_at must be a timezone-aware datetime.")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware.")
        object.__setattr__(
            self,
            "created_at",
            self.created_at.astimezone(timezone.utc),
        )

        if self.target_date is not None:
            if isinstance(self.target_date, datetime):
                raise ValueError("target_date must be an ISO 8601 date.")
            if not isinstance(self.target_date, date):
                raise ValueError("target_date must be an ISO 8601 date.")
            if self.target_date < self.created_at.date():
                raise ValueError("target_date cannot precede created_at.")

        if self.review_interval_days is not None:
            if isinstance(self.review_interval_days, bool):
                raise ValueError("review_interval_days must be a positive integer.")
            if (
                not isinstance(self.review_interval_days, int)
                or self.review_interval_days <= 0
            ):
                raise ValueError("review_interval_days must be a positive integer.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "objective_id": self.objective_id,
            "title": self.title,
            "description": self.description,
            "work_type": self.work_type.value,
            "status": self.status.value,
            "constraints": list(self.constraints),
            "success_criteria": list(self.success_criteria),
            "created_at": self.created_at.isoformat(),
            "target_date": (
                self.target_date.isoformat()
                if self.target_date is not None
                else None
            ),
            "review_interval_days": self.review_interval_days,
        }

    @classmethod
    def from_dict(cls, serialized: Mapping[str, Any]) -> "Objective":
        if not isinstance(serialized, Mapping):
            raise ValueError("Serialized objective must be a mapping.")

        required_fields = {
            "objective_id",
            "title",
            "description",
            "work_type",
            "created_at",
            "constraints",
            "success_criteria",
        }
        allowed_fields = required_fields | {
            "status",
            "constraints",
            "success_criteria",
            "target_date",
            "review_interval_days",
        }
        missing_fields = required_fields - serialized.keys()
        unexpected_fields = serialized.keys() - allowed_fields
        if missing_fields:
            raise ValueError(
                "Missing serialized objective fields: "
                + ", ".join(sorted(missing_fields))
                + "."
            )
        if unexpected_fields:
            raise ValueError(
                "Unexpected serialized objective fields: "
                + ", ".join(sorted(str(field) for field in unexpected_fields))
                + "."
            )

        status = serialized.get("status", ObjectiveStatus.DRAFT.value)
        constraints = serialized.get("constraints", [])
        success_criteria = serialized.get("success_criteria", [])

        if not isinstance(serialized["created_at"], str):
            raise ValueError("created_at must be an ISO 8601 string.")
        created_at_text = serialized["created_at"]
        if not created_at_text.strip():
            raise ValueError("created_at cannot be empty.")
        try:
            created_at = datetime.fromisoformat(
                created_at_text.replace("Z", "+00:00")
            )
        except (TypeError, ValueError) as error:
            raise ValueError("created_at must be a valid ISO 8601 datetime.") from error

        target_date_value = serialized.get("target_date")
        target_date = None
        if target_date_value is not None:
            if not isinstance(target_date_value, str):
                raise ValueError("target_date must be an ISO 8601 date string.")
            if not target_date_value.strip():
                raise ValueError("target_date cannot be empty.")
            try:
                target_date = date.fromisoformat(target_date_value)
            except (TypeError, ValueError) as error:
                raise ValueError("target_date must be a valid ISO 8601 date.") from error

        return cls(
            objective_id=serialized["objective_id"],
            title=serialized["title"],
            description=serialized["description"],
            work_type=serialized["work_type"],
            status=status,
            constraints=constraints,
            success_criteria=success_criteria,
            created_at=created_at,
            target_date=target_date,
            review_interval_days=serialized.get("review_interval_days"),
        )
