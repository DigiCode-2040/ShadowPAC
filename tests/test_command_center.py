import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shadowpac.archive import Archive
from shadowpac.command_center import CommandCenter, fixture_session, status_snapshot, dossier
from shadowpac.delegation import TaskType
from shadowpac.lifecycle import Lifecycle
from shadowpac.objectives import ObjectiveStatus, WorkType
from shadowpac.records import Disposition
from test_lifecycle import active, example


class CommandCenterTests(unittest.TestCase):
    def setUp(self):
        self.archive = Archive(':memory:')
        self.addCleanup(self.archive.close)
        self.local = Lifecycle(self.archive)
        self.router, self.guard = fixture_session('unavailable')
        self.output = io.StringIO()
        self.center = CommandCenter(self.local, self.router, self.guard, output_stream=self.output)

    def test_status_first_demo_complete_offline_vertical_slice(self):
        with patch('subprocess.Popen', side_effect=AssertionError('no processes')), \
                patch('socket.socket', side_effect=AssertionError('no network')):
            self.center.execute('demo')
        obj, = self.archive.list_objectives()
        self.assertEqual(obj.work_type, WorkType.INITIATIVE)
        self.assertEqual(obj.status, ObjectiveStatus.ACTIVE)
        data = dossier(self.local, obj.objective_id)
        self.assertEqual(len(data['tickets']), 3)
        self.assertEqual(len(data['evidence']), 3)
        self.assertEqual({e['provenance']['source_ref'] for e in data['evidence']}, {'fixture:copilot', 'fixture:codex'})
        self.assertEqual(len(data['proposals']), 1)
        self.assertEqual(data['proposals'][0]['decisions'], [])
        status = status_snapshot(self.local, self.guard)
        self.assertEqual(status['session_resources']['attempts'], 4)
        self.assertEqual(status['live_execution'], 'DISABLED')
        self.assertEqual(len(status['pending_plan_reviews']), 1)
        self.assertTrue(status['recent_record_activity'])

    def test_interactive_plan_then_separate_export_and_outcome(self):
        self.center.execute('demo')
        obj, = self.archive.list_objectives()
        proposal, = self.archive.list_proposals(obj.objective_id)
        # Simulate a human typing the exact displayed challenge in a test only.
        def confirm(prompt):
            self.assertIn('Confirmation', prompt)
            return re.findall(r'Exact confirmation: (CONFIRM [0-9a-f]+)', self.output.getvalue())[-1]
        self.center.input = confirm
        self.center.execute('decide ' + proposal.proposal_id + ' approve')
        self.assertEqual(self.archive.list_decisions(proposal.proposal_id)[0].disposition, Disposition.APPROVED)
        self.assertEqual(status_snapshot(self.local, self.guard)['pending_plan_reviews'], [])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'report.md'
            self.assertFalse(path.exists())
            self.center.input = lambda prompt: str(path) if 'destination' in prompt else confirm(prompt)
            self.center.execute('save ' + proposal.proposal_id)
            self.assertTrue(path.is_file())
            self.assertIn('Not factual research', path.read_text())
        answers = iter(['Synthetic observation', proposal.proposal_id])
        self.center.input = lambda prompt: next(answers)
        self.center.execute('outcome ' + obj.objective_id + ' inconclusive')
        self.center.execute('complete ' + obj.objective_id)
        self.assertEqual(self.local.objective(obj.objective_id).status, ObjectiveStatus.COMPLETED)

    def test_declined_and_eof_approvals_never_record_decision(self):
        obj, _, _, proposal = example(self.local)
        self.center.input = lambda prompt: ''
        self.center.execute('decide ' + proposal.proposal_id + ' approve')
        self.assertEqual(self.archive.list_decisions(proposal.proposal_id), [])
        self.center.input = lambda prompt: (_ for _ in ()).throw(EOFError())
        with self.assertRaises(EOFError):
            self.center.execute('decide ' + proposal.proposal_id + ' approve')
        self.assertEqual(self.archive.list_decisions(proposal.proposal_id), [])

    def test_public_classification_must_be_explicit(self):
        obj = active(self.local)
        ticket = self.local.ticket(obj.objective_id, TaskType.RESEARCH, 'Research', 'Evidence')
        answers = iter(['Synthetic text', 'NO'])
        self.center.input = lambda prompt: next(answers)
        with self.assertRaises(ValueError):
            self.center.execute('work ' + ticket.ticket_id)
        self.assertEqual(self.guard.snapshot().attempts, 0)
        self.assertEqual(self.archive.list_evidence(ticket.ticket_id), [])

    def test_unsupported_shell_and_terminal_control_rendering(self):
        obj = self.local.create('Title\x1b[31m', 'Synthetic description', WorkType.TASK)
        with patch('subprocess.Popen', side_effect=AssertionError('process invoked')), \
                patch('socket.socket', side_effect=AssertionError('network invoked')):
            self.center.execute('cmd.exe /c dir')
            self.center.execute('inspect ' + obj.objective_id)
        output = self.output.getvalue()
        self.assertIn('Unsupported command', output)
        self.assertNotIn('\x1b', output)
        self.assertIn('\\u001b', output)

    def test_run_status_help_and_exit_without_data(self):
        answers = iter(['help', 'status', 'exit'])
        self.center.input = lambda prompt: next(answers)
        self.assertEqual(self.center.run(), 0)
        output = self.output.getvalue()
        self.assertIn('OFFLINE SYNTHETIC ONLY', output)
        self.assertIn('pending_plan_reviews', output)
        self.assertIn('No arbitrary commands', output)
        self.assertEqual(self.archive.list_objectives(), [])

    def test_new_project_and_pause_resume(self):
        answers = iter(['Project title', 'Synthetic project', 'Local only', 'Review', '', ''])
        self.center.input = lambda prompt: next(answers)
        self.center.execute('new project')
        obj, = self.archive.list_objectives()
        self.assertEqual(obj.work_type, WorkType.PROJECT)
        with self.assertRaises(ValueError):
            self.center.execute('resume ' + obj.objective_id)
        self.center.execute('activate ' + obj.objective_id)
        self.center.execute('pause ' + obj.objective_id)
        self.center.execute('resume ' + obj.objective_id)
        self.assertEqual(self.local.objective(obj.objective_id).status, ObjectiveStatus.ACTIVE)


if __name__ == '__main__':
    unittest.main()
