# Roadmap

This is a prioritized, proposed backlog based on the project reference. Priorities and sequencing are planning guidance, not authorization to make significant architectural changes. Confirm technical choices through `DECISIONS.md` before committing to them.

## Current phase: offline mock-first prototype

| Priority | Work item | Completion evidence | Status |
|---|---|---|---|
| P0 | Establish the initial documentation set and distinguish decisions, proposals, security, upstream research, and status. | The README links to the reference, instructions, and the five focused project records. | Complete |
| P0 | Approve a bounded v0.1 scope and record material technology and architecture decisions. | `DECISIONS.md` records the approved offline CLI scope and its limits. | Complete |
| P1 | Implement the offline mock-first workflow with explicit save approval. | Unit tests cover validation, synthetic labeling, decline behavior, and no-overwrite saving. | Complete |
| P1 | Verify the declared Python support range and document tested versions. | Current testing targets Python 3.12+; older runtime verification is deferred. | Deferred |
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
| SP-004 | Aegis egress policy and inspection. | Accepted (offline scope) |
| SP-004A | Deterministic Aegis egress policy and payload builder. | Accepted |
| SP-004B | Supplemental content inspection and disclosure metadata. | Accepted |
| SP-005 | Provider adapter interface. | Accepted (offline scope) |
| SP-006 | Comptroller resource controls. | Accepted (offline scope) |
| SP-007 | First live model integration. | Offline vertical slice implemented; live integration blocked |
| SP-007A | Provider research, local entitlement and isolation checks. | Research and CLI capability checks complete; live readiness pending |
| SP-007B | Grok Build candidate adapter and bounded CLI transport. | B1 and B2A accepted; Windows tree diagnostic pending host QA |
| SP-007B1 | Inert invocation plans, fixture transport and normalized synthetic responses. | Accepted (owner-supplied Grok QA at 3dd3003) |
| SP-007B2 | Real local synthetic-process harness, bounded capture, process-tree termination and Windows isolation verification; no live providers. | Partial |
| SP-007B2A | Fixed synthetic direct-child harness, bounded capture and deadline. | Accepted (owner-supplied Grok Windows QA) |
| SP-007B2B | Process-tree teardown and native Windows containment. | Fixed Job Object diagnostic implemented; Windows QA, filesystem/network isolation and live authorization pending |
| SP-007C | Copilot fallback adapter and governed routing. | Synthetic adapter and one-hop fallback implemented; QA pending |
| SP-007D | Codex strategic adapter. | Synthetic strategic/validation adapter implemented; QA pending |
| SP-007E | Separately authorized synthetic live validation and comparative measurements. | Blocked: no live transport or authority; account, isolation and billing gates outstanding |
| SP-008 | Project lifecycle engine. | Offline single-writer lifecycle implemented; QA pending |
| SP-009 | Royal Seal approval engine. | Offline exact plan decisions and separate local Markdown export approval implemented; QA pending |
| SP-010 | Local command center. | Offline status-first terminal vertical slice implemented; QA pending; graphical UI deferred |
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

## Consolidated SP-007–010 review gate

The owner requested a combined delivery with independent review at the end. The synthetic-only vertical slice is implemented as described in `REVIEW_SP007_SP010.md`. Accept each milestone only within its verified scope. SP-007 overall cannot be accepted as a live integration until native process-tree tests, independent filesystem/network containment, supported authenticated provider protocol, entitlement and no-overage checks, a trusted execution gate, and separate owner authorization are satisfied. Do not treat B2B's fixed cooperative diagnostic as a provider executor. SP-011 onward is not implemented by this delivery.

## Residual findings backlog

- F-006: Compatibility with older supported Python versions, including Python 3.10 and 3.11, remains deferred.
- F-025: Residual Archive regression coverage remains open for independent review.
- F-030: Equivalent duplicate foreign-key definitions remain an Archive schema-validation backlog item.

## Acceptance and prioritization

Use the acceptance checks in `ShadowPAC_Project_Reference.md` and the security requirements in `SECURITY.md` to define tests before implementing security-sensitive behavior. The listed checks are planned and have not yet been executed.

For the current CLI, assess only workflow properties it can demonstrate: valid topic handling, clearly labeled synthetic output, explicit approval of the shown content and path, and no file creation when saving is declined. This prototype cannot establish research quality or personal benefit.

Before claiming personal benefit from a later research-capable prototype, define a lightweight baseline and compare representative tasks, including time spent reviewing/correcting results and operating or maintaining the system. Keep the reference's numeric goals provisional until measured; do not collect sensitive personal data without explicit consent and a defined purpose.

Prioritize demonstrable personal benefit, privacy, safety, simplicity, reversibility, and total cost. Reassess, defer, or remove work that does not justify its future maintenance burden. Do not claim roadmap work is complete without repository evidence.
