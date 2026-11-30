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
| D-007 | 2026-11-27 | Use Python's standard-library `sqlite3` module as the initial local Archive persistence technology. | No additional Python dependencies, a single local prototype database, transactional persistence, uniqueness, and relationship integrity. Alternatives considered: JSON files, external relational database services, and vector databases. SQLite does not provide automatic encryption; local host and filesystem security remain important. This does not authorize remote database access or storage of sensitive personal information. More advanced persistence requires demonstrated need and separate evaluation. The original D-006 offline CLI scope remains unchanged. |
| ADR-P01 | 2026-11-27 | Use a federated advisory Council. | Approved architecture only. External premium AI models may participate in advisory Council roles, but governance, private context, policy enforcement, and final authority remain local. External requests must pass through Aegis, and external advisors receive no implicit execution permissions. Runtime participation is not implemented. |
| ADR-P02 | 2026-11-27 | Use standardized provider interfaces for official APIs and documented CLI integrations. | Approved architecture only. Unsupported consumer-interface scraping is prohibited. Provider selection, subscription entitlements, provider dependencies, security, and total cost require independent evaluation before integration or adoption. |
| ADR-P03 | 2026-11-27 | Use one persistent workflow architecture across one-time tasks, finite projects, and recurring initiatives. | Approved architecture only. The lifecycle must support objectives, constraints, delegated work, evidence, proposals, decisions, monitoring, and outcomes. The lifecycle engine is not implemented. |
| ADR-P04 | 2026-11-27 | Use standardized Royal Seal decision cards for consequential approvals. | Approved architecture only. Cards must contain concise recommendations, costs, risks, supporting evidence, and approval actions. Approval of a plan does not itself authorize execution, financial transactions, or sensitive information disclosure. Consequential actions require separate, explicitly scoped authorization. |
| ADR-P05 | 2026-11-27 | Make continuous architectural improvement Vanguard's first operational initiative. | Approved architecture only. Vanguard evaluates the existing architecture, researches external technologies, and proposes evidence-based improvements. Vanguard is not yet an operational component. |
| ADR-P06 | 2026-11-27 | Permit governed self-evolution only for explicitly approved improvements in isolated development environments. | Approved governance constraint. Independent validation and separate human authorization are required before merging. ShadowPAC may not self-authorize permission escalation, policy modification, oversight removal, or merge changes. No self-evolution implementation exists. |
| ADR-P07 | 2026-11-27 | Allocate intelligence adaptively. | Approved architecture principle only. Prefer deterministic code when sufficient, then local or inexpensive models; reserve advanced reasoning and independent Council review for complexity, risk, or expected value that justify it. |
| ADR-P08 | 2026-11-27 | Use attention-aware project and initiative monitoring. | Approved architecture principle only. Periodically reassess projects and initiatives, present consolidated recommendations, and escalate material changes rather than repeatedly notifying the user about unchanged findings. Monitoring is not implemented. |

## Approved operating preferences — SP-007A (2026-11-29)

The owner confirmed the following preferences in the SP-007A conversation: native Windows; ChatGPT Plus for strategic reasoning, architecture, advice and independent QA; GrokBot for operational work; Copilot Free as operational fallback; zero additional AI spending; automatic fallback only when policy, privacy and resource checks pass. These are routing and spending preferences under ADR-P07, not authorization for live execution, disclosure, purchases or unrestricted filesystem access. Provider CLI choices remain provisional until account eligibility and security controls are verified. D-006 remains the runtime boundary until separately authorized live validation.

## Implementation choices for consolidated SP-007–010 (pending independent QA)

The owner's 2026-11-29 request authorizes development through SP-010 with one review at the end, not new live execution, spending, or disclosure authority. Within existing D-006/D-007 and ADR-P01–P08, the implementation uses a fixed synthetic Windows Job Object diagnostic (not a complete sandbox), a provider-neutral fixture router with one eligible operational fallback, the existing Archive schema v3, session-local exact-action approvals for plan records and exclusive Markdown save, and a terminal-first command center. These bounded choices avoid additional dependencies, migration, and a loopback server. Alternatives deferred: general subprocess runner, full Windows sandbox/VM or isolated account, browser GUI and service, persistent execution authorization and treasury. The benefits are an offline testable vertical slice and low maintenance; the tradeoffs are unverified Windows native code, no external execution, no multi-writer or persistent approval guarantees, and a terminal-only interface. Rollback is source reversion; the Archive schema is unchanged (back up data before changes). Live-provider enablement, host isolation approach, actual provider entitlements and graphical UI remain separately governed decisions. See `REVIEW_SP007_SP010.md`.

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
