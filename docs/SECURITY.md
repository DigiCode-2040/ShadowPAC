# Security

## Status and scope

This document records the intended threat model and security requirements for ShadowPAC. It is a design baseline, not a security certification. The current CLI has a deliberately narrow offline boundary; broader controls and acceptance tests below must be implemented and verified before being claimed as effective.

The initial scope is a local-first assistant that may retrieve public information through isolated workers and may later perform explicitly approved actions. Exact deployment, host trust, and provider choices remain undecided.

## Current prototype boundary

The current CLI uses only built-in synthetic fixtures. It has no network, model, external worker, or tool-execution integration. The topic is included in the generated report and displayed in the terminal before the save decision; approval gates writing the report to a file, not displaying it. Do not enter sensitive information. Saving requires explicit confirmation of the displayed report and destination path, creates a new file only, refuses existing files, and does not create destination directories.

This is not a private-data filtering or encrypted-storage system. The CLI cannot determine whether a topic contains sensitive information. Choose a destination with appropriate local access controls. No broader egress, isolation, authentication, or tamper-evident audit guarantee is implemented.

## SP-004A/B deterministic egress boundary

The implemented Aegis evaluator is an offline, default-deny policy check. It permits fields only for explicitly configured destination/task pairs and PUBLIC classifications. Untrusted requests select field names only; outbound values come from a separate trusted local disclosure context. The evaluator constructs a fresh payload and never transmits it.

Each trusted context entry is an immutable `ClassifiedDisclosureValue`. Both the policy field and its context value must be explicitly classified PUBLIC; omitted value classification becomes UNKNOWN and is denied. Classification is supplied by local context, not authenticated provenance.

The payload limit measures the complete canonical JSON object as UTF-8 bytes: sorted field names, no insignificant whitespace, `ensure_ascii=False`, and no byte-order mark. JSON escaping for quotes, backslashes, and required control characters is included; other Unicode is encoded directly as UTF-8. Consumers must use this same serialization when materializing the payload.

Supplemental inspection uses normalized text matching for locally configured prohibited identifiers and conservative patterns for email addresses, payment-card candidates, and common credential/token forms. It scans selected values individually and their concatenation in normalized field-name order, allowing a configured identifier split across fields to be detected. This can cause boundary false positives and cannot detect every split, encoding, or obfuscation. Malformed Unicode, control/format characters, unsupported values, and payloads exceeding the configured size are denied. Any inspection or policy failure denies the entire request. Disclosure decision metadata is immutable and nonpersistent; it contains destinations, task, policy revision, reason codes, and approved field names, but no payload values or rejected content.

Pattern matching cannot guarantee anonymity, detect every sensitive value, or establish that a value is public or authentic. It is not comprehensive PII protection or a substitute for provenance. Classification metadata does not authenticate its source. This boundary does not authenticate callers, isolate processes or the operating system, or constitute a complete network security boundary. It does not authorize disclosure, spending, execution, or financial transactions.

## SP-005/006 offline advisory and resource boundary

`ProviderBroker` is configured by trusted local code with an Aegis policy, explicit synthetic adapter registry and mandatory `Comptroller`. Its request selects a destination, task and fields; trusted classified context is supplied separately. It evaluates Aegis internally, binds the result to the request, and passes only canonical approved JSON bytes to the selected adapter. No caller-provided evaluation result authorizes dispatch. Unknown routes, failed inspection, missing resource allowance or exhausted budgets prevent dispatch. Exceptions and malformed responses return fixed failure codes, not exception text. The broker itself performs no retries or fallback. The separate SP-007 router may request one additional independently evaluated synthetic operational route on narrowly typed availability failures. Responses are synthetic and untrusted, not actions or permissions.

The Comptroller uses one explicitly configured, in-memory session budget and per-provider call ceilings; there are no implicit budgets or reset methods. One call may be in flight. Before dispatch it charges an attempt and exact outbound bytes, and reserves response-text bytes, input/output tokens and a single-currency cost ceiling. Known reported values reconcile reservations; unknown, malformed or failed usage retains the corresponding reservation. Reported overruns, currency mismatches or accounting failures suppress the result and halt the session. Snapshots distinguish charged amounts, reported totals, unknown counts and measured elapsed adapter handling time. Cost units are exact integer multiples of 10^-8 currency units. No currency conversion or financial transaction occurs.

