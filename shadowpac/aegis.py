from dataclasses import dataclass
from enum import Enum
import json
import re
import unicodedata
from types import MappingProxyType
from typing import Any, Mapping, Optional, Tuple, Union


class DisclosureClassification(str, Enum):
    PUBLIC = "PUBLIC"
    PRIVATE = "PRIVATE"
    SENSITIVE = "SENSITIVE"
    UNKNOWN = "UNKNOWN"


class DisclosureDisposition(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"


def _normalized_name(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be nonempty text.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{field_name} contains malformed Unicode.") from error
    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    if any(unicodedata.category(char) in ("Cc", "Cf", "Cs") for char in normalized):
        raise ValueError(f"{field_name} contains disallowed control characters.")
    if not normalized:
        raise ValueError(f"{field_name} must be nonempty text.")
    return normalized


def _normalized_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be nonempty text.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{field_name} contains malformed Unicode.") from error
    if any(unicodedata.category(char) in ("Cc", "Cf", "Cs") for char in value):
        raise ValueError(f"{field_name} contains disallowed control characters.")
    normalized = unicodedata.normalize("NFKC", value).casefold()
    if not normalized.strip():
        raise ValueError(f"{field_name} must be nonempty text.")
    return normalized


def _classification(value: Any) -> DisclosureClassification:
    if isinstance(value, DisclosureClassification):
        return value
    if isinstance(value, str):
        try:
            return DisclosureClassification(value.strip().upper())
        except ValueError:
            pass
    raise ValueError("classification is unsupported.")


@dataclass(frozen=True)
class ClassifiedDisclosureValue:
    value: str
    classification: DisclosureClassification = DisclosureClassification.UNKNOWN

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise ValueError("classified value must be text.")
        object.__setattr__(
            self,
            "classification",
            _classification(self.classification),
        )


def _unique_names(values: Any, field_name: str) -> Tuple[str, ...]:
    if isinstance(values, (str, bytes, bytearray)) or not isinstance(
        values,
        (tuple, list, set, frozenset),
    ):
        raise ValueError(f"{field_name} must be a collection of names.")
    normalized = []
    seen = set()
    for value in values:
        name = _normalized_name(value, field_name)
        if name in seen:
            raise ValueError(f"{field_name} contains duplicate normalized names.")
        seen.add(name)
        normalized.append(name)
    return tuple(sorted(normalized))


@dataclass(frozen=True, init=False)
class OutboundRequest:
    destination: str
    task_type: str
    selected_fields: Tuple[str, ...]

    def __init__(
        self,
        destination: str,
        task_type: str,
        selected_fields: Any,
    ) -> None:
        object.__setattr__(
            self,
            "destination",
            _normalized_name(destination, "destination"),
        )
        object.__setattr__(
            self,
            "task_type",
            _normalized_name(task_type, "task_type"),
        )
        object.__setattr__(
            self,
            "selected_fields",
            _unique_names(selected_fields, "selected_fields"),
        )


@dataclass(frozen=True, init=False)
class TrustedDisclosureContext:
    values: Mapping[str, ClassifiedDisclosureValue]

    def __init__(
        self,
        values: Mapping[str, Union[str, ClassifiedDisclosureValue]],
    ) -> None:
        if not isinstance(values, Mapping):
            raise ValueError("trusted values must be a mapping.")
        normalized = {}
        for field_name, value in values.items():
            name = _normalized_name(field_name, "trusted field name")
            if name in normalized:
                raise ValueError(
                    "trusted values contain duplicate normalized field names."
                )
            if isinstance(value, str):
                value = ClassifiedDisclosureValue(value)
            if not isinstance(value, ClassifiedDisclosureValue):
                raise ValueError(
                    "trusted values must be classified disclosure values."
                )
            normalized[name] = value
        object.__setattr__(self, "values", MappingProxyType(normalized))


@dataclass(frozen=True, init=False)
class TrustedLocalEgressPolicy:
    rules: Mapping[Tuple[str, str], Mapping[str, DisclosureClassification]]
    policy_revision: str
    prohibited_identifiers: Tuple[str, ...]
    max_payload_bytes: int

    def __init__(
        self,
        rules: Mapping[Tuple[str, str], Mapping[str, Any]],
        policy_revision: str = "1",
        prohibited_identifiers: Any = (),
        max_payload_bytes: int = 8192,
    ) -> None:
        if not isinstance(rules, Mapping):
            raise ValueError("rules must be a destination/task mapping.")
        normalized_rules = {}
        for pair, fields in rules.items():
            if not isinstance(pair, tuple) or len(pair) != 2:
                raise ValueError("each rule key must be a destination/task pair.")
            destination = _normalized_name(pair[0], "destination")
            task_type = _normalized_name(pair[1], "task_type")
            normalized_pair = (destination, task_type)
            if normalized_pair in normalized_rules:
                raise ValueError("rules contain duplicate normalized combinations.")
            if not isinstance(fields, Mapping):
                raise ValueError("rule fields must be a mapping.")
            normalized_fields = {}
            for field_name, classification in fields.items():
                name = _normalized_name(field_name, "policy field name")
                if name in normalized_fields:
                    raise ValueError(
                        "rule contains duplicate normalized field names."
                    )
                normalized_fields[name] = _classification(classification)
            normalized_rules[normalized_pair] = MappingProxyType(
                normalized_fields
            )

        if not isinstance(policy_revision, str) or len(policy_revision) > 128:
            raise ValueError("policy_revision must be bounded text.")
        _normalized_name(policy_revision, "policy_revision")
        if isinstance(max_payload_bytes, bool) or not isinstance(
            max_payload_bytes,
            int,
        ) or max_payload_bytes <= 0:
            raise ValueError("max_payload_bytes must be a positive integer.")

        identifiers = []
        if isinstance(prohibited_identifiers, (str, bytes, bytearray)):
            raise ValueError(
                "prohibited_identifiers must be a collection of text."
            )
        try:
            for identifier in prohibited_identifiers:
                identifiers.append(
                    _normalized_text(identifier, "prohibited identifier")
                )
        except TypeError as error:
            raise ValueError(
                "prohibited_identifiers must be a collection of text."
            ) from error

        object.__setattr__(
            self,
            "rules",
            MappingProxyType(normalized_rules),
        )
        object.__setattr__(self, "policy_revision", policy_revision.strip())
        object.__setattr__(
            self,
            "prohibited_identifiers",
            tuple(sorted(set(identifiers))),
        )
        object.__setattr__(self, "max_payload_bytes", max_payload_bytes)


@dataclass(frozen=True)
class DisclosureDecision:
    destination: str
    task_type: str
    policy_revision: str
    disposition: DisclosureDisposition
    reason_codes: Tuple[str, ...]
    approved_field_names: Tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "destination",
            _normalized_name(self.destination, "destination"),
        )
        object.__setattr__(
            self,
            "task_type",
            _normalized_name(self.task_type, "task_type"),
        )
        if not isinstance(self.policy_revision, str):
            raise ValueError("policy_revision must be text.")
        if not isinstance(self.disposition, DisclosureDisposition):
            raise ValueError("disposition is unsupported.")
        object.__setattr__(
            self,
            "reason_codes",
            _unique_names(self.reason_codes, "reason_codes"),
        )
        object.__setattr__(
            self,
            "approved_field_names",
            _unique_names(
                self.approved_field_names,
                "approved_field_names",
            ),
        )


@dataclass(frozen=True)
class EvaluationResult:
    decision: DisclosureDecision
    payload: Optional[Mapping[str, str]]

    def __post_init__(self) -> None:
        if not isinstance(self.decision, DisclosureDecision):
            raise ValueError("decision must be DisclosureDecision.")
        if self.decision.disposition == DisclosureDisposition.ALLOW:
            if not isinstance(self.payload, Mapping):
                raise ValueError("allowed result requires a payload.")
            if any(
                not isinstance(name, str) or not isinstance(value, str)
                for name, value in self.payload.items()
            ):
                raise ValueError("payload must contain only text fields.")
            if set(self.payload) != set(
                self.decision.approved_field_names
            ):
                raise ValueError("payload fields do not match decision metadata.")
            object.__setattr__(
                self,
                "payload",
                MappingProxyType(dict(self.payload)),
            )
        elif self.payload is not None:
            raise ValueError("denied result cannot contain a payload.")

    @property
    def allowed(self) -> bool:
        return self.decision.disposition == DisclosureDisposition.ALLOW


_EMAIL = re.compile(
    r"(?<![\w.+-])[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?"
    r"(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+(?![\w.-])",
    re.IGNORECASE,
)
_CARD_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_CREDENTIAL = re.compile(
    r"\b(?:api[_-]?key|access[_-]?token|password|secret|authorization)"
    r"\s*[:=]\s*[A-Z0-9._~+/-]{8,}",
    re.IGNORECASE,
)
_TOKEN_PREFIX = re.compile(
    r"\b(?:sk-[A-Z0-9]{20,}|gh[pousr]_[A-Z0-9]{20,}|AKIA[A-Z0-9]{16})\b",
    re.IGNORECASE,
)


def _passes_luhn(value: str) -> bool:
    digits = [int(char) for char in value if char.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    checksum = 0
    parity = len(digits) % 2
    for index, digit in enumerate(digits):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def _inspect_content(
    text: str,
    prohibited_identifiers: Tuple[str, ...],
) -> bool:
    normalized = _normalized_text(text, "outbound value")
    if any(identifier in normalized for identifier in prohibited_identifiers):
        return False
    if _EMAIL.search(normalized) or _CREDENTIAL.search(normalized):
        return False
    if _TOKEN_PREFIX.search(normalized):
        return False
    return not any(
        _passes_luhn(match.group(0))
        for match in _CARD_CANDIDATE.finditer(normalized)
    )


def _canonical_payload_bytes(payload: Mapping[str, str]) -> bytes:
    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return serialized.encode("utf-8")


def evaluate_egress(
    policy: TrustedLocalEgressPolicy,
    request: OutboundRequest,
    context: Optional[TrustedDisclosureContext],
) -> EvaluationResult:
    if not isinstance(policy, TrustedLocalEgressPolicy):
        raise ValueError("policy must be TrustedLocalEgressPolicy.")
    if not isinstance(request, OutboundRequest):
        raise ValueError("request must be OutboundRequest.")

    reasons = []
    requested_pair = (request.destination, request.task_type)
    fields = policy.rules.get(requested_pair)
    if fields is None:
        reasons.append("destination_task_not_allowed")
        fields = {}
    if not isinstance(context, TrustedDisclosureContext):
        reasons.append("trusted_context_missing")
        context = TrustedDisclosureContext({})

    approved = {}
    approved_names = []
    for field_name in request.selected_fields:
        classification = fields.get(field_name)
        if classification != DisclosureClassification.PUBLIC:
            reasons.append("field_not_public_or_not_allowed")
            continue
        if field_name not in context.values:
            reasons.append("trusted_value_missing")
            continue
        classified_value = context.values[field_name]
        if classified_value.classification != DisclosureClassification.PUBLIC:
            reasons.append("trusted_value_not_public")
            continue
        value = classified_value.value
        try:
            if not _inspect_content(value, policy.prohibited_identifiers):
                reasons.append("content_inspection_rejected")
                continue
        except Exception:
            reasons.append("content_inspection_failed")
            continue
        approved[field_name] = value
        approved_names.append(field_name)

    if not request.selected_fields:
        reasons.append("no_fields_selected")

    if approved:
        try:
            aggregate = "".join(approved[name] for name in sorted(approved))
            if not _inspect_content(
                aggregate,
                policy.prohibited_identifiers,
            ):
                reasons.append("content_inspection_rejected")
        except Exception:
            reasons.append("content_inspection_failed")

    if not reasons:
        try:
            serialized_payload = _canonical_payload_bytes(approved)
        except Exception:
            reasons.append("payload_serialization_failed")
        else:
            if len(serialized_payload) > policy.max_payload_bytes:
                reasons.append("payload_too_large")

    reasons = tuple(sorted(set(reasons)))
    allowed = not reasons
    known_destinations = {destination for destination, _ in policy.rules}
    known_tasks = {task_type for _, task_type in policy.rules}
    decision = DisclosureDecision(
        destination=(
            request.destination
            if request.destination in known_destinations
            else "unrecognized"
        ),
        task_type=(
            request.task_type
            if request.task_type in known_tasks
            else "unrecognized"
        ),
        policy_revision=policy.policy_revision,
        disposition=(
            DisclosureDisposition.ALLOW
            if allowed
            else DisclosureDisposition.DENY
        ),
        reason_codes=reasons,
        approved_field_names=tuple(sorted(approved_names)) if allowed else (),
    )
    return EvaluationResult(
        decision=decision,
        payload=approved if allowed else None,
    )
