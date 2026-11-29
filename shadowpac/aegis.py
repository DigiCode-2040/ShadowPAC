from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Optional, Tuple


class DisclosureClassification(str, Enum):
    PUBLIC = "PUBLIC"
    PRIVATE = "PRIVATE"
    SENSITIVE = "SENSITIVE"
    UNKNOWN = "UNKNOWN"


def _enum_classification(value: Any) -> DisclosureClassification:
    if isinstance(value, DisclosureClassification):
        return value
    if isinstance(value, str):
        try:
            return DisclosureClassification(value.strip().upper())
        except ValueError:
            return DisclosureClassification.UNKNOWN
    return DisclosureClassification.UNKNOWN


def _normalize_string_collection(
    value: Any,
    field_name: str,
) -> Tuple[str, ...]:
    if isinstance(value, (str, bytes, bytearray)):
        raise ValueError(f"{field_name} must be a collection.")
    if not isinstance(value, (list, tuple, set, frozenset)):
        raise ValueError(f"{field_name} must be a collection.")

    normalized = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{field_name} contains an invalid value.")
        item = item.strip()
        if item not in normalized:
            normalized.append(item)
    return tuple(sorted(normalized))


@dataclass(frozen=True, init=False)
class OutboundRequest:
    destination: str
    task_type: str
    fields: Mapping[str, Any]
    classification: Optional[DisclosureClassification]

    def __init__(
        self,
        destination: str,
        task_type: str,
        fields: Any = None,
        selected_fields: Any = None,
        classification: Any = None,
        **unexpected: Any,
    ) -> None:
        if unexpected:
            raise ValueError("OutboundRequest contains unexpected fields.")
        if fields is None:
            fields = selected_fields
        if selected_fields is not None and fields is not selected_fields:
            raise ValueError("Specify either fields or selected_fields.")
        if fields is None:
            fields = {}
        if not isinstance(destination, str) or not destination.strip():
            raise ValueError("destination must be text.")
        if not isinstance(task_type, str) or not task_type.strip():
            raise ValueError("task_type must be text.")
        if not isinstance(fields, Mapping):
            raise ValueError("fields must be a structured mapping.")
        if any(
            not isinstance(name, str) or not name.strip()
            for name in fields
        ):
            raise ValueError("fields contains an invalid field name.")
        for name, value in fields.items():
            if isinstance(value, (Mapping, list, tuple, set, frozenset)):
                raise ValueError("fields cannot contain nested structures.")
            if not isinstance(value, (str, int, float, bool)) and value is not None:
                raise ValueError("fields contains an unsupported value.")
            if isinstance(value, float):
                if value != value or value in (float("inf"), float("-inf")):
                    raise ValueError("fields contains a malformed value.")

        object.__setattr__(self, "destination", destination.strip())
        object.__setattr__(self, "task_type", task_type.strip())
        object.__setattr__(
            self,
            "fields",
            MappingProxyType(dict(fields)),
        )
        if classification is None:
            object.__setattr__(self, "classification", None)
        else:
            object.__setattr__(
                self,
                "classification",
                _enum_classification(classification),
            )

    def to_dict(self) -> dict:
        data = {
            "destination": self.destination,
            "task_type": self.task_type,
            "fields": dict(self.fields),
        }
        if self.classification is not None:
            data["classification"] = self.classification.value
        return data


