# ShadowPAC

**Personal Assistant Council** — pronounced “Shadow Pack”

> Many minds. One purpose. Your authority.

## Project status

ShadowPAC is currently a **concept and pre-implementation project**. This repository contains the project reference and development instructions; it does not yet provide a runnable application. The architecture, technology choices, budgets, and acceptance tests described below are plans, not verified or completed functionality.

## Purpose

ShadowPAC aims to amplify human potential through private, collaborative, continuously improving intelligence while preserving autonomy, privacy, and control. It is intended to support a healthier, wealthier, and happier life—not optimize productivity for its own sake.

Its governing principle is: **Intelligence delegated. Authority retained.**

## Principles

- **Human sovereignty:** the human retains final decision authority.
- **Privacy by design:** prefer local processing, compartmentalize private context, and disclose externally only through controlled, approved paths.
- **Governed ambition:** challenge assumptions and explore possibilities without intentional harm, coercion, exploitation, or deception.
- **Evidence and accountability:** distinguish facts, uncertainty, speculation, and tested behavior; measure outcomes rather than activity.
- **Resource stewardship:** account for money, time, attention, compute, maintenance, and opportunity cost.
- **Simplicity and reuse:** prefer subtraction-first design, minimal complexity, and established components where justified.

## Proposed architecture

The target design separates human authority, local reasoning, controlled external work, validation, and execution:

1. **Shadow** — conversational interface, with voice as a possible later capability.
2. **Sovereign kernel** — charter, policy, budget, and task state.
3. **Local Council** — planning and independent review.
4. **Aegis** — structured work tickets and controlled information egress.
5. **Isolated workers** — optional external research, analysis, or drafting using only approved context.
6. **Local validation and synthesis** — checks and combines worker output.
7. **Royal Seal** — human approval of an exact consequential action.
8. **Restricted execution broker and Archive** — controlled execution, decision records, and outcome learning.

These are architectural concepts, not implemented services. The system should delegate intelligence without delegating authority. No model or role may grant itself permissions.

## Security and privacy direction

The intended design calls for default-deny outbound access, approved structured fields for external requests, and private context retrieved only when needed. External content and model output are untrusted. Execution permissions must be enforced by application controls; consequential actions require explicit human approval. Changed or expired approvals must not authorize an action. External research and inference are not inherently anonymous.

Keep credentials, personal data, databases, and logs out of the source repository. Use synthetic data for development and testing. Do not automatically install recommendations or upgrades.

## Proposed first proof of concept

The reference proposes a small Python/FastAPI application with a lightweight web interface, local model support, structured tickets, deterministic egress controls, persistent audit state, and mockable external research. Exact libraries and implementation choices remain open.

The first mission would research public open-source improvements, validate public evidence, prepare a proposal, and ask for human approval before saving it. It should work offline with mock workers first. Installation or arbitrary tool execution is out of scope for that first mission.

There are no setup or run commands yet because the application has not been implemented.

## Planned acceptance checks

The initial test plan includes offline operation with mock workers; blocking private context and synthetic identifiers from egress; resisting prompt injection; denying unauthorized execution; invalidating changed, expired, or reused approvals; safely handling provider failures; enforcing resource limits; detecting audit tampering under a documented threat model; safe state resumption; and ensuring recommendations cannot self-install.

These tests have **not yet been executed**.

## Development guidance

Before contributing, read:

- [ShadowPAC development instructions](.github/copilot-instructions.md)
- [ShadowPAC project reference](ShadowPAC_Project_Reference.md)

Inspect the repository before implementing features. Favor small, testable changes and justified reuse. Verify upstream source, revision, license, dependencies, and security before incorporating code. Distinguish approved decisions from proposals, and do not claim unverified behavior or test results.

## Documentation

| Document | Purpose |
|---|---|
| [Project reference](ShadowPAC_Project_Reference.md) | Master architectural baseline and project context |
| [Development instructions](.github/copilot-instructions.md) | Persistent Copilot development guidance |
| [Decisions](docs/DECISIONS.md) | Established decisions and approval record |
| [Roadmap](docs/ROADMAP.md) | Prioritized proposed development backlog |
| [Security](docs/SECURITY.md) | Threat model, security requirements, and open questions |
| [Upstream components](docs/UPSTREAM.md) | Candidate components, evaluation status, and provenance |
| [Status](docs/STATUS.md) | Implemented functionality and outstanding work |

## Roadmap (proposed)

1. **Sovereign core:** local policy, inference, planning, task history, and review interface.
2. **Federated intelligence:** structured work tickets, egress control, provider routing, and budgets.
3. **Controlled execution:** permission broker, approvals, audit, scheduling, and rollback.
4. **Adaptive personal intelligence:** persistent objectives, outcome tracking, and continuous learning.
5. **Optional voice:** local speech recognition and synthesis, after testing.

The project reference is the source for fuller context, research candidates, governance details, and provisional success measures. Reassess proposals against evidence and actual costs before adopting them.
