import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from shadowpac.aegis import ClassifiedDisclosureValue, TrustedDisclosureContext
from shadowpac.archive import Archive
from shadowpac.command_center import fixture_session, status_snapshot
from shadowpac.delegation import TaskType, EvidenceLevel
from shadowpac.lifecycle import Lifecycle
from shadowpac.objectives import ObjectiveStatus, WorkType
from shadowpac.providers import ProviderFailure
from shadowpac.records import Disposition, OutcomeStatus
from shadowpac.routing import RoutingMode
from shadowpac.royal_seal import RoyalSeal


def ctx(classification='PUBLIC'):
    return TrustedDisclosureContext({'topic': ClassifiedDisclosureValue('Synthetic public topic', classification)})


def active(service, work_type=WorkType.TASK, **kwargs):
    if work_type is WorkType.INITIATIVE:
        kwargs.setdefault('review_interval_days', 7)
    obj = service.create('Synthetic title', 'Synthetic objective', work_type,
                         constraints=('No external action.',), success_criteria=('Record evidence.',), **kwargs)
    return service.transition(obj.objective_id, ObjectiveStatus.ACTIVE)


def example(service, router=None):
    if router is None:
        router, _ = fixture_session()
    obj = active(service)
    ticket = service.ticket(obj.objective_id, TaskType.RESEARCH, 'Synthetic instruction', 'Evidence')
    collected = service.collect_advice(ticket.ticket_id, router, RoutingMode.WORK, ('topic',), ctx())
    evidence = collected.evidence
    proposal = service.propose(obj.objective_id, 'Synthetic proposal', 'Fixture summary', 'Review only', 'Fixture rationale',
                               evidence_ids=(evidence.evidence_id,), risks=('Not verified.',))
    return obj, ticket, evidence, proposal


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.archive = Archive(':memory:')
        self.addCleanup(self.archive.close)
        self.lifecycle = Lifecycle(self.archive)

    def test_all_three_work_types_and_initiative_interval(self):
        for kind in WorkType:
            obj = active(self.lifecycle, kind)
            self.assertEqual(obj.work_type, kind)
            self.assertEqual(obj.status, ObjectiveStatus.ACTIVE)
        with self.assertRaises(ValueError):
            self.lifecycle.create('X', 'Y', WorkType.INITIATIVE)
        self.assertEqual(len(self.archive.list_objectives()), 3)

    def test_state_transitions_and_terminal_states(self):
        obj = self.lifecycle.create('Draft', 'Fixture', WorkType.TASK)
        self.assertEqual(obj.status, ObjectiveStatus.DRAFT)
        with self.assertRaises(ValueError):
            self.lifecycle.ticket(obj.objective_id, TaskType.RESEARCH, 'Task', 'Result')
        self.lifecycle.transition(obj.objective_id, ObjectiveStatus.ACTIVE)
        self.lifecycle.transition(obj.objective_id, ObjectiveStatus.PAUSED)
        with self.assertRaises(ValueError):
            self.lifecycle.ticket(obj.objective_id, TaskType.RESEARCH, 'Task', 'Result')
        self.lifecycle.transition(obj.objective_id, ObjectiveStatus.ACTIVE)
        self.lifecycle.transition(obj.objective_id, ObjectiveStatus.CANCELLED)
        with self.assertRaises(ValueError):
            self.lifecycle.transition(obj.objective_id, ObjectiveStatus.ACTIVE)
        self.assertEqual(self.lifecycle.objective(obj.objective_id).status, ObjectiveStatus.CANCELLED)

    def test_atomic_transition_checks_expected_state_and_transactions(self):
        obj = active(self.lifecycle)
        with self.assertRaises(ValueError):
            self.archive.transition_objective(obj.objective_id, ObjectiveStatus.DRAFT, ObjectiveStatus.CANCELLED)
        self.assertEqual(self.archive.get_objective(obj.objective_id).status, ObjectiveStatus.ACTIVE)
        connection = self.archive._require_connection()
        connection.execute('BEGIN')
        try:
            with self.assertRaises(RuntimeError):
                self.archive.transition_objective(obj.objective_id, ObjectiveStatus.ACTIVE, ObjectiveStatus.PAUSED)
            self.assertTrue(connection.in_transaction)
        finally:
            connection.rollback()

    def test_ticket_inherits_local_constraints(self):
        obj = active(self.lifecycle)
        ticket = self.lifecycle.ticket(obj.objective_id, TaskType.RESEARCH, 'Task', 'Result', constraints=('Local only.',))
        self.assertEqual(ticket.constraints, ('No external action.', 'Local only.'))
        self.assertEqual(ticket.requested_by, 'local-sovereign')

    def test_advice_persists_synthetic_provenance_and_fallback(self):
        router, guard = fixture_session('quota')
        obj, ticket, evidence, proposal = example(self.lifecycle, router)
        self.assertEqual(evidence.evidence_level, EvidenceLevel.SYNTHETIC)
        self.assertEqual(evidence.provenance.source_ref, 'fixture:copilot')
        self.assertEqual(self.archive.get_evidence(evidence.evidence_id), evidence)
        self.assertEqual(self.archive.get_proposal(proposal.proposal_id), proposal)
        self.assertEqual(guard.snapshot().attempts, 2)
        self.assertEqual(self.archive.list_decisions(proposal.proposal_id), [])

    def test_denial_and_paused_objective_no_evidence(self):
        router, guard = fixture_session()
        obj = active(self.lifecycle)
        ticket = self.lifecycle.ticket(obj.objective_id, TaskType.RESEARCH, 'Task', 'Result')
        denied = self.lifecycle.collect_advice(ticket.ticket_id, router, RoutingMode.WORK, ('topic',), ctx('PRIVATE'))
        self.assertEqual(denied.routing.result.failure, ProviderFailure.DISCLOSURE_DENIED)
        self.assertIsNone(denied.evidence)
        self.assertEqual(self.archive.list_evidence(ticket.ticket_id), [])
        self.lifecycle.transition(obj.objective_id, ObjectiveStatus.PAUSED)
        with self.assertRaises(ValueError):
            self.lifecycle.collect_advice(ticket.ticket_id, router, RoutingMode.WORK, ('topic',), ctx())
        self.assertEqual(guard.snapshot().attempts, 0)

    def test_proposal_requires_linked_unique_synthetic_evidence(self):
        obj, _, evidence, _ = example(self.lifecycle)
        other = active(self.lifecycle)
        for target, ids in ((other.objective_id, (evidence.evidence_id,)),
                            (obj.objective_id, ()), (obj.objective_id, ('missing',)),
                            (obj.objective_id, (evidence.evidence_id, evidence.evidence_id))):
            with self.subTest(target=target, ids=ids), self.assertRaises(ValueError):
                self.lifecycle.propose(target, 'Title', 'Summary', 'Action', 'Why', evidence_ids=ids, risks=('Risk',))
        self.assertEqual(self.archive.list_proposals(other.objective_id), [])

    def test_validation_requires_same_objective_operational_provenance(self):
        router, guard = fixture_session()
        obj, _, evidence, _ = example(self.lifecycle, router)
        validation = self.lifecycle.ticket(obj.objective_id, TaskType.VALIDATION, 'Review', 'Review result')
        with self.assertRaises(ValueError):
            self.lifecycle.collect_advice(validation.ticket_id, router, RoutingMode.VALIDATE, ('topic',), ctx())
        other = active(self.lifecycle)
        wrong = self.lifecycle.ticket(other.objective_id, TaskType.VALIDATION, 'Review', 'Review result')
        with self.assertRaises(ValueError):
            self.lifecycle.collect_advice(wrong.ticket_id, router, RoutingMode.VALIDATE, ('topic',), ctx(),
                                          implementation_evidence_id=evidence.evidence_id)
        reviewed = self.lifecycle.collect_advice(validation.ticket_id, router, RoutingMode.VALIDATE, ('topic',), ctx(),
                                                  implementation_evidence_id=evidence.evidence_id)
        self.assertEqual(reviewed.evidence.provenance.source_ref, 'fixture:codex')
        with self.assertRaises(ValueError):
            self.lifecycle.collect_advice(validation.ticket_id, router, RoutingMode.VALIDATE, ('topic',), ctx(),
                                          implementation_evidence_id=reviewed.evidence.evidence_id)
        self.assertEqual(guard.snapshot().attempts, 2)

    def test_completion_requires_observation_not_plan_approval(self):
        obj, _, evidence, proposal = example(self.lifecycle)
        with self.assertRaises(ValueError):
            self.lifecycle.transition(obj.objective_id, ObjectiveStatus.COMPLETED)
        with self.assertRaises(ValueError):
            self.lifecycle.record_outcome(obj.objective_id, 'Result', OutcomeStatus.SUCCESS, proposal_id=proposal.proposal_id)
        seal = RoyalSeal(self.lifecycle)
        approval = seal.request_decision(proposal.proposal_id, Disposition.APPROVED)
        decision = seal.confirm(approval.request_id, approval.confirmation)
        self.assertEqual(decision.disposition, Disposition.APPROVED)
        with self.assertRaises(ValueError):
            self.lifecycle.transition(obj.objective_id, ObjectiveStatus.COMPLETED)
        outcome = self.lifecycle.record_outcome(obj.objective_id, 'Synthetic observation', OutcomeStatus.INCONCLUSIVE,
            proposal_id=proposal.proposal_id, evidence_ids=(evidence.evidence_id,), lessons=('Review again.',))
        self.assertEqual(self.archive.get_outcome(outcome.outcome_id), outcome)
        self.assertEqual(self.lifecycle.transition(obj.objective_id, ObjectiveStatus.COMPLETED).status, ObjectiveStatus.COMPLETED)
        with self.assertRaises(ValueError):
            self.lifecycle.transition(obj.objective_id, ObjectiveStatus.ACTIVE)

    def test_persistence_reopen_and_integrity(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'synthetic.sqlite3'
            with Archive(path) as archive:
                local = Lifecycle(archive)
                obj, _, evidence, proposal = example(local)
                seal = RoyalSeal(local)
                card = seal.request_decision(proposal.proposal_id, Disposition.DEFERRED)
                seal.confirm(card.request_id, card.confirmation)
                local.record_outcome(obj.objective_id, 'Deferred for review', OutcomeStatus.INCONCLUSIVE,
                                     proposal_id=proposal.proposal_id)
                self.assertTrue(archive.inspect_integrity()['healthy'])
            with Archive(path) as reopened:
                self.assertEqual(reopened.get_objective(obj.objective_id).status, ObjectiveStatus.ACTIVE)
                self.assertEqual(reopened.get_evidence(evidence.evidence_id), evidence)
                self.assertEqual(reopened.list_decisions(proposal.proposal_id)[0].disposition, Disposition.DEFERRED)
                self.assertEqual(len(reopened.list_outcomes(obj.objective_id)), 1)

    def test_on_demand_review_and_target_flags(self):
        router, guard = fixture_session()
        obj = active(self.lifecycle, WorkType.INITIATIVE, target_date=date.today()+timedelta(days=1))
        created = obj.created_at.date()
        earlier = status_snapshot(self.lifecycle, guard, today=created)
        later = status_snapshot(self.lifecycle, guard, today=created+timedelta(days=8))
        self.assertFalse(earlier['objectives'][0]['review_due'])
        self.assertTrue(later['objectives'][0]['review_due'])
        self.assertTrue(later['objectives'][0]['target_overdue'])
        self.assertEqual(later['live_execution'], 'DISABLED')


if __name__ == '__main__':
    unittest.main()
