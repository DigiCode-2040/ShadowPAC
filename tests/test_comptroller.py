import unittest
from dataclasses import FrozenInstanceError, replace
from decimal import localcontext
from unittest.mock import patch

from shadowpac.comptroller import Comptroller, ProviderAllowance, ResourceBudget
from shadowpac.providers import ProviderBroker, ProviderFailure, ProviderResponse, ProviderUsage
from shadowpac.records import CostEstimate
from test_providers import Spy, context, policy, request


def cost(amount="1", currency="USD"):
    return CostEstimate(amount, currency, "Synthetic fixture")


def budget(**changes):
    return replace(ResourceBudget(3, 1000, 300, 30, 30, cost("3"), 10**12), **changes)


def allowance(**changes):
    return replace(ProviderAllowance(100, 10, 10, cost()), **changes)


def setup(*, limits=None, per_call=None, spy=None, configured=True):
    spy = Spy() if spy is None else spy
    guard = Comptroller(limits or budget(), {"mock": per_call or allowance()} if configured else {})
    return guard, ProviderBroker(policy(), [spy], guard), spy


class ComptrollerTests(unittest.TestCase):
    def test_invalid_limits_currency_and_configuration(self):
        for value in (-1, True, 2.5, "2"):
            with self.assertRaises(ValueError):
                budget(max_attempts=value)
            with self.assertRaises(ValueError):
                allowance(max_input_tokens=value)
        with self.assertRaises(ValueError):
            Comptroller(budget(), {"mock": allowance(max_cost=cost("1", "EUR"))})
        with self.assertRaises(ValueError):
            ProviderBroker(policy(), [Spy()], None)

    def test_immutable_limits_and_copied_allowances(self):
        limits = budget()
        with self.assertRaises(FrozenInstanceError):
            limits.max_attempts = 100
        source = {"mock": allowance()}
        guard = Comptroller(limits, source)
        source.clear()
        ticket = guard.reserve("mock", 1)
        self.assertIsNotNone(ticket)
        guard.settle(ticket)
        with self.assertRaises(FrozenInstanceError):
            guard.snapshot().attempts = 0

    def test_preflight_each_resource_limit_denies_without_invocation(self):
        for name, value in (("max_attempts", 0), ("max_payload_bytes", 1),
                            ("max_response_bytes", 99), ("max_input_tokens", 9),
                            ("max_output_tokens", 9), ("max_cost", cost("0.99")),
                            ("max_elapsed_ns", 0)):
            with self.subTest(resource=name):
                guard, broker, spy = setup(limits=budget(**{name: value}))
                self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
                self.assertEqual(spy.calls, [])
                self.assertEqual(guard.snapshot().attempts, 0)
        guard, broker, spy = setup(configured=False)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(spy.calls, [])

    def test_aegis_denial_does_not_consume_resources(self):
        guard, broker, spy = setup()
        self.assertEqual(broker.advise(request(), context("PRIVATE")).failure, ProviderFailure.DISCLOSURE_DENIED)
        self.assertEqual(guard.snapshot().attempts, 0)
        self.assertEqual(spy.calls, [])

    def test_iteration_limit_and_cumulative_payload_exact_bytes(self):
        size = len('{"topic":"Public café"}'.encode())
        guard, broker, spy = setup(limits=budget(max_attempts=1))
        self.assertIsNotNone(broker.advise(request(), context()).response)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(guard.snapshot().payload_bytes, size)
        self.assertEqual(len(spy.calls), 1)
        guard, broker, spy = setup(limits=budget(max_payload_bytes=2*size-1))
        self.assertIsNotNone(broker.advise(request(), context()).response)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(len(spy.calls), 1)

    def test_reservation_precedes_adapter_and_known_usage_reconciles_exactly(self):
        spy = Spy(response=ProviderResponse("mock", "é", ProviderUsage(2, 3, cost("0.12345678"))))
        guard, broker, _ = setup(spy=spy)
        original = spy.advise
        def inspect_reservation(payload):
            snapshot = guard.snapshot()
            self.assertTrue(snapshot.in_flight)
            self.assertEqual(snapshot.attempts, 1)
            self.assertEqual(snapshot.charged_cost_units, 100000000)
            self.assertEqual(snapshot.charged_input_tokens, 10)
            return original(payload)
        spy.advise = inspect_reservation
        with localcontext() as ctx:
            ctx.prec = 3
            result = broker.advise(request(), context())
        self.assertIsNotNone(result.response)
        state = guard.snapshot()
        self.assertFalse(state.in_flight)
        self.assertEqual(state.charged_cost_units, 12345678)
        self.assertEqual(state.reported_cost_units, 12345678)
        self.assertEqual(state.charged_input_tokens, 2)
        self.assertEqual(state.charged_output_tokens, 3)
        self.assertEqual(state.charged_response_bytes, 2)
        self.assertEqual(state.unknown_cost_calls, 0)

    def test_unknown_usage_retains_ceiling_and_zero_is_distinct(self):
        guard, broker, spy = setup(limits=budget(max_cost=cost("1")))
        response = broker.advise(request(), context()).response
        self.assertIsNone(response.usage.cost)
        state = guard.snapshot()
        self.assertEqual(state.charged_cost_units, 100000000)
        self.assertEqual(state.reported_cost_units, 0)
        self.assertEqual(state.unknown_cost_calls, 1)
        self.assertEqual(state.unknown_input_token_calls, 1)
        self.assertEqual(state.charged_input_tokens, 10)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(len(spy.calls), 1)
        spy = Spy(response=ProviderResponse("mock", "Fixture", ProviderUsage(0, 0, cost("0"))))
        guard, broker, _ = setup(spy=spy)
        self.assertIsNotNone(broker.advise(request(), context()).response)
        state = guard.snapshot()
        self.assertEqual(state.charged_cost_units, 0)
        self.assertEqual(state.unknown_cost_calls, 0)
        self.assertEqual(state.charged_input_tokens, 0)
        self.assertEqual(state.unknown_input_token_calls, 0)

    def test_failed_malformed_and_interrupted_calls_keep_reservations(self):
        for spy, expected in ((Spy(error=RuntimeError("private fixture")), ProviderFailure.ADAPTER_FAILED),
                              (Spy(response={"approved": True}), ProviderFailure.INVALID_RESPONSE)):
            guard, broker, _ = setup(spy=spy, limits=budget(max_cost=cost("1")))
            result = broker.advise(request(), context())
            self.assertEqual(result.failure, expected)
            self.assertNotIn("private fixture", repr(result))
            state = guard.snapshot()
            self.assertFalse(state.in_flight)
            self.assertEqual(state.attempts, 1)
            self.assertEqual(state.unknown_cost_calls, 1)
            self.assertEqual(state.charged_response_bytes, 100)
            self.assertEqual(state.charged_cost_units, 100000000)
            self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        guard, broker, _ = setup(spy=Spy(error=KeyboardInterrupt()))
        with self.assertRaises(KeyboardInterrupt):
            broker.advise(request(), context())
        self.assertFalse(guard.snapshot().in_flight)
        self.assertEqual(guard.snapshot().unknown_cost_calls, 1)

    def test_overruns_and_currency_mismatch_halt_and_suppress_output(self):
        for response in (ProviderResponse("mock", "x"*101),
                         ProviderResponse("mock", "Fixture", ProviderUsage(11, 0, cost("0"))),
                         ProviderResponse("mock", "Fixture", ProviderUsage(0, 11, cost("0"))),
                         ProviderResponse("mock", "Fixture", ProviderUsage(0, 0, cost("1.00000001"))),
                         ProviderResponse("mock", "Fixture", ProviderUsage(0, 0, cost("0", "EUR")))):
            guard, broker, spy = setup(spy=Spy(response=response))
            result = broker.advise(request(), context())
            self.assertEqual(result.failure, ProviderFailure.RESOURCE_OVERRUN)
            self.assertIsNone(result.response)
            self.assertTrue(guard.snapshot().halted)
            self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
            self.assertEqual(len(spy.calls), 1)

    def test_elapsed_overrun_halts_no_timeout_claim(self):
        guard, broker, spy = setup(limits=budget(max_elapsed_ns=10))
        with patch("shadowpac.comptroller.monotonic_ns", side_effect=[100, 111]):
            self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_OVERRUN)
        self.assertEqual(guard.snapshot().elapsed_ns, 11)
        self.assertTrue(guard.snapshot().halted)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(len(spy.calls), 1)

    def test_shared_gate_single_active_call_and_no_replay(self):
        guard, broker, spy = setup()
        ticket = guard.reserve("mock", 1)
        self.assertIsNotNone(ticket)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(spy.calls, [])
        self.assertTrue(guard.settle(ticket))
        with self.assertRaises(ValueError):
            guard.settle(ticket)
        self.assertIsNotNone(broker.advise(request(), context()).response)
        self.assertEqual(guard.snapshot().attempts, 2)

    def test_resource_gate_failure_does_not_invoke_provider(self):
        guard, broker, spy = setup()
        with patch.object(guard, "reserve", side_effect=RuntimeError("private fixture")):
            result = broker.advise(request(), context())
        self.assertEqual(result.failure, ProviderFailure.RESOURCE_FAILED)
        self.assertEqual(spy.calls, [])
        self.assertNotIn("private fixture", repr(result))

    def test_session_budget_shared_across_explicit_provider_routes(self):
        first, second = Spy(), Spy("other")
        shared_policy = type(policy())({("mock", "research"): {"topic": "PUBLIC"},
                                        ("other", "research"): {"topic": "PUBLIC"}})
        guard = Comptroller(budget(max_attempts=1), {"mock": allowance(), "other": allowance()})
        broker = ProviderBroker(shared_policy, [first, second], guard)
        self.assertIsNotNone(broker.advise(request(), context()).response)
        self.assertEqual(broker.advise(request("other"), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(len(first.calls), 1)
        self.assertEqual(second.calls, [])

    def test_accounting_failure_retains_reservation_and_halts(self):
        guard, broker, spy = setup()
        with patch("shadowpac.comptroller.monotonic_ns", side_effect=[100, RuntimeError("clock failed")]):
            self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_OVERRUN)
        state = guard.snapshot()
        self.assertTrue(state.halted)
        self.assertFalse(state.in_flight)
        self.assertEqual(state.charged_cost_units, 100000000)
        self.assertEqual(state.unknown_cost_calls, 1)
        self.assertEqual(broker.advise(request(), context()).failure, ProviderFailure.RESOURCE_DENIED)
        self.assertEqual(len(spy.calls), 1)
