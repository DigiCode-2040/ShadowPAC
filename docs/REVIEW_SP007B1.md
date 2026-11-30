# SP-007B1 — Offline Grok adapter review

Status: accepted within B1 scope; owner-supplied Grok QA PASS at `3dd3003`, 164 tests on Python 3.15.0, 0.668 s. Parent SP-007B is not complete.
Baseline: `ShadowPAC_SP007A.zip` (153 tests, SP-005/006 accepted on owner-supplied independent QA). No live execution or D-006 scope change. Installed-version help: Grok Build 1.0.92, Copilot 1.0.117, Codex 0.172.0. Windows Python 3.15.0 baseline validation reported by owner; B1 validated on Linux Python 3.13.5 only.

## Implementation and decisions

- `shadowpac/cli_transport.py`: immutable inert invocation plan, explicit capture limits, synthetic capture/replay and fixed failure reasons. No filesystem or subprocess API. The plan's executable name and prompt-file placeholder are not executable resolution or actual materialized files.
- `shadowpac/grok.py`: Grok candidate synthetic adapter integrated with existing broker; fixed flags from the supplied help; exact canonical payload bytes separate from arguments; normalized strict JSON fixture envelope (`text`, `usage` with `input_tokens`/`output_tokens`, either integer or null); cost always unknown. No claim that this envelope matches Grok's real output. Existing synthetic and untrusted response guards remain unchanged.
- Existing Aegis and Comptroller gate dispatch; no direct live backend, retry, fallback, credential, or new dependency. Transport failures become the broker's existing fixed adapter failure. Failed calls retain reservations; reported token counts are synthetic and unverified. Stdout/stderr capture size is distinct from broker response-text accounting.
- Split SP-007B into B1 (offline fixture behavior) and B2 (actual local synthetic-process harness and Windows containment verification). This is a sequencing choice, not an expansion of privileges. It avoids representing simulated timeout or termination as real enforcement. Alternative: implement an actual subprocess runner immediately; rejected until a bounded harness can be independently tested. Alternative: defer all development until local isolation is available; rejected because the fixture boundary can be validated now. Rollback: remove the new modules, exports, tests and associated documentation; existing broker and runtime are unchanged.

## Acceptance-to-test mapping

| Scenario | Method in `tests/test_cli_transport.py` |
|---|---|
| Fixed argument tuple, exact prompt bytes and metacharacters | `test_plan_fixed_args_exact_bytes_no_payload_in_args` |
| Noncanonical/malformed payload, duplicate keys, unsupported values | `test_noncanonical_or_invalid_payload_rejected` |
| Combined captured stdout/stderr byte limit, exact boundary | `test_capture_combined_byte_limit` |
| Simulated timeout, termination status, nonzero exit; safe error | `test_timeout_and_termination_are_simulated` |
| Destination binding and invalid limits | `test_wrong_destination_and_invalid_limits` |
| Broker-to-adapter exact public bytes, private context excluded, synthetic output | `test_broker_dispatch_exact_bytes_and_synthetic_response` |
| Aegis and Comptroller denials cause zero transport calls | `test_denials_never_reach_transport` |
| Malformed UTF-8/JSON, duplicate keys, bad usage, forged authority | `test_malformed_fixture_response_rejected` |
| Unknown usage and failure retain reservations | `test_unknown_usage_and_failed_call_reservations` |
| Default repr excludes raw payload and capture | `test_fixture_representations_omit_payload_and_raw_output` |
| Fixture dispatch does not call subprocess/socket | `test_no_subprocess_or_network_on_fixture_dispatch` |

Full regression suite: 164 tests passed (153 baseline + 11 new), Python 3.13.5. B1 itself implements no actual timeout, streaming output cap, child termination, native Windows isolation or actual provider protocol tests. No provider inference performed. No authentication or subscription checks completed; no spending authorized.

## Independent QA prompt

Review complete worktree against SP-007A (including new files), approved ADRs, SECURITY.md and this review. Run `py -3.15 -m unittest discover -s tests -v` (Windows) or `python -m unittest discover -s tests -v` (other validated runtimes), expected 164; run `git diff --check`, including new files. Probe canonical payload binding, denied dispatch, fixture limits, malformed JSON, usage/failure settlement, repr leakage, synthetic-only guard and absence of process/network calls. Distinguish simulated fixture controls from actual process security. Report PASS/CONDITIONAL/REWORK for B1 only, findings with reproducible evidence, test counts/runtime and minimal fixes. Do not modify, commit, push or invoke a live provider.

## B2 gate

Use only synthetic local child processes; demonstrate bounded streaming stdout/stderr, wall-clock deadline, process-tree teardown (including descendants), no shell interpolation, safe executable resolution, bounded input and environment, and clean workspace lifecycle. Windows containment must be verified on the actual deployment host; do not claim cwd or CLI flags constitute isolation. Keep real provider execution disabled. Before live validation additionally verify account authentication, included allowance and disabled overage purchases, provider retention, effective sandbox/MCP/tool controls and real response schema. Separate owner authorization required for each initial live test. Do not weaken the synthetic-only broker before the live authorization boundary is reviewed.
