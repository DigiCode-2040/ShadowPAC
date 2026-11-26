# Upstream Components and Provenance

## Policy

This is a research register, not an endorsement or approval list. The project reference identifies candidates from earlier discussions, but their source paths, licenses, revisions, dependencies, security, and maintenance status have not been independently verified here. No candidate below is recorded as adopted.

The current offline CLI uses only the Python standard library and does not depend on or incorporate any listed candidate.

Before reusing code or depending on a component, record the upstream URL, exact repository and pinned commit/release, license and attribution obligations, relevant files, dependencies, maintenance/security review, changes made, tests performed, and approval status. Prefer established libraries or carefully adapted patterns over adopting an entire application by default.

## Candidate register

| Candidate | Potential pattern from the project reference | Provenance / evaluation status |
|---|---|---|
| [personal-ai](https://github.com/lucianhanga/personal-ai) | Local planner/researcher/critic; structured contracts; disclosure approval | Candidate only; verify source, license, revision, dependencies, maintenance, and security. |
| [nomad](https://github.com/IT-Nomad-Lab/nomad) | Mission state machine, provider routing, approvals | Candidate only; verification pending. |
| [openmuse](https://github.com/tahodev/openmuse) | Exact-action approvals and audit patterns | Candidate only; verification pending. |
| [Thoth](https://github.com/tokwalabs/Thoth) | Local voice, conversation state, knowledge management | Candidate only; verification pending. |
| [OwnPilot](https://github.com/ownpilot/OwnPilot) | Delegation, routing, voice | Candidate only; verification pending. |
| [localcrew](https://github.com/benmcnulty/localcrew) | Local distributed inference | Candidate only; verification pending. |
| [super-agent](https://github.com/jgardet/super-agent) | Governed agent teams and memory | Candidate only; verification pending. |
| [NoemaForge](https://github.com/Sinev-Maksim/NoemaForge) | Governance and reversible actions | Candidate only; verification pending. |
| [PersonalClaw](https://github.com/PersonalClaw/PersonalClaw) | Skills and permissions | Candidate only; verification pending. |
| [LangGraph](https://github.com/langchain-ai/langgraph) | Stateful orchestration and interrupts | Candidate only; verification pending. |
| [LiteLLM](https://github.com/BerriAI/litellm) | Model routing | Candidate only; verification pending. |
| [Presidio](https://github.com/microsoft/presidio) | Supplemental PII detection | Candidate only; verification pending. |
| [Renovate](https://github.com/renovatebot/renovate) | Dependency review and updates | Candidate only; verification pending. |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Dependency vulnerability scanning | Candidate only; verification pending. |

Other technologies mentioned for future research include Ollama, CrewAI, n8n, Dify, Open WebUI, OpenClaw, GitHub Search API, Dependabot, Hugging Face, and arXiv. Their inclusion here or in the project reference does not indicate evaluation, approval, or adoption. Recheck current licensing, terms, pricing, retention, and availability at the time of evaluation.

## Evaluation record template

For each evaluated candidate, add:

- Evaluation date and reviewer.
- Upstream URL, repository owner/name, pinned commit or release, and inspected paths.
- License, attribution requirements, dependencies, maintenance, and vulnerability review.
- Proposed use and alternatives, including no adoption.
- Compatibility, security/privacy impact, total cost, and rollback plan.
- Evidence level: documentation reviewed, source inspected, or behavior tested.
- Decision: adopt, adapt, monitor, reject, or defer; link any entry in `DECISIONS.md`.
