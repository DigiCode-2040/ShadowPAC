# ShadowPAC

**Personal Assistant Council** — pronounced “Shadow Pack”

> Many minds. One purpose. Your authority.

## Project status

ShadowPAC is an early-stage project with a small, runnable offline prototype. The broader architecture, technology choices, budgets, and security acceptance checks described below remain proposals or unverified requirements.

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

## Current prototype

The prototype is a dependency-free Python CLI that validates a public research topic, creates a proposal using clearly labeled synthetic fixtures, and asks before saving. It makes no network requests, uses no model, and does not execute tools. The mock output is a workflow demonstration—not research, evidence, or a recommendation.

### Run

Requires Python 3.10 or later. From the repository root:

```powershell
python -m shadowpac
```

Enter a non-sensitive, public-facing topic. Review the generated report, then enter an existing destination directory and type `SAVE` to create the exact displayed Markdown file. Leave the path blank or decline to save to produce no proposal file. Existing files are never overwritten, and the destination directory is not created automatically.

Run the test suite with:

```powershell
python -m unittest discover -s tests -v
```

The prototype does not provide external research, AI inference, private-data filtering, encrypted storage, or a secure execution broker. Do not enter sensitive information.

## Security and privacy direction

The intended design calls for default-deny outbound access, approved structured fields for external requests, and private context retrieved only when needed. External content and model output are untrusted. Execution permissions must be enforced by application controls; consequential actions require explicit human approval. Changed or expired approvals must not authorize an action. External research and inference are not inherently anonymous.

Keep credentials, personal data, databases, and logs out of the source repository. Use synthetic data for development and testing. Do not automatically install recommendations or upgrades.

## Proposed first proof of concept

The reference proposes a small Python/FastAPI application with a lightweight web interface, local model support, structured tickets, deterministic egress controls, persistent audit state, and mockable external research. The current CLI is intentionally smaller; the remaining components and exact libraries are not approved or implemented.

The first mission would research public open-source improvements, validate public evidence, prepare a proposal, and ask for human approval before saving it. It should work offline with mock workers first. Installation or arbitrary tool execution is out of scope for that first mission.

## Planned acceptance checks

The initial test plan includes offline operation with mock workers; blocking private context and synthetic identifiers from egress; resisting prompt injection; denying unauthorized execution; invalidating changed, expired, or reused approvals; safely handling provider failures; enforcing resource limits; detecting audit tampering under a documented threat model; safe state resumption; and ensuring recommendations cannot self-install.

The application-level security acceptance checks have **not yet been executed**. The current unit tests cover topic validation, synthetic-output labeling, explicit save approval, and refusing to overwrite files.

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
