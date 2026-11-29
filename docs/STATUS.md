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
- SP-004A/B implement immutable destination/task-scoped disclosure rules, separate trusted values from untrusted field selection, supplemental sensitive-content inspection, and nonpersistent disclosure decision metadata. SP-004 is conditionally accepted; SP-004B-R1 adds explicit trusted-value classifications, canonical JSON payload sizing, and aggregate identifier inspection pending independent review.
- Resolved F-021 through F-023 with exact schema relationship checks, orphan rejection, backup guidance, and strengthened rollback coverage.
- Resolved F-024 through F-026 with transaction-safeguarded upgrades, focused integrity regressions, and version-3 storage documentation.
- SP-003D-R1 resolves F-027 transaction ownership, F-028 composite-key and no-foreign-key validation consistency, and F-029 removal of inspection no-op code.
- F-031 through F-036 are resolved by normalized policy conflict rejection, trusted classified-value separation, destination/task-scoped permissions, a single canonical evaluator, canonical JSON byte limits, and aggregate identifier inspection. F-037 is resolved by correcting the backlog descriptions; F-006 older Python compatibility, F-025 residual Archive regression coverage, and F-030 equivalent duplicate foreign-key definitions remain open.
- The Archive is limited to synthetic development records. Database and sidecar files are not encrypted; trusted local filesystem access is required. Archive records do not authenticate identities or grant authority, and the implementation does not provide tamper-evident audit logging.
- Resolved Objective review findings F-007 through F-009: UTC normalization overflow is converted to controlled validation errors, serialized timestamps and dates use a documented Python 3.10-compatible ISO 8601 subset, and nullable Objective fields have explicit Optional annotations.
- Resolved F-010: timestamp deserialization now rejects timezone offset hours above 23 and offset minutes above 59 before parsing, and valid offsets are normalized to UTC.
- Resolved F-011 and F-012: monetary amounts are limited to 18 integer digits, 8 fractional digits, and 64 incoming string characters; serialized amounts require plain ASCII fixed-decimal strings and reject underscores, Unicode digits, scientific notation, and malformed precision.
- Resolved F-016: signed Decimal and serialized zero values are rejected consistently, while ordinary zero and valid nonzero values retain exact round trips.

The prototype does not perform external research, model inference, comprehensive private-data filtering, arbitrary execution, or persistent audit logging.

## Verification

| Area | Current status |
|---|---|
| Application setup/run instructions | `python -m shadowpac` from the repository root; standard library only. Python 3.10+ is the declared target; tested on 3.12 and 3.14, not 3.10 or 3.11. |
| Automated tests | `python -m unittest discover -s tests -v`: 128 tests passed on Python 3.14.3 (0.89 s) and Python 3.12.6 (1.67 s), 2026-11-29. Python 3.10/3.11 are not revalidated. |
| Security acceptance checks | Aegis SP-004B-R1 acceptance scenarios are covered by the unit suite; broader network, authentication, execution, and OS-isolation checks remain unimplemented. |
| Upstream components | Candidate list only; none recorded as adopted or verified. |
| Architecture and technology selections | Several choices remain proposed; see `DECISIONS.md`. |

## Outstanding work

1. Verify Python 3.10 and 3.11 compatibility or revise the declared minimum based on an explicit support decision.
2. Define evidence-based success measures before evaluating personal benefit.
3. Define host, authentication, storage, and provider assumptions before adding persistent or networked capabilities.
4. Decide whether local model inference is necessary; estimate hardware and compute costs before selecting a model.
5. Independently review and validate the egress policy before enabling any external research or inference.
6. Evaluate upstream candidates only when an approved need exists, then record verified provenance in `UPSTREAM.md`.

## Updating this page

For each significant capability, record its implementation state, evidence or test command and result, known limitations, and related decision or security requirement. Date status updates. Clearly separate not started, in progress, implemented, and verified.
