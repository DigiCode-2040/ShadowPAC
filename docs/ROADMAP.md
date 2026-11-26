# Roadmap

This is a prioritized, proposed backlog based on the project reference. Priorities and sequencing are planning guidance, not authorization to make significant architectural changes. Confirm technical choices through `DECISIONS.md` before committing to them.

## Current phase: documentation and pre-implementation

| Priority | Work item | Completion evidence | Status |
|---|---|---|---|
| P0 | Establish the initial documentation set and distinguish decisions, proposals, security, upstream research, and status. | The README links to the reference, instructions, and the five focused project records. | Complete |
| P0 | Approve a bounded v0.1 scope and record material technology and architecture decisions. | `DECISIONS.md` contains explicit approvals, alternatives, rationale, and constraints for the first prototype. | Not started |

## Proposed delivery sequence

1. **Offline, mock-first Vanguard workflow.** Build a small vertical slice that accepts a local directive, creates a structured public-research ticket, validates it locally, processes mock public evidence, produces a local synthesis, requests approval before saving a proposal, and records the outcome. No installation or arbitrary tool execution.
2. **Sovereign core.** Add only the local policy, task state/history, planning, and review interface required by the approved v0.1 scope. Begin with the simplest testable orchestration and one local model if approved.
3. **Federated intelligence.** Add optional external research or inference through structured tickets, default-deny egress controls, provider routing, and explicit resource budgets.
4. **Controlled execution.** Add a restricted permission broker, exact-action approvals, audit, scheduling, and tested rollback only after the security requirements and threat model are validated.
5. **Adaptive personal intelligence.** Consider persistent objectives, outcome tracking, and proactive opportunities based on demonstrated benefit and acceptable resource cost.
6. **Optional voice.** Consider local speech recognition, synthesis, and wake-word support after the core is useful and privacy/security behavior is tested.

## Acceptance and prioritization

Use the acceptance checks in `ShadowPAC_Project_Reference.md` and the security requirements in `SECURITY.md` to define tests before implementing security-sensitive behavior. The listed checks are planned and have not yet been executed.

Prioritize demonstrable personal benefit, privacy, safety, simplicity, reversibility, and total cost. Reassess, defer, or remove work that does not justify its future maintenance burden. Do not claim roadmap work is complete without repository evidence.
