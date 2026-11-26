# Project Status

**Last checked:** 2026-11-26  
**Phase:** Documentation / pre-implementation

This page describes the repository state, not the intended future architecture. Update it when implementation or test evidence changes. Do not mark planned work as implemented based on design documents alone.

## Implemented

- Project reference and persistent Copilot development instructions.
- Initial README and focused decision, roadmap, security, upstream, and status documents.

No runnable ShadowPAC application or application-level security controls are currently documented as implemented.

## Verification

| Area | Current status |
|---|---|
| Application setup/run instructions | Not available; no runnable application is documented. |
| Automated test suite | Not available for application behavior. |
| Security acceptance checks | Planned in `ShadowPAC_Project_Reference.md` and `SECURITY.md`; not executed. |
| Upstream components | Candidate list only; none recorded as adopted or verified. |
| Architecture and technology selections | Several choices remain proposed; see `DECISIONS.md`. |

## Outstanding work

1. Confirm and record the bounded v0.1 scope and material architecture choices.
2. Define host, authentication, storage, and provider assumptions in the threat model.
3. Build and test a small offline, mock-first vertical slice before adding external services or privileged execution.
4. Track each implementation and validation result against the approved backlog in `ROADMAP.md`.

## Updating this page

For each significant capability, record its implementation state, evidence or test command and result, known limitations, and related decision or security requirement. Date status updates. Clearly separate not started, in progress, implemented, and verified.
