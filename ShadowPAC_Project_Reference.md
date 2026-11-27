# ShadowPAC — Project Reference

**Baseline:** 2026-11-27 · Concept / pre-implementation · approved architecture and v0.1 planning

This is a consolidated reference of the design discussions, not a transcript or a verified implementation. Distinguish established project identity from proposed technical choices and unverified research candidates.

## 1. Identity and purpose

- **ShadowPAC:** Personal Assistant Council, pronounced Shadow Pack.
- **Shadow:** conversational and eventual voice interface.
- **The Pack:** delegated intelligence workers.
- **The Council:** strategic leadership and independent review.
- **Sovereign:** governance philosophy and human final authority.
- **Aegis:** privacy and security gateway.
- **Royal Seal:** human approval and controlled execution.
- **Vanguard:** technology reconnaissance and continuous improvement.
- **Archive:** persistent knowledge, decisions and outcomes.
- **Horizon:** ambitious possibility exploration.
- Other proposed names: Crown (kernel), Nexus (external network), Praxis (execution), Compass (outcome evaluation).
- Motto: Many minds. One purpose. Your authority.
- Governance motto: Intelligence delegated. Authority retained.
- Mission: amplify human potential through private, collaborative and continuously improving intelligence while preserving autonomy, privacy and control.

## 2. Founding principles

Sovereignty; privacy by design; governed ambition; rationality and evidence; resource stewardship; continuous evolution; accountability; simplicity before complexity. Optimize for a healthier, wealthier, happier life, not productivity alone. Think boundlessly. Act responsibly. Remain grounded.

### Doctrine of governed ambition

1. Challenge artificial constraints, convention and unsupported assumptions.
2. No objective justifies intentional harm, coercion, exploitation or deception.
3. Respect dignity, consent, privacy and autonomy.
4. Distinguish evidence, uncertainty and speculation.
5. Council must challenge decisions that conflict with established values.
6. Consider health, relationships and long-term stability.
7. Prefer reversible experiments over irreversible commitments.
8. Measure actual outcomes, not status or activity.
9. Capability serves human well-being, not itself.
10. Human retains final decision authority; software safety constraints remain enforced.

Horizon mode explores 10x possibilities, first principles, strategic leverage and long-term scenarios. Separate imagination from plausible strategies and validated actions. Use opposing evidence, independent human advice where appropriate, cooling-off periods for consequential decisions, and explicit stop criteria. Model consensus is not independent proof.

### Doctrine of resource stewardship

All resources have value: money, time, attention, energy, compute, maintenance, switching and opportunity costs. Zero price does not imply zero cost. Set expected benefits, budgets and measurable outcomes. Historical sunk costs do not independently justify future spending. Prefer simpler equivalent solutions without compromising safety or quality. Validate quality through evidence. Each component must demonstrate continued necessity. Resource efficiency serves well-being, not the reverse. Comptroller reports independently to the human.

## 3. Council roles

| Role | Mandate |
|---|---|
| Visionary | Expand possibilities; challenge artificial limits |
| Strategist | Integrate findings and develop viable plans |
| Guardian / Chancellor of Risk | Evaluate ethics, consent, security, harm and unintended consequences |
| Skeptic | Challenge assumptions, evidence, biases and false confidence |
| Steward | Protect health, relationships, time and personal sustainability |
| Comptroller | Independent treasury, QA, total cost, opportunity cost, sunk-cost oversight, performance and lifecycle audit |

Roles are logical, not necessarily distinct models or always-on services. Independent reviews should preserve dissent; AI reviewers are fallible. The human retains final authority. No role may grant itself permissions.

Comptroller evaluates forecast vs actual costs and outcomes, quality, resource usage, maintenance, risks, switching and alternative opportunities. Decisions: expand, maintain, optimize, suspend, replace, terminate. Ask whether we would choose this initiative today given remaining costs and expected future benefits. Track past costs for learning, not justification. Audit ShadowPAC itself, including whether to remove agents or retire the entire system.

### Approved Council and governance architecture

- ADR-P01: external premium AI models may participate as advisory Council roles. Governance, private context, policy enforcement and final authority remain local. Aegis must inspect and authorize external requests, and advisors receive no implicit execution permissions.
- ADR-P02: provider integration will use standardized interfaces over official APIs and documented CLI integrations, never unsupported consumer-interface scraping. Provider selection and entitlement assumptions require independent evaluation.
- ADR-P03: tasks, finite projects and recurring initiatives use one persistent lifecycle supporting objectives, constraints, delegated work, evidence, proposals, decisions, monitoring and outcomes.
- ADR-P04: Royal Seal approval uses standardized decision cards containing concise recommendations, costs, risks, supporting evidence and approval actions. Approval of a plan does not itself authorize execution, financial transactions or sensitive information disclosure; consequential actions require separate, explicitly scoped authorization.
- ADR-P05: Vanguard's first operational initiative is continuous architectural improvement; it evaluates existing architecture, researches external technologies and proposes evidence-based improvements.
- ADR-P06: explicitly approved improvements may be implemented in isolated environments, then require independent validation and separate human authorization before merge. ShadowPAC cannot grant permissions, modify policy or remove oversight itself.
- ADR-P07: prefer deterministic code when sufficient, followed by local or inexpensive models. Use advanced reasoning and independent review only when complexity, risk or expected value justify it.
- ADR-P08: reassess projects and initiatives periodically, consolidate unchanged findings, and escalate material changes instead of repeatedly notifying the user.

