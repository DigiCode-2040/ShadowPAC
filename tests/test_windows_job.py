import os
import unittest
import time
from unittest.mock import Mock, patch

from shadowpac.cli_transport import CliFailure, CliTransportError
from shadowpac.windows_job import run_tree_diagnostic, _exercise_tree


class WindowsJobTests(unittest.TestCase):
    def test_invalid_limits_never_launch(self):
        with patch('subprocess.Popen') as launch:
            for invalid in (0, -1, 30001, True, '5000', None):
                with self.subTest(invalid=invalid), self.assertRaises(CliTransportError) as caught:
                    run_tree_diagnostic(invalid)
                self.assertEqual(caught.exception.reason, CliFailure.INVALID_FIXTURE)
            launch.assert_not_called()

    def test_fixture_gate_released_only_after_successful_assignment(self):
        job = Mock()
        process = Mock()
        process.pid = 123
        order = []
        job.assign.side_effect = lambda pid: order.append(('assign', pid))
        process.stdin.write.side_effect = lambda data: order.append(('release', data))
        job.terminate.side_effect = lambda: order.append(('terminate', None))
        job.counts.side_effect = [(2, 2), (2, 0)]
        with patch('shadowpac.windows_job._Job', return_value=job), \
                patch('shadowpac.windows_job.subprocess.Popen', return_value=process) as launch:
            result = _exercise_tree('fixed-interpreter', 'fixed-root', 'fixed-workspace', time.monotonic(), 5000)
        self.assertEqual(order, [('assign', 123), ('release', b'G'), ('terminate', None)])
        self.assertEqual(result.observed_processes, 2)
        self.assertEqual(result.remaining_processes, 0)
        self.assertFalse(launch.call_args.kwargs['shell'])
        self.assertEqual(launch.call_args.kwargs['env'], {'SystemRoot': 'fixed-root'})
        process.wait.assert_called_once()
        job.close.assert_called_once()

    def test_assignment_failure_never_releases_child(self):
        job = Mock()
        job.assign.side_effect = OSError('assignment failure fixture')
        job.counts.return_value = (0, 0)
        process = Mock()
        process.poll.return_value = None
        with patch('shadowpac.windows_job._Job', return_value=job), \
                patch('shadowpac.windows_job.subprocess.Popen', return_value=process), self.assertRaises(OSError):
            _exercise_tree('fixed-interpreter', 'fixed-root', 'fixed-workspace', time.monotonic(), 5000)
        process.stdin.write.assert_not_called()
        process.kill.assert_called_once()
        process.wait.assert_called_once()
        job.close.assert_called_once()

    def test_unconfirmed_job_termination_is_failure_and_close_attempted(self):
        job = Mock()
        job.counts.return_value = (2, 2)
        job.terminate.side_effect = OSError('synthetic failure')
        process = Mock()
        process.pid = 123
        with patch('shadowpac.windows_job._Job', return_value=job), \
                patch('shadowpac.windows_job.subprocess.Popen', return_value=process), self.assertRaises(CliTransportError) as caught:
            _exercise_tree('fixed-interpreter', 'fixed-root', 'fixed-workspace', time.monotonic(), 5000)
        self.assertEqual(caught.exception.reason, CliFailure.UNCONFIRMED_TERMINATION)
        self.assertNotIn('synthetic failure', str(caught.exception))
        job.close.assert_called_once()

    @unittest.skipIf(os.name == 'nt', 'Unsupported-platform check; actual Windows test below')
    def test_non_windows_rejects_before_launch(self):
        with patch('subprocess.Popen') as launch, self.assertRaises(CliTransportError) as caught:
            run_tree_diagnostic()
        self.assertEqual(caught.exception.reason, CliFailure.INVALID_FIXTURE)
        launch.assert_not_called()

    @unittest.skipUnless(os.name == 'nt', 'Native Windows Job Object diagnostic required on owner host')
    def test_native_job_contains_two_processes_and_tears_down(self):
        # Real child/grandchild, fixed fixture only. No provider or network.
        result = run_tree_diagnostic(5000)
        self.assertEqual(result.observed_processes, 2)
        self.assertEqual(result.remaining_processes, 0)
        self.assertLess(result.elapsed_ms, 8000)


if __name__ == '__main__':
    unittest.main()
