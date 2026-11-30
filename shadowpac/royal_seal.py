"""Local, single-session, exact-action approval for synthetic plan decisions
and exclusive Markdown exports. Not authentication or a general executor.
"""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic
from typing import Optional

from .delegation import EvidenceLevel
from .lifecycle import Lifecycle
from .objectives import ObjectiveStatus
from .records import DecisionRecord, Disposition
from .workflow import resolve_proposal_path


class ApprovalAction(str, Enum):
    PLAN_DECISION = "plan_decision"
    SAVE_REPORT = "save_report"


_PLAN_DISPOSITIONS = (Disposition.APPROVED, Disposition.REJECTED,
                      Disposition.REVISION_REQUESTED, Disposition.DEFERRED)


def _json(value):
    # Escapes terminal controls and makes the reviewed snapshot deterministic.
    return json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_json(value).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class DecisionCard:
    proposal_id: str
    preview: str = field(repr=False)
    fingerprint: str


@dataclass(frozen=True)
class ApprovalCard:
    request_id: str
    action: ApprovalAction
    preview: str = field(repr=False)
    confirmation: str = field(repr=False)
    expires_in_seconds: int


@dataclass(frozen=True)
class _Pending:
    card: ApprovalCard
    proposal_id: str
    fingerprint: str
    deadline: float
    disposition: Optional[Disposition] = None
    path: Optional[Path] = None
    report: bytes = field(default=b'', repr=False)


class RoyalSeal:
    """One outstanding request per trusted local UI session.

    Consumes on every confirmation attempt, including mismatch, expiry and
    write failure. Restart loses all pending requests. Archived decisions are
    history, never bearer credentials. No external actions are supported.
    """
    def __init__(self, lifecycle: Lifecycle, ttl_seconds=300):
        if type(lifecycle) is not Lifecycle or type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 300:
            raise ValueError("Invalid local approval session.")
        self._lifecycle = lifecycle
        self._ttl = ttl_seconds
        self._pending = None
        self._lock = Lock()

    def _snapshot(self, proposal_id):
        proposal = self._lifecycle.proposal(proposal_id)
        objective = self._lifecycle.objective(proposal.objective_id)
        evidence = {item.evidence_id: item for item in self._lifecycle.evidence_for(objective.objective_id)}
        if (not proposal.evidence_ids or any(eid not in evidence or
                evidence[eid].evidence_level is not EvidenceLevel.SYNTHETIC for eid in proposal.evidence_ids)):
            raise ValueError("Only proposals with synthetic supporting evidence are supported.")
        decisions = self._lifecycle.archive.list_decisions(proposal_id)
        return {"label": "SYNTHETIC ONLY — not verified research or execution authority",
                "objective": objective.to_dict(), "proposal": proposal.to_dict(),
                "supporting_evidence": [evidence[eid].to_dict() for eid in proposal.evidence_ids],
                "decision_history": [decision.to_dict() for decision in decisions],
                "plan_actions": [item.value for item in _PLAN_DISPOSITIONS]}

    def decision_card(self, proposal_id):
        snapshot = self._snapshot(proposal_id)
        return DecisionCard(proposal_id, _json(snapshot), _digest(snapshot))

    def _issue(self, action, proposal_id, preview, fingerprint, **kwargs):
        nonce = secrets.token_hex(16)
        card = ApprovalCard(nonce, action, preview, "CONFIRM " + nonce[:16], self._ttl)
        self._pending = _Pending(card, proposal_id, fingerprint, monotonic() + self._ttl, **kwargs)
        return card

    def request_decision(self, proposal_id, disposition):
        with self._lock:
            self._pending = None
            if type(disposition) is not Disposition or disposition not in _PLAN_DISPOSITIONS:
                raise ValueError("Unsupported plan disposition.")
            snapshot = self._snapshot(proposal_id)
            if snapshot['objective']['status'] != ObjectiveStatus.ACTIVE.value:
                raise ValueError("Objective must be active.")
            scope = {"action": ApprovalAction.PLAN_DECISION.value, "disposition": disposition.value,
                     "reviewed": snapshot}
            return self._issue(ApprovalAction.PLAN_DECISION, proposal_id, _json(scope),
                               _digest(scope), disposition=disposition)

    def _save_scope(self, proposal_id, path):
        snapshot = self._snapshot(proposal_id)
        # Separate from plan approval: plan history alone never permits a write.
        history = snapshot['decision_history']
        plan_history = [d for d in history if d['disposition'] in {x.value for x in _PLAN_DISPOSITIONS}]
        if not plan_history or plan_history[-1]['disposition'] != Disposition.APPROVED.value:
            raise ValueError("An approved plan is required before requesting this separate export.")
        resolved = resolve_proposal_path(str(path))
        if not str(resolved).isprintable():
            raise ValueError("Invalid report destination.")
        report = ("# ShadowPAC synthetic decision report\n\n"
                  "Not factual research. No authority to execute, spend, or disclose.\n\n"
                  "```json\n" + _json(snapshot) + "\n```\n").encode('utf-8')
        scope = {"action": ApprovalAction.SAVE_REPORT.value, "proposal_id": proposal_id,
                 "destination": str(resolved), "snapshot_sha256": _digest(snapshot),
                 "report_sha256": hashlib.sha256(report).hexdigest()}
        return scope, resolved, report

    def request_save(self, proposal_id, raw_path):
        with self._lock:
            self._pending = None
            if type(raw_path) is not str:
                raise ValueError("Report path required.")
            scope, path, report = self._save_scope(proposal_id, raw_path)
            preview = _json(scope) + "\n\nExact UTF-8 report (LF line endings):\n" + report.decode('utf-8')
            return self._issue(ApprovalAction.SAVE_REPORT, proposal_id, preview, _digest(scope),
                               path=path, report=report)

    def cancel(self):
        with self._lock:
            self._pending = None

    def confirm(self, request_id, confirmation):
        """Returns a DecisionRecord or Path, not a reusable authorization token."""
        with self._lock:
            pending, self._pending = self._pending, None
            if (pending is None or type(request_id) is not str or type(confirmation) is not str
                    or request_id != pending.card.request_id or monotonic() >= pending.deadline
                    or confirmation != pending.card.confirmation):
                raise ValueError("Approval absent, expired or mismatched.")
            if pending.card.action is ApprovalAction.PLAN_DECISION:
                scope = {"action": ApprovalAction.PLAN_DECISION.value,
                         "disposition": pending.disposition.value,
                         "reviewed": self._snapshot(pending.proposal_id)}
                if monotonic() >= pending.deadline or _digest(scope) != pending.fingerprint:
                    raise ValueError("Reviewed plan changed; request a new approval.")
                return self._lifecycle._record_plan_decision(pending.proposal_id, pending.disposition)
            if pending.card.action is ApprovalAction.SAVE_REPORT:
                scope, path, report = self._save_scope(pending.proposal_id, pending.path)
                if (monotonic() >= pending.deadline or _digest(scope) != pending.fingerprint
                        or path != pending.path or report != pending.report):
                    raise ValueError("Reviewed export changed; request a new approval.")
                # Existing-file race is fail-closed. Host/parent path integrity
                # is a prerequisite; this is not an OS filesystem sandbox.
                with path.open('xb') as file:
                    file.write(report)
                return path
            raise ValueError("Unsupported approval action.")