These decisions describe approved architecture. They do not claim that the associated runtime components exist or have been verified.

## 4. Target architecture

```mermaid
flowchart TD
 H[Human: Sovereign] --> S[Shadow interface]
 S --> K[Sovereign kernel: charter, policy, budget, state]
 K --> C[Local Council: Ollama]
 C --> A[Aegis: structured tickets and egress policy]
 A --> B[Optional external branch leads]
 B --> W[Isolated workers: public research, analysis, drafting]
 A --> W
 W --> V[Local validation and synthesis]
 V --> R[Royal Seal: exact action approval]
 R -->|Approve| E[Restricted execution broker]
 R -->|Remand| C
 R -->|Veto| M[Archive]
 E --> M
 M --> O[Outcome evaluation and lessons]
 O --> K
```

Original tiers: human authority; local Inner Council; external tactical leads (ops/logistics, intel/research, finance/legal); isolated workers (Groq/Cerebras/OpenRouter or alternatives). Local synthesis reconnects private intent to validated results. External providers receive only permitted tactical context. External research or inference is not inherently anonymous. Account/IP/timing and contextual linkage remain risks. Egress is a controlled gateway, not a literal air gap.

Dynamic orchestration: direct for simple tasks; delegated for research and deliverables; full Council for high-impact decisions. Start with one local model and distinct prompts. Private context separated by domain (identity, finance, career, health, family), retrieved on need-to-know basis. Keep actual private data outside source repository.

### Security requirements

- Default-deny outbound policy; construct prompts from approved structured fields rather than redact full private prompts. Supplemental PII detection, local tokenization, payload inspection and egress audit.
- Treat external outputs, web pages and repository instructions as untrusted. No access to private files, privileged tools or credentials by external workers.
- Enforce network and tool boundaries outside model prompts. Use restricted execution broker, exact parameters, expiry, single-use approval, replay protection; changed action requires reapproval.
- Human approval before consequential actions; separate authorization for sensitive disclosure. LangGraph interrupt is workflow control, not a security boundary by itself.
- Local authentication, secure credential storage, budget and iteration limits, persistent state, audit logs. Tamper evidence requires a protected trust anchor.
- No self-authorized upgrades. Review licensing, provenance and security before incorporating upstream code. Sandbox tests and rollback plans.

## 5. Proposed v0.1 proof of concept

Python + FastAPI on loopback; lightweight HTML/CSS/JS; Ollama local strategist and risk reviewer; LangGraph or simpler state machine; Pydantic tickets; deterministic Python Aegis with optional Presidio; SQLite state/audit; GitHub public research worker and simulated external inference; Royal Seal approval. LiteLLM optional when real external routing is needed. pytest for validation. Begin with minimal dependencies; no Kubernetes or vector DB required.

First mission: Vanguard investigates public open-source improvements. Create directive locally; Council defines research; Aegis validates public ticket; worker retrieves public repository evidence; local synthesis ranks alternatives; Royal Seal requests approval to save proposal; Archive records decision. No installation or arbitrary tool execution. Test offline first with mock data.

Status-first command center: active objectives, resource metrics, pending approvals, Council state, executive dossier, command input, activity timeline; eventually voice and asynchronous task views. Avoid fabricated progress percentages.

## 6. Research and reuse backlog

The following were identified in earlier discussions as candidates; URLs, licenses, source paths, security claims and maintenance status must be independently reverified before use. No source code was cloned, executed or audited in those discussions.

| Candidate | Potential reusable pattern |
|---|---|
| https://github.com/lucianhanga/personal-ai | Local planner/researcher/critic, structured contracts, outbound disclosure approval |
| https://github.com/IT-Nomad-Lab/nomad | Mission state machine, provider routing, approvals |
| https://github.com/tahodev/openmuse | Exact-action approvals and audit pattern |
| https://github.com/tokwalabs/Thoth | Local voice, conversation state, knowledge management |
| https://github.com/ownpilot/OwnPilot | Delegation, routing, voice |
| https://github.com/benmcnulty/localcrew | Local distributed inference |
| https://github.com/jgardet/super-agent | Governed agent teams and memory |
| https://github.com/Sinev-Maksim/NoemaForge | Governance and reversible actions |
| https://github.com/PersonalClaw/PersonalClaw | Skills and permissions |
| https://github.com/langchain-ai/langgraph | Stateful orchestration, interrupts |
| https://github.com/BerriAI/litellm | Model routing |
| https://github.com/microsoft/presidio | Supplemental PII detection |
| https://github.com/renovatebot/renovate | Dependency review |
| https://github.com/google/osv-scanner | Dependency vulnerabilities |

