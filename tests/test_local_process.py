import os
import subprocess
from pathlib import Path
import time
import unittest
from unittest.mock import patch

from shadowpac.cli_transport import CliFailure, CliLimits, CliTransportError
from shadowpac.local_process import SyntheticCase, run_synthetic


class LocalProcessTests(unittest.TestCase):
    def check_failure(self, case, limits, reason):
        with self.assertRaises(CliTransportError) as caught:
            run_synthetic(case, limits)
        self.assertIs(caught.exception.reason, reason)
        self.assertEqual(str(caught.exception), reason.value)

    def test_real_child_and_exact_combined_limit(self):
        result = run_synthetic(SyntheticCase.SUCCESS, CliLimits(17, 5000))
        self.assertEqual(result.stdout, b'local fixture')
        self.assertEqual(result.stderr, b'note')
        self.assertNotIn('local fixture', repr(result))
        self.check_failure(SyntheticCase.SUCCESS, CliLimits(16, 5000), CliFailure.OUTPUT_LIMIT)

    def test_real_deadline(self):
        start = time.monotonic()
        self.check_failure(SyntheticCase.SLEEP, CliLimits(64, 150), CliFailure.TIMEOUT)
        self.assertLess(time.monotonic()-start, 4)

    def test_streaming_stdout_and_stderr(self):
        for case in (SyntheticCase.STDOUT_FLOOD, SyntheticCase.STDERR_FLOOD):
            with self.subTest(case=case):
                self.check_failure(case, CliLimits(8192, 5000), CliFailure.OUTPUT_LIMIT)

    def test_combined_streams(self):
        self.check_failure(SyntheticCase.COMBINED, CliLimits(63, 5000), CliFailure.OUTPUT_LIMIT)
        result = run_synthetic(SyntheticCase.COMBINED, CliLimits(64, 5000))
        self.assertEqual(len(result.stdout)+len(result.stderr), 64)

    def test_nonzero_safe_error(self):
        self.check_failure(SyntheticCase.NONZERO, CliLimits(128, 5000), CliFailure.NONZERO_EXIT)

    def test_environment_and_empty_workspace(self):
        with patch.dict(os.environ, {'SHADOWPAC_TEST_SECRET':'synthetic-secret'}):
            result = run_synthetic(SyntheticCase.ENVIRONMENT, CliLimits(128, 5000))
        self.assertEqual(result.stdout.strip(), b'clean')

    def test_no_arbitrary_command_or_excessive_limits(self):
        with patch('shadowpac.local_process.subprocess.Popen') as launch:
            for case, limits in [('cmd.exe', CliLimits(64, 5000)), (SyntheticCase.SUCCESS, CliLimits(1048577, 5000)), (SyntheticCase.SUCCESS, CliLimits(64, 30001))]:
                self.check_failure(case, limits, CliFailure.INVALID_FIXTURE)
            launch.assert_not_called()

    def test_launch_failure_sanitized(self):
        with patch('shadowpac.local_process.subprocess.Popen', side_effect=OSError('synthetic secret')):
            self.check_failure(SyntheticCase.SUCCESS, CliLimits(64, 5000), CliFailure.LOCAL_PROCESS_FAILED)

    def test_direct_child_reaped_and_workspace_removed(self):
        real_launch = subprocess.Popen
        for case, limit, reason in (
            (SyntheticCase.SUCCESS, CliLimits(64, 5000), None),
            (SyntheticCase.SLEEP, CliLimits(64, 150), CliFailure.TIMEOUT),
            (SyntheticCase.STDOUT_FLOOD, CliLimits(64, 5000), CliFailure.OUTPUT_LIMIT),
        ):
            children = []
            workspaces = []
            def launch(*args, **kwargs):
                self.assertFalse(kwargs['shell'])
                self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
                self.assertTrue(Path(args[0][0]).is_absolute())
                workspaces.append(Path(kwargs['cwd']))
                child = real_launch(*args, **kwargs)
                children.append(child)
                return child
            with self.subTest(case=case), patch('shadowpac.local_process.subprocess.Popen', side_effect=launch):
                if reason is None:
                    run_synthetic(case, limit)
                else:
                    self.check_failure(case, limit, reason)
            self.assertEqual(len(children), 1)
            self.assertIsNotNone(children[0].poll())
            self.assertTrue(children[0].stdout.closed)
            self.assertTrue(children[0].stderr.closed)
            self.assertFalse(workspaces[0].exists())

    def test_fixture_dispatch_cannot_launch_local_process(self):
        from shadowpac.cli_transport import FixtureCliTransport, FixtureExecution
        from shadowpac.grok import GrokFixtureAdapter
        adapter = GrokFixtureAdapter(FixtureCliTransport('grok', CliLimits(256, 5000),
            FixtureExecution(b'{"text":"fixture","usage":{"input_tokens":null,"output_tokens":null}}')))
        with patch('shadowpac.local_process.subprocess.Popen') as launch:
            adapter.advise(b'{"topic":"public"}')
            launch.assert_not_called()
