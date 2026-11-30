import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shadowpac.archive import Archive
from shadowpac.lifecycle import Lifecycle
from shadowpac.objectives import ObjectiveStatus
from shadowpac.records import Disposition
from shadowpac.royal_seal import ApprovalAction, ApprovalCard, RoyalSeal
from test_lifecycle import example


class RoyalSealTests(unittest.TestCase):
    def setUp(self):
        self.archive = Archive(':memory:')
        self.addCleanup(self.archive.close)
        self.local = Lifecycle(self.archive)
        self.obj, _, self.evidence, self.proposal = example(self.local)
        self.seal = RoyalSeal(self.local)
        self.pid = self.proposal.proposal_id
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'report.md'

    def plan(self, disposition=Disposition.APPROVED):
        card = self.seal.request_decision(self.pid, disposition)
        return self.seal.confirm(card.request_id, card.confirmation)

    def test_decision_card_contains_exact_cost_risks_and_evidence(self):
        card = self.seal.decision_card(self.pid)
        value = json.loads(card.preview)
        self.assertEqual(value['proposal'], self.proposal.to_dict())
        self.assertIsNone(value['proposal']['estimated_cost'])
        self.assertEqual(value['supporting_evidence'], [self.evidence.to_dict()])
        self.assertEqual(value['proposal']['risks'], ['Not verified.'])
        self.assertIn('REVISION_REQUESTED', value['plan_actions'])
        self.assertEqual(len(card.fingerprint), 64)

    def test_plan_approval_is_single_use_and_not_execution_authority(self):
        card = self.seal.request_decision(self.pid, Disposition.APPROVED)
        self.assertEqual(card.action, ApprovalAction.PLAN_DECISION)
        self.assertEqual(json.loads(card.preview)['disposition'], 'APPROVED')
        self.assertEqual(self.archive.list_decisions(self.pid), [])
        decision = self.seal.confirm(card.request_id, card.confirmation)
        self.assertEqual(decision.disposition, Disposition.APPROVED)
        self.assertEqual(len(self.archive.list_decisions(self.pid)), 1)
        self.assertFalse(self.path.exists())
        with self.assertRaises(ValueError):
            self.seal.confirm(card.request_id, card.confirmation)
        self.assertEqual(len(self.archive.list_decisions(self.pid)), 1)
        self.assertIn('no execution', decision.notes)

    def test_decline_wrong_code_or_cancel_consumes_challenge(self):
        for invalid in ('', 'APPROVED', 'wrong', '☃'):
            card = self.seal.request_decision(self.pid, Disposition.APPROVED)
            with self.assertRaises(ValueError):
                self.seal.confirm(card.request_id, invalid)
            with self.assertRaises(ValueError):
                self.seal.confirm(card.request_id, card.confirmation)
        card = self.seal.request_decision(self.pid, Disposition.APPROVED)
        self.seal.cancel()
        with self.assertRaises(ValueError):
            self.seal.confirm(card.request_id, card.confirmation)
        self.assertEqual(self.archive.list_decisions(self.pid), [])

    def test_forged_card_cannot_authorize_and_new_card_invalidates_old(self):
        forged = ApprovalCard('fake', ApprovalAction.PLAN_DECISION, 'fake', 'CONFIRM fake', 300)
        with self.assertRaises(ValueError):
            self.seal.confirm(forged.request_id, forged.confirmation)
        old = self.seal.request_decision(self.pid, Disposition.APPROVED)
        new = self.seal.request_decision(self.pid, Disposition.REJECTED)
        with self.assertRaises(ValueError):
            self.seal.confirm(old.request_id, old.confirmation)
        with self.assertRaises(ValueError):
            self.seal.confirm(new.request_id, new.confirmation)
        self.assertEqual(self.archive.list_decisions(self.pid), [])

    def test_expiry_monotonic_and_restart_invalidates(self):
        seal = RoyalSeal(self.local, ttl_seconds=1)
        with patch('shadowpac.royal_seal.monotonic', return_value=10):
            card = seal.request_decision(self.pid, Disposition.APPROVED)
        with patch('shadowpac.royal_seal.monotonic', return_value=11), self.assertRaises(ValueError):
            seal.confirm(card.request_id, card.confirmation)
        card = seal.request_decision(self.pid, Disposition.APPROVED)
        with self.assertRaises(ValueError):
            RoyalSeal(self.local).confirm(card.request_id, card.confirmation)
        self.assertEqual(self.archive.list_decisions(self.pid), [])

    def test_stale_plan_snapshot_rejected(self):
        pending = self.seal.request_decision(self.pid, Disposition.APPROVED)
        self.local.transition(self.obj.objective_id, ObjectiveStatus.PAUSED)
        with self.assertRaises(ValueError):
            self.seal.confirm(pending.request_id, pending.confirmation)
        self.assertEqual(self.archive.list_decisions(self.pid), [])

    def test_decision_dispositions_persist_but_save_requires_separate_scope(self):
        for disposition in (Disposition.REJECTED, Disposition.REVISION_REQUESTED, Disposition.DEFERRED):
            self.assertEqual(self.plan(disposition).disposition, disposition)
            with self.assertRaises(ValueError):
                self.seal.request_save(self.pid, str(self.path))
        with self.assertRaises(ValueError):
            self.seal.request_decision(self.pid, Disposition.SAVED)
        self.plan()
        self.assertFalse(self.path.exists())
        card = self.seal.request_save(self.pid, str(self.path))
        self.assertEqual(card.action, ApprovalAction.SAVE_REPORT)
        self.assertFalse(self.path.exists())
        self.seal.cancel()
        self.assertFalse(self.path.exists())

    def test_exact_markdown_bytes_and_destination_no_overwrite(self):
        self.plan()
        card = self.seal.request_save(self.pid, str(self.path))
        scope_json, content = card.preview.split('\n\nExact UTF-8 report (LF line endings):\n', 1)
        scope = json.loads(scope_json)
        self.assertEqual(scope['destination'], str(self.path.resolve()))
        self.assertEqual(scope['report_sha256'], hashlib.sha256(content.encode()).hexdigest())
        result = self.seal.confirm(card.request_id, card.confirmation)
        self.assertEqual(result, self.path.resolve())
        self.assertEqual(self.path.read_bytes(), content.encode())
        self.assertIn('Not factual research', content)
        with self.assertRaises(ValueError):
            self.seal.confirm(card.request_id, card.confirmation)
        with self.assertRaises(FileExistsError):
            self.seal.request_save(self.pid, str(self.path))

    def test_destination_race_never_overwrites_and_consumes(self):
        self.plan()
        card = self.seal.request_save(self.pid, str(self.path))
        self.path.write_bytes(b'existing fixture')
        with self.assertRaises(FileExistsError):
            self.seal.confirm(card.request_id, card.confirmation)
        self.assertEqual(self.path.read_bytes(), b'existing fixture')
        self.path.unlink()
        with self.assertRaises(ValueError):
            self.seal.confirm(card.request_id, card.confirmation)
        self.assertFalse(self.path.exists())

    def test_export_scope_stale_when_decision_changes(self):
        self.plan()
        card = self.seal.request_save(self.pid, str(self.path))
        other = RoyalSeal(self.local)
        decision = other.request_decision(self.pid, Disposition.REJECTED)
        other.confirm(decision.request_id, decision.confirmation)
        with self.assertRaises(ValueError):
            self.seal.confirm(card.request_id, card.confirmation)
        self.assertFalse(self.path.exists())

    def test_diagnostics_and_no_arbitrary_action(self):
        card = self.seal.request_decision(self.pid, Disposition.APPROVED)
        self.assertNotIn(card.confirmation, repr(card))
        self.assertNotIn(self.proposal.summary, repr(card))
        self.assertFalse(hasattr(self.seal, 'execute'))
        self.plan()
        for path in (self.path.with_suffix('.exe'), self.path.parent/'missing'/'a.md'):
            with self.assertRaises(ValueError):
                self.seal.request_save(self.pid, str(path))


if __name__ == '__main__':
    unittest.main()