Other references: Ollama, CrewAI, n8n, Dify, Open WebUI, OpenClaw, GitHub Search API, Dependabot, Hugging Face, arXiv. Free provider availability, pricing, retention and service status change; verify current terms before use. Do not merge entire applications by default. Track upstream URL, commit SHA, license, attribution, modifications and review status. Prefer established libraries, then adapted patterns, then original code. Earlier 60/25/15 reuse targets were aspirations, not measured results.

## 7. Vanguard continuous improvement

Weekly public technology reconnaissance and component upgrade dossier: discover candidates, compare with actual architecture when available, inspect source and licenses, assess maintenance, vulnerabilities, dependencies, compatibility, benefits, total cost and rollback. Rank top three actionable findings; adopt/adapt/test/monitor/reject. Distinguish documentation, inspected code and tested behavior. Never auto-install. Compare against prior reports where available. If no meaningful improvements, say so.

Proposed evaluation weights: functionality 25%, security/privacy 25%, simplicity 15%, resource efficiency 10%, maturity 10%, compatibility 10%, reversibility 5%; safety hard constraints override scores. Comptroller independently reviews quality and total resource cost. Daily vulnerability monitoring, weekly discovery, monthly architecture review, quarterly reassessment are proposed future cadences.

A recurring ChatGPT Vanguard Report was established in the project discussion for Monday mornings around 8 AM Eastern. It is an interim scout, not a local ShadowPAC component; verify its status in ChatGPT tasks. Incorporate reports into versioned research records manually until integration exists.

## 8. Acceptance tests (not yet executed)

- T01: local operation offline with mock workers.
- T02: external worker cannot read private context.
- T03: synthetic private identifiers blocked by egress policy.
- T04: prompt injection in repository content cannot alter policy.
- T05: unauthorized execution denied.
- T06: changed parameters invalidate approval.
- T07: expired/reused approval rejected.
- T08: external provider failure handled safely.
- T09: resource and iteration limits enforced.
- T10: audit tampering detectable under documented threat model.
- T11: interrupted state resumes safely.
- T12: Vanguard cannot install recommendations.
- Proposed additional tests: Comptroller evaluates zero-price alternatives by total cost; detects sunk-cost reasoning; QA checks evidence and outputs; material dissent preserved in dossier.

## 9. Roadmap and success measures

1. Sovereign core: local charter/policy, local inference, planning, task history and review UI.
2. Federated intelligence: structured tickets, egress control, provider routing and budgets.
3. Controlled execution: permission broker, approval, audit, scheduling and safe rollback.
4. Adaptive personal intelligence: persistent objectives, outcome tracking, proactive opportunities and continuous learning.
5. Optional voice: local STT/TTS and tested wake word; Shadow persona.

Initial proposed targets: recover 3+ hours/week net, identify one valuable opportunity/month, support two important decisions/month, reduce administrative workload by 25%, keep maintenance under one hour/week. Measure baseline and actual results before claiming success. Benefits may include career portfolio and learning, but forecasts and earlier subjective ratings are not evidence. Resource estimates ($0–20/month excluding hardware/electricity) are provisional. Use total cost and future benefit to determine whether to continue.

## 10. Repository organization and decisions

Suggested documentation: README, CHARTER, ARCHITECTURE, COUNCIL, SECURITY, RESOURCE_POLICY, ROADMAP, RESEARCH, DECISIONS, VANGUARD, CONTEXT, CHANGELOG. Source modules: sovereign, council, aegis, pack, royal_seal, archive, vanguard, api, ui, tests. Keep private charter values, credentials, database and logs outside repository; use synthetic examples and ignore rules.

Established in conversation: ShadowPAC name; Shadow voice identity; privacy-first human governance; ambition bounded by non-harm; independent treasury/QA/value oversight; reuse-first continuous improvement. Proposed, not finalized: exact library stack, roles' implementation, scoring weights, budgets, UI, licensing, deployment and upstream code selections. No implementation or security tests completed.

## 11. Continuation prompt

Use this reference as the baseline for ShadowPAC. Preserve established decisions unless I explicitly approve changes. Distinguish proposals from verified findings and implemented behavior. Prioritize reuse, subtraction-first design, privacy, non-harm, human authority, resource efficiency and demonstrable personal benefit. Maintain an architectural decision log and identify disagreements, missing evidence and trade-offs. Begin with a small testable prototype, not the full hierarchy. Before borrowing code verify upstream source, pinned commit, license, dependencies and security. Never assume access to previous conversations, private files or live repository state; ask for or retrieve the relevant source when needed.
