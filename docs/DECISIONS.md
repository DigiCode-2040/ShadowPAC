# Architectural Decisions

This file records decisions that govern ShadowPAC's architecture. It distinguishes the established project baseline from proposals that still need explicit human approval. A statement in a proposal or research backlog is not, by itself, an approved decision.

## Established baseline

The project reference says the following were established in prior project discussions. The reference does not record individual approval dates or decision identifiers; this register preserves that limitation rather than inventing formal approval metadata.

| ID | Decision | Rationale / constraints | Record |
|---|---|---|---|
| D-001 | The project is ShadowPAC (Personal Assistant Council), with Shadow as its conversational identity. | Preserve the project identity; voice is a possible future interface, not a current capability. | Established in project discussions; summarized in `ShadowPAC_Project_Reference.md`. |
| D-002 | Human authority is retained; intelligence may be delegated, but final decision authority is not. | No model or role may grant itself permissions; consequential actions require human authorization. | Established in project discussions; summarized in the project reference. |
| D-003 | Privacy-first governance and respect for non-harm, dignity, consent, and autonomy are foundational. | Capability must serve human well-being; no objective justifies intentional harm, coercion, exploitation, or deception. | Established in project discussions; summarized in the project reference. |
| D-004 | Resource, quality, and value oversight must be independent and account for total cost. | Include time, maintenance, opportunity costs, and measurable outcomes; sunk costs do not justify future spending. | Established in project discussions; summarized in the project reference. |
| D-005 | Continuous improvement should favor justified reuse and subtraction-first design. | Verify provenance and suitability; do not adopt components or complexity without a demonstrated benefit. | Established in project discussions; summarized in the project reference. |

These are baseline statements, not evidence that corresponding application controls have been implemented.

## Explicitly approved decisions

| ID | Date | Decision | Scope |
|---|---|---|---|
| D-006 | 2026-11-26 | Build the first prototype as a single-process, standard-library Python CLI using synthetic fixtures only. | Offline workflow; no model inference, network access, external workers, or arbitrary execution. A report is written only after explicit confirmation of its displayed content and destination; create new Markdown files exclusively and never overwrite. |

## Proposed, not yet decided

The project reference identifies the following as proposals or provisional choices. Do not treat them as binding until the human explicitly approves them and they are recorded here:

- The framework, libraries, model providers, and deployment approach beyond the approved offline CLI.
- The implementation of Council roles and whether any role uses a distinct model or service.
- Budgets, evaluation weights, user interface, licensing choices, and upstream component selections.
- The final architecture, service boundaries, and delivery schedule.

## Recording a decision

For each new decision, record:

- ID and concise title.
- Status: proposed, approved, superseded, or rejected.
- Date and approving authority.
- Context/problem, decision, alternatives considered, and rationale.
- Security/privacy effects, resource and maintenance impact, and consequences.
- Related decisions, implementation state, and review date where appropriate.

Only mark a decision approved after explicit human approval. Update or supersede an earlier entry rather than silently rewriting its history.