These are trusted-process controls, not a sandbox. A caller with arbitrary Python execution can bypass or replace the broker, resource gate, or adapter; do not give untrusted workers that capability. No live transport exists. SP-007B1 adds only a synthetic fixture replay transport. A configured ceiling is not proof of actual provider cost or usage, and response size and elapsed time are checked after return; synchronous local adapters cannot be forcibly interrupted by this gate. This is not a hard timeout or memory limit. Usage is adapter-reported and unverified; the gate does not persist across restarts or independently measure total economic cost. Before live integration, evaluate and enforce provider-specific request/output bounds, timeouts, pricing, billing and rate limits, transport isolation and secure credential handling. No live provider is authorized by this implementation.

## SP-007B1 inert CLI boundary

The Grok fixture adapter prepares a fixed argument tuple from installed-version help and retains canonical approved payload bytes separately; it does not execute the tuple, resolve an executable, materialize a prompt file or read any real CLI output. Arguments are proposed and are not a complete security policy. `FixtureCliTransport` accepts only trusted local synthetic captures, validates reported termination, simulated elapsed time, exit code and combined stdout/stderr length before returning stdout. Its checks are post-capture and do not provide streaming memory limits, wall-clock timeouts, process-tree termination or any operating-system sandbox. Capture fields are synthetic, not authenticated evidence. The strict normalized JSON response envelope is not an observed Grok protocol. Unknown cost remains unknown. No live response or live provider can be registered through the existing synthetic-only contracts. Normal broker Aegis and Comptroller controls still apply; direct local adapter calls are not an authorization boundary. Payload and raw capture fields are omitted from default representations; do not log raw objects, use real secrets in fixtures or interpret output as authority.

Live launch must remain disabled until an independently reviewed transport resolves a trusted executable, restricts environment/configuration and filesystem/network access, caps streaming output, terminates the entire process tree, validates the actual provider protocol, and verifies subscription entitlement, provider retention, billing restrictions and separately scoped human authorization. CLI flags and a task working directory alone are insufficient. No fallback is implemented in B1.

## SP-007B2B/C/D — synthetic-only transport and routing

The accepted B2A direct-child harness remains separate from all adapters. `windows_job.run_tree_diagnostic()` adds a Windows-only fixed synthetic parent/descendant test. It opens an unnamed Job Object with kill-on-close, an active process limit of two and a 256 MiB job committed-memory limit; queries those settings; assigns the fixed parent while it waits for a one-byte stdin gate; releases it only after assignment; observes two associated processes; explicitly terminates the job, waits for the direct child, and checks zero active processes. A failed assignment never releases the gate. OS launch and cleanup may exceed the polling deadline; teardown has a separate grace period, and unconfirmed termination is reported as failure. The API behavior is untested on Windows by the implementation author. Mock tests are not native proof. This is a cooperative, fixed trusted script, not a safe suspended launch of arbitrary third-party executables. It discards stdout/stderr; B2A separately tests streaming capture. Limit configuration is not proof that all memory/CPU behavior is bounded. Job Objects do not isolate the filesystem, network, identity, credentials, or configuration. No provider code can dispatch through this diagnostic. See Microsoft Win32 Job Objects and Set/QueryInformationJobObject documentation linked in the review.

Grok, Copilot and Codex fixture adapters accept exact canonical bytes and use one strict normalized synthetic JSON envelope. Invocation plans remain inert; placeholder prompt paths/arguments never materialize and are not executable commands. No native protocol or CLI sandbox flags have been validated as an enforcement boundary. The local router tries Grok first for research/drafting/analysis; only explicit typed synthetic unavailability, quota exhaustion or timeout with confirmed termination can trigger one Copilot attempt. Each route invokes the broker afresh: Aegis checks destination/task/fields, Comptroller reserves and settles; the first failed attempt retains unknown resource ceilings. Privacy denial, budget denial/overrun, unknown provider, invalid response, nonzero exit, unconfirmed termination, and generic adapter errors stop. No retries, circular fallback, automatic purchases or model-directed selection. Think/validate uses Codex only; the lifecycle requires prior same-objective operational evidence for validation and refuses self-review provenance. These fixture identities are local bookkeeping, not authenticated provenance or factual independent QA. A separate external human-authorized live gate, real protocol and billing/entitlement verification, safe executable launch, isolated file/config/credential/network boundary and provider-specific limits are still required. No live execution code path or live registration is available.

## SP-008–010 — local lifecycle, approval, command center

Only synthetic local data is supported. The command center is a separate terminal program, with no server, network, arbitrary subprocess or provider launcher. A trusted operator explicitly opens a local Archive; only one writer/session should use that database. The original CLI remains unchanged. Lifecycle guards apply to the orchestrator, not arbitrary direct Archive callers; it uses existing transactional record operations, no multi-operation or multi-session transaction guarantee. Status transitions are compare-and-transition with outcome required for completion, not an authenticated status audit. Provider text stays untrusted, synthetic and escaped for terminal display. The command center does not automatically classify objective descriptions, ticket instructions or Archive contents for disclosure; only the separately confirmed synthetic topic is sent to the fixture broker. Dossier display is local; no sensitive data should be entered.