@dataclass(frozen=True, init=False)
class TrustedLocalEgressPolicy:
    destinations: Tuple[str, ...]
    task_types: Tuple[str, ...]
    allowed_fields: Mapping[str, DisclosureClassification]

    def __init__(
        self,
        destinations: Any = (),
        task_types: Any = (),
        allowed_fields: Any = None,
        public_fields: Any = None,
        field_classifications: Any = None,
        fields: Any = None,
        allowed_destinations: Any = None,
        allowed_task_types: Any = None,
        **unexpected: Any,
    ) -> None:
        if unexpected:
            raise ValueError("TrustedLocalEgressPolicy contains unexpected fields.")
        if allowed_destinations is not None:
            if destinations:
                raise ValueError(
                    "Specify either destinations or allowed_destinations."
                )
            destinations = allowed_destinations
        if allowed_task_types is not None:
            if task_types:
                raise ValueError(
                    "Specify either task_types or allowed_task_types."
                )
            task_types = allowed_task_types

        if allowed_fields is None:
            allowed_fields = {}
        if public_fields is not None:
            if allowed_fields:
                raise ValueError(
                    "Specify either allowed_fields or public_fields."
                )
            allowed_fields = {
                name: DisclosureClassification.PUBLIC
                for name in _normalize_string_collection(
                    public_fields,
                    "public_fields",
                )
            }
        if field_classifications is not None:
            if allowed_fields:
                raise ValueError(
                    "Specify either allowed_fields or field_classifications."
                )
            allowed_fields = field_classifications
        if fields is not None:
            if allowed_fields:
                raise ValueError(
                    "Specify either allowed_fields or fields."
                )
            allowed_fields = fields

        if not isinstance(allowed_fields, Mapping):
            raise ValueError("allowed_fields must be a mapping.")

        normalized_fields = {}
        for name, classification in allowed_fields.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("allowed_fields contains an invalid field name.")
            normalized = _enum_classification(classification)
            if normalized not in (
                DisclosureClassification.PUBLIC,
                DisclosureClassification.PRIVATE,
                DisclosureClassification.SENSITIVE,
                DisclosureClassification.UNKNOWN,
            ):
                raise ValueError("allowed_fields contains an invalid classification.")
            normalized_fields[name.strip()] = normalized

        object.__setattr__(
            self,
            "destinations",
            _normalize_string_collection(destinations, "destinations"),
        )
        object.__setattr__(
            self,
            "task_types",
            _normalize_string_collection(task_types, "task_types"),
        )
        object.__setattr__(
            self,
            "allowed_fields",
            MappingProxyType(normalized_fields),
        )

    @property
    def public_fields(self) -> Tuple[str, ...]:
        return tuple(sorted(
            name
            for name, classification in self.allowed_fields.items()
            if classification == DisclosureClassification.PUBLIC
        ))

    @property
    def field_classifications(
        self,
    ) -> Mapping[str, DisclosureClassification]:
        return self.allowed_fields

    def to_dict(self) -> dict:
        return {
            "destinations": list(self.destinations),
            "task_types": list(self.task_types),
            "allowed_fields": {
                name: classification.value
                for name, classification in sorted(
                    self.allowed_fields.items()
                )
            },
        }

    def evaluate(self, request: OutboundRequest) -> "EvaluationResult":
        return evaluate_egress(self, request)


@dataclass(frozen=True)
class EvaluationResult:
    allowed: bool
    payload: Optional[Mapping[str, Any]]
    reasons: Tuple[str, ...]

    def __post_init__(self) -> None:
        if self.allowed:
            if not isinstance(self.payload, Mapping):
                raise ValueError("A successful evaluation requires a payload.")
            object.__setattr__(
                self,
                "payload",
                MappingProxyType(dict(self.payload)),
            )
        else:
            if self.payload is not None:
                raise ValueError("A denied evaluation must not contain a payload.")

        object.__setattr__(self, "reasons", tuple(dict.fromkeys(
            reason
            for reason in self.reasons
            if isinstance(reason, str) and reason
        )))

    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "payload": (
                dict(self.payload)
                if self.payload is not None
                else None
            ),
            "reasons": list(self.reasons),
        }


def evaluate_egress(
    policy: Any,
    request: Any,
) -> EvaluationResult:
    if isinstance(policy, OutboundRequest) and isinstance(
        request,
        TrustedLocalEgressPolicy,
    ):
        policy, request = request, policy
    if not isinstance(policy, TrustedLocalEgressPolicy):
        return EvaluationResult(False, None, ("invalid_policy",))
    if not isinstance(request, OutboundRequest):
        return EvaluationResult(False, None, ("invalid_request",))

    reasons = []
    if (
        request.classification is not None
        and request.classification != DisclosureClassification.PUBLIC
    ):
        reasons.append("request_classification_not_public")
    if request.destination not in policy.destinations:
        reasons.append("destination_not_allowed")
    if request.task_type not in policy.task_types:
        reasons.append("task_type_not_allowed")

    approved = {}
    for name, value in request.fields.items():
        classification = policy.allowed_fields.get(name)
        if classification is None:
            reasons.append("field_not_allowed")
            continue
        if classification != DisclosureClassification.PUBLIC:
            reasons.append("classification_not_public")
            continue
        approved[name] = value

    if reasons:
        return EvaluationResult(False, None, tuple(sorted(set(reasons))))
    if not request.fields:
        return EvaluationResult(
            False,
            None,
            ("no_approved_fields",),
        )
    return EvaluationResult(True, approved, ())


class Aegis:
    def __init__(self, policy: TrustedLocalEgressPolicy) -> None:
        if not isinstance(policy, TrustedLocalEgressPolicy):
            raise ValueError("policy must be TrustedLocalEgressPolicy.")
        self._policy = policy

    @property
    def policy(self) -> TrustedLocalEgressPolicy:
        return self._policy

    def evaluate(self, request: OutboundRequest) -> EvaluationResult:
        return evaluate_egress(self._policy, request)


def build_outbound_payload(
    policy: TrustedLocalEgressPolicy,
    request: OutboundRequest,
) -> EvaluationResult:
    if isinstance(policy, OutboundRequest) and isinstance(
        request,
        TrustedLocalEgressPolicy,
    ):
        policy, request = request, policy
    return evaluate_egress(policy, request)
