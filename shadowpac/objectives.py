from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum
import re
from typing import Any, Collection, Dict, Mapping, Optional, Tuple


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


_DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_TIMESTAMP_PATTERN = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?"
    r"(?:Z|[+-][0-9]{2}:[0-9]{2})$"
)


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


def _normalize_utc_datetime(value: Any, field_name: str) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError(f"{field_name} must be a timezone-aware datetime.")
    if value.tzinfo is None:
        raise ValueError(f"{field_name} must be timezone-aware.")
    try:
        if value.utcoffset() is None:
            raise ValueError(f"{field_name} must be timezone-aware.")
        return value.astimezone(timezone.utc)
    except (OverflowError, ValueError) as error:
        raise ValueError(
            f"{field_name} cannot be normalized to UTC."
        ) from error


def _parse_iso_date(value: Any, field_name: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be an ISO 8601 date string.")
    if not _DATE_PATTERN.fullmatch(value):
        raise ValueError(
            f"{field_name} must use the supported YYYY-MM-DD ISO 8601 format."
        )
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{field_name} must be a valid ISO 8601 date.") from error


def _parse_iso_datetime(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be an ISO 8601 datetime string.")
    normalized_value = value.strip()
    if not normalized_value:
        raise ValueError(f"{field_name} cannot be empty.")
    if not _TIMESTAMP_PATTERN.fullmatch(normalized_value):
        raise ValueError(
            f"{field_name} must use the supported ISO 8601 YYYY-MM-DDTHH:MM:SS "
            "with optional fractional seconds and Z or an offset."
        )
    if normalized_value.endswith("Z"):
        normalized_offset = "+00:00"
    else:
        normalized_offset = normalized_value[-6:]
        if normalized_offset[0] in ("+", "-"):
            offset_hour = int(normalized_offset[1:3])
            offset_minute = int(normalized_offset[4:6])
            if offset_hour > 23 or offset_minute > 59:
                raise ValueError(
                    f"{field_name} has an invalid ISO 8601 timezone offset."
                )
    try:
        parsed = datetime.fromisoformat(
            normalized_value[:-1] + normalized_offset
            if normalized_value.endswith("Z")
            else normalized_value
        )
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"{field_name} must be a valid ISO 8601 datetime."
        ) from error
    return _normalize_utc_datetime(parsed, field_name)


@dataclass(frozen=True)
class Objective:
    objective_id: str
    title: str
    description: str
    work_type: WorkType
    status: ObjectiveStatus = ObjectiveStatus.DRAFT
    constraints: Tuple[str, ...] = ()
    success_criteria: Tuple[str, ...] = ()
    created_at: Optional[datetime] = None
    target_date: Optional[date] = None
    review_interval_days: Optional[int] = None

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

        object.__setattr__(
            self,
            "created_at",
            _normalize_utc_datetime(self.created_at, "created_at"),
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

        created_at = _parse_iso_datetime(
            serialized["created_at"], "created_at"
        )

        target_date_value = serialized.get("target_date")
        target_date = None
        if target_date_value is not None:
            target_date = _parse_iso_date(target_date_value, "target_date")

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
