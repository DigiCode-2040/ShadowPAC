import unittest
from unittest.mock import patch

from shadowpac.cli_transport import (CliFailure, CliInvocation, CliLimits,
    CliTransportError, FixtureCliTransport, FixtureExecution)
from shadowpac.grok import GrokFixtureAdapter
from shadowpac.aegis import (ClassifiedDisclosureValue, OutboundRequest,
    TrustedDisclosureContext, TrustedLocalEgressPolicy)
from shadowpac.comptroller import Comptroller, ProviderAllowance, ResourceBudget
from shadowpac.providers import ProviderBroker, ProviderFailure
from shadowpac.records import CostEstimate


PAYLOAD = '{"topic":"Public café"}'.encode()
RESPONSE = b'{"text":"Synthetic advice","usage":{"input_tokens":2,"output_tokens":3}}'


def transport(capture=None, limit=1024, timeout=100):
    return FixtureCliTransport("grok", CliLimits(limit, timeout),
                               capture if capture is not None else FixtureExecution(RESPONSE))


def broker(adapter, attempts=1):
    cost = CostEstimate("0", "USD", "Synthetic")
    guard = Comptroller(ResourceBudget(attempts, 1000, 1000, 100, 100, cost, 10**12),
                        {"grok": ProviderAllowance(1000, 100, 100, cost)})
    policy = TrustedLocalEgressPolicy({("grok", "research"): {"topic": "PUBLIC"}})
    return ProviderBroker(policy, [adapter], guard), guard


def context(classification="PUBLIC"):
    return TrustedDisclosureContext({"topic": ClassifiedDisclosureValue("Public café", classification),
                                    "private": ClassifiedDisclosureValue("private fixture", "PRIVATE")})


