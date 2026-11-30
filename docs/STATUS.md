# Project Status

**Last checked:** 2026-11-29
**Phase:** Offline mock-first prototype

This page describes the repository state, not the intended future architecture. Update it when implementation or test evidence changes. Do not mark planned work as implemented based on design documents alone.

## Implemented

- Project reference and persistent Copilot development instructions.
- Initial README and focused decision, roadmap, security, upstream, and status documents.
- Dependency-free Python CLI for topic validation, synthetic fixture workflow, and proposal generation.
- Explicit save confirmation for the displayed report and path; existing files are not overwritten.
- Documentation baseline updated for the 2026-11-27 architectural decisions, work-package sequence, and planned-versus-implemented status.
- Implemented the SP-002A standard-library Objective data contract for tasks, projects, and initiatives. It provides enum-backed work types and lifecycle states, deterministic UTC-aware validation, optional target dates and review intervals, JSON-compatible serialization, and no execution or persistence behavior.
- Implemented the SP-002B standard-library DelegatedTicket, SourceProvenance, and Evidence contracts. They provide enum-backed task types, source types, and evidence levels; nested JSON-compatible serialization; immutable collections; deterministic validation; and no network, execution, persistence, worker, or approval behavior.
- Implemented the SP-002C standard-library CostEstimate, ProposalRecord, DecisionRecord, and OutcomeRecord contracts. They provide decimal monetary estimates, immutable proposal and decision records, nested JSON-compatible serialization, outcome classifications, and no approval, execution, persistence, network, or financial-transaction behavior.
- Implemented the SP-003A SQLite Archive foundation with Objective insert, retrieve, and deterministic list operations. Archives require an explicit caller-supplied path, reject missing parent directories and unsupported schema versions, enforce foreign keys, use transactions, and support in-memory testing.
- SP-003A-R1 hardened existing-database acceptance with reusable PRAGMA-based table and column validation, preserving incompatible databases unchanged. SQLite journal, WAL, and shared-memory sidecar patterns are excluded by repository ignore rules.
- SP-003A-R2 validates archive_metadata structure before querying its contents and rejects SQLite-overflowing review intervals before writes begin. Archive write exceptions now trigger transaction rollback and subsequent valid writes remain usable.
- SP-003B extends the Archive to schema version 2 with persisted DelegatedTicket and Evidence records, nested SourceProvenance metadata, and Objective/Ticket foreign-key relationships. Version-1 databases require explicit `Archive.upgrade_to_v2(path)` authorization and are not silently migrated.
- SP-003C implements schema version 3 with persisted ProposalRecord, DecisionRecord, and OutcomeRecord data, ordered evidence associations, exact decimal monetary JSON, and explicit version-2-to-version-3 upgrade behavior. Proposal decisions and outcomes do not grant execution authority.
- SP-003D implements read-only Archive integrity inspection, foreign-key orphan rejection, and transaction-safeguarded explicit upgrades. It reports physical, schema, relationship, serialized-record, and evidence-position findings without repairing records.
- SP-003C, SP-003D, and overall SP-003 are accepted.
- SP-004A/B implement immutable destination/task-scoped disclosure rules, separate trusted values from untrusted field selection, supplemental sensitive-content inspection, and nonpersistent disclosure decision metadata. SP-004B-R1 adds explicit trusted-value classifications, canonical JSON payload sizing, and aggregate identifier inspection. SP-004 is accepted within its offline scope (independent review of bdd2a3e).
- SP-005 implements a provider-neutral advisory protocol, explicit local registry, Aegis-invoking broker, canonical approved byte routing, synthetic mock adapter, validated response/usage records and controlled failures. No live provider integration, automatic retries, fallback or execution. SP-005 accepted on owner-supplied independent QA report (153 tests on Python 3.14.3).
- SP-006 requires a trusted in-memory Comptroller at the broker. Explicit session budgets and per-provider allowances gate attempts, exact outbound JSON bytes, reserved response-text bytes, input/output tokens and cost; elapsed adapter handling time is monitored. Unknown or failed usage retains reservations, and reported overruns or accounting failures halt further dispatch. SP-006 accepted on the same independent QA report. No persistent treasury, real billing assurance, hard timeouts, or OS isolation.
- Resolved F-021 through F-023 with exact schema relationship checks, orphan rejection, backup guidance, and strengthened rollback coverage.
- Resolved F-024 through F-026 with transaction-safeguarded upgrades, focused integrity regressions, and version-3 storage documentation.
- SP-003D-R1 resolves F-027 transaction ownership, F-028 composite-key and no-foreign-key validation consistency, and F-029 removal of inspection no-op code.
- F-031 through F-036 are resolved by normalized policy conflict rejection, trusted classified-value separation, destination/task-scoped permissions, a single canonical evaluator, canonical JSON byte limits, and aggregate identifier inspection. F-037 is resolved by correcting the backlog descriptions; F-006 older Python compatibility, F-025 residual Archive regression coverage, and F-030 equivalent duplicate foreign-key definitions remain open.
- The Archive is limited to synthetic development records. Database and sidecar files are not encrypted; trusted local filesystem access is required. Archive records do not authenticate identities or grant authority, and the implementation does not provide tamper-evident audit logging.
- Resolved Objective review findings F-007 through F-009: UTC normalization overflow is converted to controlled validation errors, serialized timestamps and dates use a documented Python 3.10-compatible ISO 8601 subset, and nullable Objective fields have explicit Optional annotations.
- Resolved F-010: timestamp deserialization now rejects timezone offset hours above 23 and offset minutes above 59 before parsing, and valid offsets are normalized to UTC.
- Resolved F-011 and F-012: monetary amounts are limited to 18 integer digits, 8 fractional digits, and 64 incoming string characters; serialized amounts require plain ASCII fixed-decimal strings and reject underscores, Unicode digits, scientific notation, and malformed precision.
- Resolved F-016: signed Decimal and serialized zero values are rejected consistently, while ordinary zero and valid nonzero values retain exact round trips.

