# Roadmap

This is a prioritized, proposed backlog based on the project reference. Priorities and sequencing are planning guidance, not authorization to make significant architectural changes. Confirm technical choices through `DECISIONS.md` before committing to them.

## Current phase: offline mock-first prototype

| Priority | Work item | Completion evidence | Status |
|---|---|---|---|
| P0 | Establish the initial documentation set and distinguish decisions, proposals, security, upstream research, and status. | The README links to the reference, instructions, and the five focused project records. | Complete |
| P0 | Approve a bounded v0.1 scope and record material technology and architecture decisions. | `DECISIONS.md` records the approved offline CLI scope and its limits. | Complete |
| P1 | Implement the offline mock-first workflow with explicit save approval. | Unit tests cover validation, synthetic labeling, decline behavior, and no-overwrite saving. | Complete |
| P1 | Verify the declared Python support range and document tested versions. | Test results cover the stated minimum version or the documented minimum is adjusted to verified evidence. | In progress |
| P1 | Define evidence-based success measures before evaluating personal benefit. | Record a baseline and a low-cost comparison method that includes review/correction time and maintenance. | Not started |

## Proposed delivery sequence

The following work-package sequence implements the 2026-11-27 approved architecture. It is a planned sequence, not evidence of implementation.

| Package | Work package | Status |
|---|---|---|
| SP-001 | Architectural baseline update. | Complete |
| SP-002 | Universal data contracts. | Accepted |
| SP-002A | Core objective model. | Accepted |
| SP-002B | Delegated tickets, evidence, and provenance. | Accepted |
| SP-002C | Proposals, decisions, and outcomes. | Accepted |
| SP-003 | Persistent Archive. | Accepted |
| SP-003A | SQLite foundation and Objective storage. | Accepted |
| SP-003B | Delegated ticket, evidence, and provenance persistence. | Accepted |
| SP-003C | Proposal, decision, and outcome persistence. | Accepted |
| SP-003D | Archive integrity, history, recovery, and lifecycle validation. | Accepted |
| SP-004 | Aegis egress policy and inspection. | Implemented, pending independent acceptance |
| SP-004A | Deterministic Aegis egress policy and payload builder. | Implemented, pending independent acceptance |
| SP-004B | Supplemental content inspection and disclosure metadata. | Implemented, pending independent acceptance |
| SP-005 | Provider adapter interface. | Planned |
| SP-006 | Comptroller resource controls. | Planned |
| SP-007 | First live model integration. | Planned |
| SP-008 | Project lifecycle engine. | Planned |
| SP-009 | Royal Seal approval engine. | Planned |
| SP-010 | Local command center. | Planned |
| SP-011 | Scheduling and monitoring. | Planned |
| SP-012 | Operational Vanguard. | Planned |
| SP-013 | Governed self-evolution. | Planned |
| SP-014 | Personal project validation. | Planned |

1. **Offline, mock-first Vanguard workflow.** Implemented as a small CLI vertical slice. It accepts a local topic, creates a validated ticket, processes synthetic fixtures, produces a local proposal, and requires approval before writing a new Markdown file. It does not retrieve public evidence or record an audit trail.
2. **Sovereign core.** Add only the local policy, task state/history, planning, and review interface required by the approved v0.1 scope. Begin with the simplest testable orchestration and one local model if approved.
3. **Federated intelligence.** Add optional external research or inference through structured tickets, default-deny egress controls, provider routing, and explicit resource budgets.
4. **Controlled execution.** Add a restricted permission broker, exact-action approvals, audit, scheduling, and tested rollback only after the security requirements and threat model are validated.
5. **Adaptive personal intelligence.** Consider persistent objectives, outcome tracking, and proactive opportunities based on demonstrated benefit and acceptable resource cost.
6. **Optional voice.** Consider local speech recognition, synthesis, and wake-word support after the core is useful and privacy/security behavior is tested.

## Residual findings backlog

- F-006: Broader private-data filtering and disclosure accountability remain deferred; SP-004B provides only supplemental pattern checks and nonpersistent decision metadata.
- Residual F-025: Independent review may identify remaining archive regression gaps not covered by the current local suite.
- F-030: OS-level isolation and a complete network security boundary remain deferred to future controlled-execution work.

## Acceptance and prioritization

Use the acceptance checks in `ShadowPAC_Project_Reference.md` and the security requirements in `SECURITY.md` to define tests before implementing security-sensitive behavior. The listed checks are planned and have not yet been executed.

For the current CLI, assess only workflow properties it can demonstrate: valid topic handling, clearly labeled synthetic output, explicit approval of the shown content and path, and no file creation when saving is declined. This prototype cannot establish research quality or personal benefit.

Before claiming personal benefit from a later research-capable prototype, define a lightweight baseline and compare representative tasks, including time spent reviewing/correcting results and operating or maintaining the system. Keep the reference's numeric goals provisional until measured; do not collect sensitive personal data without explicit consent and a defined purpose.

Prioritize demonstrable personal benefit, privacy, safety, simplicity, reversibility, and total cost. Reassess, defer, or remove work that does not justify its future maintenance burden. Do not claim roadmap work is complete without repository evidence.