Royal Seal plan approval displays the complete proposal, linked synthetic evidence, cost (null means unknown), risks, constraints and decision history; scope includes the selected disposition and SHA-256 of the reviewed snapshot. The single pending in-memory challenge expires by monotonic time (max 300 seconds), is consumed on any confirmation attempt, is invalidated by a new request/cancel/restart, and is rechecked against current state before recording. A separate approved-plan report export requires a new challenge bound to resolved destination, exact UTF-8 Markdown bytes and snapshot; new files only, no overwrite or directory creation. A stored decision is history, not an authorization token. Incorrect confirmation, stale state, missing path, or write failure does not grant retries. A failed write may leave a partial new file; no automatic delete is authorized. The trusted filesystem/parent directory must not be adversarially replaced between check and open. This is a local approval convention, not human authentication, privilege separation, tamper-proof audit or an OS security boundary. No external execution, financial transactions, sensitive disclosure or policy changes are supported. A local caller with arbitrary Python/DB access can bypass local abstractions; do not expose them to workers. Pending approval state is intentionally nonpersistent and no provider receives it. No background scheduler, real usage telemetry, or persistent treasury is added.

## Assets to protect

- Private user context, including identity, finance, career, health, and family information.
- Credentials, provider tokens, and local authentication material.
- Charter, policy, budgets, approval state, and task history.
- Local databases, audit records, generated reports, and provenance data.
- Integrity of approved actions and the human's ability to review, remand, or veto them.

Keep actual private data, credentials, databases, and logs outside the source repository. Use synthetic data for development and tests.

## Archive storage boundary

The implemented SQLite Archive is for synthetic development data only. SQLite database files and journal, WAL, or shared-memory sidecars are not encrypted by this implementation. Trusted local operating-system and filesystem access are prerequisites for using the Archive. Database records do not authenticate decision-makers and do not grant authority or permissions.

The Archive does not provide tamper-evident audit logging. Store database files, sidecars, backups, and private information outside the source repository. Git ignore rules reduce accidental workspace artifacts; they do not provide a security boundary. Encryption, access authentication, audit protection, and private-data retention controls remain future requirements.

The SP-003C persistence boundary adds synthetic ProposalRecord, DecisionRecord, and OutcomeRecord storage for schema version 3. Persisted evidence and proposals are not verified merely because they are stored. Persisted decisions or outcomes do not grant worker, network, disclosure, spending, implementation, or execution authority.

## Archive upgrade and backup guidance

Before upgrading an Archive, close all `Archive` connections. Stop any other process that may write to the database. Account for SQLite database, journal, WAL, and shared-memory sidecars: journal/WAL state is part of a live database's consistency state and must not be copied as though it were an independent file.

For an active SQLite database, prefer SQLite's supported backup mechanism to create a consistent backup. For a fully quiescent database with no active connections, a verified filesystem copy may also be used, but verify it before proceeding. Store backups outside the source repository, verify that the backup opens and records the expected schema version and existing records, and retain the backup until upgrade verification is complete.

Archive backups are not automatically encrypted. Protect them with the same trusted-host and filesystem controls used for the source database and account for the same synthetic-data-only boundary. Backups do not add authentication, tamper evidence, or execution authority. ShadowPAC has no automated backup subsystem; upgrade operations remain explicit and no ordinary initialization performs an automatic schema migration.

## Integrity inspection and recovery boundary

`Archive.inspect_integrity()` is a read-only diagnostic interface. It checks SQLite physical consistency, schema version and structure, foreign-key violations, reconstructable persisted data contracts, cross-objective proposal and outcome relationships, and contiguous evidence association positions. Successful inspection does not prove authenticity, authorization, evidence accuracy, or absence of deliberate or malicious modification.

An Archive that is detected to contain integrity violations or inspection failures should be stopped from further use. Preserve the original database and its journal, WAL, and shared-memory consistency state. Review concise findings, restore from a separately verified backup where appropriate, and inspect the restored database before resuming use. ShadowPAC does not automatically delete, repair, restore, or replace offending records or databases.

## Trust boundaries and threats