The prototype does not perform external research, model inference, comprehensive private-data filtering, arbitrary execution, or persistent audit logging. The broker and Comptroller are offline library APIs; the CLI remains unchanged.

## Verification

| Area | Current status |
|---|---|
| Application setup/run instructions | `python -m shadowpac` from the repository root; standard library only. Python 3.10+ remains the declared target; current validation targets Python 3.12+. This delivery was tested on 3.13.5 only. |
| Automated tests | `python -m unittest discover -s tests -v`: 153 tests passed on Python 3.13.5, 2026-11-29 (implementation-author validation); baseline 128, intermediate SP-005 checkpoint 137, final 153. Prior baseline tests on 3.12.6 and 3.14.3 do not establish compatibility of this delivery. Owner-supplied independent SP-005/006 review: PASS, 153 tests on Python 3.14.3, no findings. SP-007A documentation baseline re-run: 153 tests on Python 3.13.5. SP-007B1: 164 tests on Python 3.13.5 (implementation-author validation, 11 new fixture tests); owner-supplied Grok QA PASS at 3dd3003 (164 tests, Python 3.15.0, 0.668 s). |
| Security acceptance checks | Offline Aegis, mock provider routing, and session resource-limit scenarios are covered; broader network, billing, authentication, execution, OS-isolation and persistent-audit checks remain unimplemented. |
| Upstream components | Candidate list only; none recorded as adopted or verified. |
| Architecture and technology selections | Several choices remain proposed; see `DECISIONS.md`. |

## SP-007A

Official integration research and installed-version capability checks complete. Owner reports Windows, Python 3.15.0 and 153/153 baseline tests; installed CLI help supplied for Grok Build 1.0.92, Copilot 1.0.117 and Codex 0.172.0. These are owner-supplied baseline results, not independent tests of B1. Account authentication, entitlement, zero-overage and effective isolation verification remain pending. See `SP007A_PROVIDER_EVALUATION.md`. No live dispatch.

## SP-007B1 — Offline fixture adapter (accepted)

A reusable inert CLI invocation contract, synthetic fixture replay transport and Grok candidate adapter are implemented. The adapter receives canonical broker-approved bytes and emits only synthetic, untrusted advisory responses from a strict normalized JSON fixture envelope. Capture validation rejects simulated timeout, unconfirmed termination, nonzero exit and combined stdout/stderr overflow. No actual subprocess, file write, credential access, network or provider-specific raw response parsing is implemented. B2A adds a separate fixed synthetic-child harness; B2B containment remains planned. See `REVIEW_SP007B1.md` for evidence and remaining gates.

## SP-007B2A — Local synthetic process harness

Implemented pending independent QA: fixed trusted Python child cases, explicit environment, empty temporary workspace, combined streaming capture cap, monotonic deadline, direct-child kill/wait, and fixed diagnostics. No provider adapter can use this harness. Native Windows testing, descendant containment and live readiness remain pending. See `REVIEW_SP007B2A.md`. Development tests: 174 on Python 3.13.5 (164 baseline + 10 new).

## Outstanding work

1. Older Python verification is deferred by the owner; the declared minimum has not been formally changed.
2. Define evidence-based success measures before evaluating personal benefit.
3. Define host, authentication, storage, and provider assumptions before adding persistent or networked capabilities.
4. Decide whether local model inference is necessary; estimate hardware and compute costs before selecting a model.
5. Verify live-provider transport, accounting bounds, entitlements and deployment controls before enabling external research or inference.
6. Evaluate upstream candidates only when an approved need exists, then record verified provenance in `UPSTREAM.md`.

## Updating this page

For each significant capability, record its implementation state, evidence or test command and result, known limitations, and related decision or security requirement. Date status updates. Clearly separate not started, in progress, implemented, and verified.
