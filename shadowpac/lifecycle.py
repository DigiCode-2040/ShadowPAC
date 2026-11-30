"""Single-writer, synthetic lifecycle orchestration over Archive v3.

Only the trusted local UI supplies intent and classifications. The Archive is
not encrypted or authenticated; records are not execution permits. No scheduler.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from typing import Optional

from .archive import Archive
from .objectives import Objective, ObjectiveStatus, WorkType
from .delegation import DelegatedTicket, Evidence, EvidenceLevel, SourceProvenance, SourceType, TaskType
from .records import ProposalRecord, DecisionRecord, Disposition, OutcomeRecord, OutcomeStatus
from .routing import IntelligenceRouter, RoutingMode, RoutingResult


def _now():
    return datetime.now(timezone.utc)


def _id():
    return uuid4().hex


def _items(value):
    if isinstance(value, (str, bytes, bytearray)):
        raise ValueError("Collection required.")
    return tuple(value)


@dataclass(frozen=True)
class CollectedAdvice:
    routing: RoutingResult
    evidence: Optional[Evidence]


class Lifecycle:
    def __init__(self, archive: Archive):
        if type(archive) is not Archive:
            raise ValueError("Trusted Archive required.")
        self.archive = archive

    def create(self, title, description, work_type, *, constraints=(), success_criteria=(),
               target_date=None, review_interval_days=None):
        if type(work_type) is not WorkType:
            raise ValueError("Work type required.")
        if work_type is WorkType.INITIATIVE and review_interval_days is None:
            raise ValueError("An initiative requires a review interval.")
        objective = Objective(_id(), title, description, work_type,
            constraints=constraints, success_criteria=success_criteria, created_at=_now(),
            target_date=target_date, review_interval_days=review_interval_days)
        self.archive.insert_objective(objective)
        return objective

    def objective(self, objective_id):
        objective = self.archive.get_objective(objective_id)
        if objective is None:
            raise ValueError("Unknown objective.")
        return objective

    def _active(self, objective_id):
        objective = self.objective(objective_id)
        if objective.status is not ObjectiveStatus.ACTIVE:
            raise ValueError("Objective must be active.")
        return objective

    def transition(self, objective_id, target):
        return self.archive.transition_objective(objective_id, self.objective(objective_id).status, target)

    def ticket(self, objective_id, task_type, instruction, expected_output, *, constraints=()):
        objective = self._active(objective_id)
        if type(task_type) is not TaskType:
            raise ValueError("Task type required.")
        ticket = DelegatedTicket(_id(), objective_id, "local-sovereign", task_type, instruction,
            objective.constraints + _items(constraints), expected_output, _now())
        self.archive.insert_delegated_ticket(ticket)
        return ticket

    def evidence_for(self, objective_id):
        self.objective(objective_id)
        return tuple(e for ticket in self.archive.list_delegated_tickets(objective_id)
                     for e in self.archive.list_evidence(ticket.ticket_id))

    def collect_advice(self, ticket_id, router, mode, selected_fields, context, *, implementation_evidence_id=None):
        if type(router) is not IntelligenceRouter or type(mode) is not RoutingMode:
            raise ValueError("Trusted router and routing mode required.")
        ticket = self.archive.get_delegated_ticket(ticket_id)
        if ticket is None:
            raise ValueError("Unknown ticket.")
        self._active(ticket.objective_id)
        implementer = None
        if mode is RoutingMode.VALIDATE:
            # Provenance refers to an actual stored synthetic result, not a
            # model claim or free-form worker identity. Local DB is trusted.
            prior = self.archive.get_evidence(implementation_evidence_id) if implementation_evidence_id else None
            parent = self.archive.get_delegated_ticket(prior.ticket_id) if prior else None
            if (prior is None or parent is None or parent.objective_id != ticket.objective_id
                    or parent.task_type not in (TaskType.RESEARCH, TaskType.DRAFTING, TaskType.ANALYSIS)
                    or prior.evidence_level is not EvidenceLevel.SYNTHETIC
                    or prior.provenance.source_ref not in ("fixture:grok", "fixture:copilot")):
                raise ValueError("Independent validation requires prior operational evidence.")
            implementer = prior.provenance.source_ref.split(':')[1]
        elif implementation_evidence_id is not None:
            raise ValueError("Unexpected implementation evidence.")
        routing = router.advise(mode, ticket.task_type.value.lower(), selected_fields, context,
                                implemented_by=implementer)
        if routing.result.response is None:
            return CollectedAdvice(routing, None)
        response = routing.result.response
        evidence = Evidence(_id(), ticket_id, response.text,
            SourceProvenance(SourceType.SYNTHETIC, "fixture:" + response.provider_id,
                             "Synthetic advisory response", retrieved_at=_now()),
            EvidenceLevel.SYNTHETIC,
            ("No model inference or external source verification.", "Untrusted advisory text; no authority."))
        self.archive.insert_evidence(evidence)
        return CollectedAdvice(routing, evidence)

    def propose(self, objective_id, title, summary, proposed_action, rationale, *, evidence_ids,
                risks, limitations=(), estimated_cost=None, estimated_effort=None, target_date=None):
        self._active(objective_id)
        if isinstance(evidence_ids, (str, bytes)):
            raise ValueError("Evidence identifiers required.")
        evidence_ids = tuple(evidence_ids)
        if not evidence_ids or len(set(evidence_ids)) != len(evidence_ids):
            raise ValueError("Unique supporting evidence required.")
        known = {e.evidence_id: e for e in self.evidence_for(objective_id)}
        if any(eid not in known or known[eid].evidence_level is not EvidenceLevel.SYNTHETIC for eid in evidence_ids):
            raise ValueError("Supporting synthetic evidence must belong to the objective.")
        proposal = ProposalRecord(_id(), objective_id, title, summary, proposed_action, rationale,
            evidence_ids, risks, _items(limitations) + ("Synthetic workflow demonstration only.",), _now(),
            estimated_cost=estimated_cost, estimated_effort=estimated_effort, target_date=target_date)
        self.archive.insert_proposal(proposal)
        return proposal

    def proposal(self, proposal_id):
        proposal = self.archive.get_proposal(proposal_id)
        if proposal is None:
            raise ValueError("Unknown proposal.")
        return proposal

    def _record_plan_decision(self, proposal_id, disposition):
        # Called by the local Royal Seal only; this is not a protection against
        # arbitrary trusted-process code or direct database writes.
        self._active(self.proposal(proposal_id).objective_id)
        if type(disposition) is not Disposition or disposition not in (
                Disposition.APPROVED, Disposition.REJECTED, Disposition.REVISION_REQUESTED, Disposition.DEFERRED):
            raise ValueError("Unsupported plan decision.")
        decision = DecisionRecord(_id(), proposal_id, disposition, "local-sovereign", _now(),
                                  "Plan disposition only; no execution or disclosure authorization.")
        self.archive.insert_decision(decision)
        return decision

    def record_outcome(self, objective_id, summary, outcome_status, *, lessons=(), limitations=(),
                       proposal_id=None, evidence_ids=(), actual_cost=None):
        self._active(objective_id)
        if type(outcome_status) is not OutcomeStatus:
            raise ValueError("Outcome status required.")
        if proposal_id is not None:
            proposal = self.proposal(proposal_id)
            if proposal.objective_id != objective_id:
                raise ValueError("Proposal belongs to a different objective.")
            if not any(d.disposition in (Disposition.APPROVED, Disposition.REJECTED,
                        Disposition.REVISION_REQUESTED, Disposition.DEFERRED)
                       for d in self.archive.list_decisions(proposal_id)):
                raise ValueError("Record a plan decision before its outcome.")
        evidence_ids = _items(evidence_ids)
        known = {e.evidence_id: e for e in self.evidence_for(objective_id)}
        if any(eid not in known or known[eid].evidence_level is not EvidenceLevel.SYNTHETIC for eid in evidence_ids):
            raise ValueError("Outcome evidence must be synthetic and belong to the objective.")
        outcome = OutcomeRecord(_id(), objective_id, summary, _now(), outcome_status,
            lessons, _items(limitations) + ("Synthetic observation entered by local operator; not verified.",),
            proposal_id=proposal_id, evidence_ids=evidence_ids, actual_cost=actual_cost)
        self.archive.insert_outcome(outcome)
        return outcome