| Boundary / input | Threats to consider |
|---|---|
| User context to local orchestration | Unnecessary retrieval, cross-domain disclosure, insecure storage, or unauthorized local access. |
| Repository, web pages, and external research | Prompt injection, malicious instructions, inaccurate claims, poisoned sources, and unsafe recommendations. |
| Local system to external provider/worker | Accidental disclosure, contextual linkage, provider retention, compromised provider, and untrusted output. External access is not inherently anonymous. |
| Model proposal to privileged tools | Unauthorized actions, parameter substitution, replay, stale approval, or a model bypassing policy. |
| State and audit storage | Unauthorized modification, deletion, leakage, or false assurance about tamper evidence. |
| Dependencies and upstream code | Vulnerable or malicious code, incompatible licensing, unmaintained dependencies, or unverified provenance. |

The local host, operating system, physical access, backups, and provider-specific threat assumptions need to be documented when the deployment model is selected.

## Required controls

- **Default-deny egress:** construct external requests from approved structured fields. Do not send a full private prompt and rely on redaction alone. Use local PII detection, tokenization, payload inspection, and egress audit as supplemental controls where appropriate.
- **Least privilege and isolation:** external workers receive only the approved task context and public data needed for their work. They must not access private files, credentials, privileged tools, or unrestricted execution.
- **Deterministic enforcement:** enforce network and tool boundaries in application and operating-system controls, not in prompts alone.
- **Human approval:** consequential actions require explicit approval of the exact action and parameters. Changed parameters require a new approval; approvals must expire, be single-use, and resist replay. Sensitive disclosure requires separate authorization.
- **Safe workflow handling:** treat workflow interrupts as orchestration, not as a security boundary. Provider or worker failures must fail safely and be visible.
- **Accountability:** provide local authentication, secure credential storage, budgets and iteration limits, persistent state, and auditable actions. Claims of tamper evidence must name a protected trust anchor and threat model.
- **Supply-chain discipline:** verify source, pinned revision, license, dependencies, maintenance, and security before incorporating upstream code. Test in isolation and define rollback. Never auto-install recommendations or allow self-authorized upgrades.
- **Federated advisory boundaries:** external premium models may be advisory only and receive no implicit execution permissions. Route external requests through Aegis and keep private context, policy enforcement, and final authority local.
- **Provider integration:** use only official APIs or documented CLI integrations. Unsupported consumer-interface scraping is prohibited. Independently evaluate provider entitlements, dependencies, retention, security, pricing, and total cost before integration.
- **Governed self-evolution:** isolated development environments may implement only explicitly approved improvements. Require independent validation and separate human authorization before merge. Prohibit self-authorized permission, policy, or oversight changes.

## Planned security acceptance checks

The project reference lists these checks; none are claimed as implemented or passed:

- Offline operation with mock workers.
- External workers cannot read private context.
- Synthetic private identifiers are blocked by egress policy.
- Repository prompt injection cannot alter policy.
- Unauthorized execution is denied.
- Changed, expired, or reused approvals are rejected.
- External provider failure is handled safely.
- Resource and iteration limits are enforced.
- Audit tampering is detectable under a documented threat model.
- Interrupted state resumes safely.
- Vanguard cannot independently authorize or install recommendations. Explicitly approved implementation must remain isolated, be independently validated, and receive separate authorization before merge.

Add focused tests for any new security behavior. A passing test does not replace review of the enforcement boundary or the documented threat model.

## Open questions

- What local authentication, host, and deployment assumptions are in scope?
- How will secrets, local databases, backups, and audit records be encrypted, retained, and deleted?
- Which providers, if any, are permitted, and what are their current retention and training terms?
- What trust anchor and tamper-evidence mechanism fit the selected threat model?
- Which actions are consequential, and how will the approval interface display exact parameters?

## SP-007B2A synthetic diagnostic boundary

A separate local harness runs only enumerated fixed Python scripts using the trusted current interpreter, absolute executable path, shell=False, isolated interpreter flags, no stdin, and a minimal environment (Windows SystemRoot only, subject to interpreter/OS additions). It uses an empty temporary directory, not an OS sandbox. Combined retained stdout/stderr is capped at 1 MiB maximum, with bounded reader chunks and copies; this is not a child memory limit. Monotonic deadline is at most 30 seconds with separate up-to-two-second teardown grace after launch; OS creation and filesystem cleanup are not interruptible by this deadline. Direct-child termination and reaping are checked; descendants are not supported or contained. No arbitrary executable, script, user prompt, provider credentials, or live adapter path is accepted. Unexpected failure returns fixed reason codes; cleanup failure is not success. Trusted interpreter, host and local Python code remain prerequisites. Windows behavior must be independently tested. B2B must establish process-tree and OS isolation before any provider launch path; account entitlement, billing and live authorization gates remain unchanged.
