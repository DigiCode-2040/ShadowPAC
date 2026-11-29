# SP-005 / SP-006 delivery — independent review pending

Baseline: `bdd2a3e89b90da47e34f260756003e7ab960ea43` (SP-004 accepted offline). No new ADRs, dependencies, live integration, commits or pushes. The ZIP contains the complete project source tree under `ShadowPAC/`, excluding Git history/configuration, runtime caches and local artifacts. Apply to a copy of the baseline repository and preserve its `.git` directory.

## Changes

- `shadowpac/providers.py`: immutable advisory contracts, explicit synthetic registry, internal Aegis evaluation, exact canonical-byte routing, deterministic mock, safe failure codes; no retries or fallback.
- `shadowpac/comptroller.py`: explicit trusted session budget, per-provider ceilings, pre-dispatch reservation, single in-flight call, settlement and immutable resource snapshot. Unknown usage retains ceilings; observed overruns and invalid accounting halt dispatch.
- `tests/test_providers.py` (11 tests), `tests/test_comptroller.py` (14 tests).
- `shadowpac/__init__.py`: public exports; `README.md`, `docs/ROADMAP.md`, `docs/STATUS.md`, `docs/SECURITY.md`: implemented scope, constraints and review status; this delivery note.

## Verification

Implementation-author tests on Python 3.13.5 (not independent QA): baseline 128/128; SP-005 interim checkpoint 137/137; final integrated suite 153/153 (2.216 s before packaging). `git diff --check` passed with CRLF normalization and new files included in the temporary index for diff purposes. No commit/push. No other runtime was tested for this delivery. Older Python compatibility remains deferred. No live provider or credentials were used.

## Acceptance evidence

| Requirement | Executed test method(s) |
|---|---|
| Explicit registration, unknown route, changed identity | `test_registration_and_unknown_route`, `test_changed_adapter_identity_is_rejected_before_disclosure` |
| Deterministic mock, synthetic/untrusted label, unknown vs zero usage | `test_mock_determinism_and_unknown_usage`, `test_unknown_usage_retains_ceiling_and_zero_is_distinct` |
| No dispatch on Aegis denial or forged approval; exact canonical bytes and no private context | `test_denial_and_forged_approval_never_invoke_adapter`, `test_exact_payload_destination_and_private_context`, `test_evaluation_failure_is_closed` |
| No retries/fallback, malformed response, safe failure, no output authority | `test_adapter_failure_no_retry_fallback_or_secret_diagnostic`, `test_malformed_or_wrong_destination_response`, `test_incomplete_response_instance_returns_controlled_failure`, `test_output_cannot_grant_authority_or_change_policy` |
| Invalid limits, counts and currencies; immutable configuration | `test_usage_rejects_invalid_counts`, `test_invalid_limits_currency_and_configuration`, `test_immutable_limits_and_copied_allowances` |
| Required resource gate; each exhausted limit or missing allowance blocks dispatch | `test_preflight_each_resource_limit_denies_without_invocation`, `test_resource_gate_failure_does_not_invoke_provider` |
| Aegis denial consumes no adapter budget; attempts and exact cumulative payload bytes | `test_aegis_denial_does_not_consume_resources`, `test_iteration_limit_and_cumulative_payload_exact_bytes` |
| Reservation before dispatch; precise cost reconciliation independent of decimal context | `test_reservation_precedes_adapter_and_known_usage_reconciles_exactly` |
| Unknown/failure/interruption retains reservation; overrun suppresses response and halts | `test_unknown_usage_retains_ceiling_and_zero_is_distinct`, `test_failed_malformed_and_interrupted_calls_keep_reservations`, `test_overruns_and_currency_mismatch_halt_and_suppress_output`, `test_accounting_failure_retains_reservation_and_halts` |
| Time monitoring; one active reservation; no replay; shared budget across routes | `test_elapsed_overrun_halts_no_timeout_claim`, `test_shared_gate_single_active_call_and_no_replay`, `test_session_budget_shared_across_explicit_provider_routes` |
| Existing CLI, Archive and Aegis compatibility | Original 128 tests all pass in final suite |

## Design choices and limits

No real provider, currency conversion, persistent resource ledger, authentication, hard timeout, external execution or OS/network isolation. All configuration and context creation must stay trusted; arbitrary Python code can bypass these local boundaries. Only one in-flight call per session; a trusted caller must establish new sessions, and budgets are lost on restart. Costs use integer 10^-8 currency units; known provider reports reconcile reservations, but reports and ceilings are not verified billing. Unknown usage is charged conservatively at configured ceilings and counted separately; even a zero ceiling is not proof of zero real cost. Response size is UTF-8 text size, not a provider response envelope. Elapsed time is measured after return; it cannot stop a hung adapter. Live SP-007 must independently establish enforceable provider limits, timeouts, price/usage accounting, credentials and transport boundaries before enabling any network call. Total economic cost and independent operational QA remain broader future Comptroller responsibilities. No budget defaults or live spending authorization were introduced. F-025 and F-030 remain deferred Archive findings.

## Compact independent QA prompt

Review SP-005/006 against baseline `bdd2a3e` and repository ADRs/SECURITY. Read this note, inspect the actual diff, run `python -m unittest discover -s tests -v` (expected 153) and `git diff --check` in the baseline Git workspace. Independently probe Aegis bypass, destination binding, exact bytes, forged/malformed responses, failure/replay/concurrency, exhausted budgets, unknown usage, decimal precision and overruns. Check no live integration, unauthorized architecture changes, private data or dependencies. Distinguish verified defects from future limitations. Report PASS/conditional/rework, evidence with test names or reproducible cases, severity and minimal fixes. Do not modify, commit or push. Keep output compact; SP-005/006 acceptance requires human review.