class CliFixtureTests(unittest.TestCase):
    def test_plan_fixed_args_exact_bytes_no_payload_in_args(self):
        adapter = GrokFixtureAdapter(transport())
        plan = adapter.plan(PAYLOAD)
        self.assertEqual(plan.prompt_bytes, PAYLOAD)
        self.assertEqual(plan.executable, "grok")
        self.assertEqual(plan.arguments, ("--prompt-file", "approved-payload.json", "--output-format", "json",
            "--max-turns", "1", "--no-memory", "--no-subagents", "--no-plan", "--disable-web-search"))
        self.assertEqual(adapter.plan(b'{"topic":"& whoami"}').arguments, plan.arguments)
        self.assertNotIn("Public café", repr(plan.arguments))

    def test_noncanonical_or_invalid_payload_rejected(self):
        adapter = GrokFixtureAdapter(transport())
        for payload in (b'{ "topic":"x"}', b'{"topic":"x","topic":"y"}', b'[]', b'{}',
                        b'{"topic":1}', b'\xff', b'{"topic":"\\ud800"}', b'{"b":"x","a":"y"}'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                adapter.plan(payload)

    def test_capture_combined_byte_limit(self):
        capture = FixtureExecution(b'abc', b'de')
        plan = GrokFixtureAdapter(transport()).plan(PAYLOAD)
        self.assertEqual(transport(capture, limit=5).run(plan), b'abc')
        with self.assertRaises(CliTransportError) as caught:
            transport(capture, limit=4).run(plan)
        self.assertEqual(caught.exception.reason, CliFailure.OUTPUT_LIMIT)

    def test_timeout_and_termination_are_simulated(self):
        plan = GrokFixtureAdapter(transport()).plan(PAYLOAD)
        for capture, reason in ((FixtureExecution(RESPONSE, elapsed_ms=101), CliFailure.TIMEOUT),
            (FixtureExecution(RESPONSE, timed_out=True), CliFailure.TIMEOUT),
            (FixtureExecution(RESPONSE, terminated=False), CliFailure.UNCONFIRMED_TERMINATION),
            (FixtureExecution(RESPONSE, stderr=b'secret', exit_code=1), CliFailure.NONZERO_EXIT)):
            with self.subTest(reason=reason), self.assertRaises(CliTransportError) as caught:
                transport(capture).run(plan)
            self.assertEqual(caught.exception.reason, reason)
            self.assertNotIn('secret', str(caught.exception))
        self.assertEqual(transport(FixtureExecution(RESPONSE, elapsed_ms=100)).run(plan), RESPONSE)

    def test_wrong_destination_and_invalid_limits(self):
        with self.assertRaises(CliTransportError):
            transport().run(CliInvocation("other", "grok", (), PAYLOAD))
        for args in ((True, 1), (1, 0), (-1, 1)):
            with self.assertRaises(ValueError):
                CliLimits(*args)
        with self.assertRaises(ValueError):
            GrokFixtureAdapter(FixtureCliTransport("other", CliLimits(100, 100), FixtureExecution(RESPONSE)))

    def test_broker_dispatch_exact_bytes_and_synthetic_response(self):
        adapter = GrokFixtureAdapter(transport())
        service, guard = broker(adapter)
        with patch.object(FixtureCliTransport, 'run', autospec=True, return_value=RESPONSE) as run:
            result = service.advise(OutboundRequest("grok", "research", ("topic",)), context())
        self.assertEqual(run.call_args.args[1].prompt_bytes, PAYLOAD)
        self.assertTrue(result.response.synthetic)
        self.assertFalse(result.response.trusted)
        self.assertEqual(result.response.usage.input_tokens, 2)
        self.assertIsNone(result.response.usage.cost)
        self.assertEqual(guard.snapshot().attempts, 1)
        self.assertEqual(guard.snapshot().payload_bytes, len(PAYLOAD))

    def test_denials_never_reach_transport(self):
        adapter = GrokFixtureAdapter(transport())
        for attempts, classification, expected in ((1, 'PRIVATE', ProviderFailure.DISCLOSURE_DENIED),
                                                     (0, 'PUBLIC', ProviderFailure.RESOURCE_DENIED)):
            service, _ = broker(adapter, attempts)
            with patch.object(FixtureCliTransport, 'run') as run:
                result = service.advise(OutboundRequest("grok", "research", ("topic",)), context(classification))
                self.assertEqual(result.failure, expected)
                run.assert_not_called()

    def test_malformed_fixture_response_rejected(self):
        for raw in (b'\xff', b'not json', b'{"text":"x","text":"y","usage":{}}',
                    b'{"text":"x","usage":{"input_tokens":true,"output_tokens":0}}',
                    b'{"text":"x","usage":{"input_tokens":NaN,"output_tokens":0}}',
                    b'{"text":"x","usage":{"input_tokens":0,"output_tokens":0},"authority":true}',
                    b'{"text":"x","usage":{"input_tokens":-1,"output_tokens":0}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                GrokFixtureAdapter(transport(FixtureExecution(raw))).advise(PAYLOAD)

    def test_unknown_usage_and_failed_call_reservations(self):
        raw = b'{"text":"fixture","usage":{"input_tokens":null,"output_tokens":null}}'
        service, guard = broker(GrokFixtureAdapter(transport(FixtureExecution(raw))))
        result = service.advise(OutboundRequest("grok", "research", ("topic",)), context())
        self.assertIsNone(result.response.usage.input_tokens)
        self.assertEqual(guard.snapshot().charged_input_tokens, 100)
        service, guard = broker(GrokFixtureAdapter(transport(FixtureExecution(RESPONSE, exit_code=1))))
        result = service.advise(OutboundRequest("grok", "research", ("topic",)), context())
        self.assertEqual(result.failure, ProviderFailure.ADAPTER_FAILED)
        self.assertEqual(guard.snapshot().charged_input_tokens, 100)
        self.assertFalse(guard.snapshot().in_flight)

    def test_fixture_representations_omit_payload_and_raw_output(self):
        plan = GrokFixtureAdapter(transport()).plan(PAYLOAD)
        capture = FixtureExecution(b"sensitive stdout", b"sensitive stderr")
        self.assertNotIn("Public", repr(plan))
        self.assertNotIn("sensitive", repr(capture))
        self.assertNotIn("sensitive", repr(transport(capture)))

    def test_no_subprocess_or_network_on_fixture_dispatch(self):
        with patch('subprocess.Popen', side_effect=AssertionError('process invoked')), \
                patch('socket.socket', side_effect=AssertionError('network invoked')):
            self.assertEqual(GrokFixtureAdapter(transport()).advise(PAYLOAD).text, "Synthetic advice")


if __name__ == '__main__':
    unittest.main()
