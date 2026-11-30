# ShadowPAC

**Personal Assistant Council** — pronounced “Shadow Pack”

> Many minds. One purpose. Your authority.

ShadowPAC aims to amplify human potential while preserving human authority, privacy, and control. The repository currently contains a small, offline Python CLI prototype; the broader live assistant architecture remains gated. The offline command center connects the implemented governance components in a synthetic workflow.
The 2026-11-27 approved architecture permits governed external advisory models and provider adapters, one persistent project lifecycle, Royal Seal decision cards, Vanguard continuous improvement, governed self-evolution, adaptive intelligence allocation, and attention-aware monitoring. These are approved architectural directions; the status and security documents distinguish implemented offline capabilities from unimplemented live operation.

## Run the prototype

The declared target is Python 3.10 or later; current development validation focuses on Python 3.12+. See STATUS.md for the tested runtimes of each delivery.

From the repository root:

```powershell
python -m shadowpac
```

The prototype accepts a topic and displays a proposal made from synthetic fixtures. **The topic appears in the terminal before you decide whether to save. Do not enter private or sensitive information.** To save, enter an existing destination directory and type `SAVE` after reviewing the displayed proposal and exact path. It creates a new Markdown file and refuses to overwrite an existing one. Leave the path blank or decline approval to save nothing.

Run tests with:

```powershell
python -m unittest discover -s tests -v
```

The CLI does not perform research, use an AI model, access the network, filter private information, or execute tools. Its synthetic output is a workflow demonstration—not evidence or a recommendation. The offline library also contains the Archive, Aegis, synthetic advisory provider broker, and in-memory resource gate; see SECURITY.md and STATUS.md for their boundaries. No live provider is configured. SP-007B1 adds an inert Grok CLI request plan and synthetic fixture replay; it cannot launch external processes. SP-007B2A adds a separate synthetic-only local Python child harness for deadline and bounded capture testing; no provider execution path exists.

## Offline command center — SP-007–010

From the repository root on the verified Windows Python launcher (use `python` on other supported hosts):

```cmd
py -3.15 -m shadowpac.command_center --archive :memory:
```

Type `demo` to create a synthetic initiative with operational advice, strategic advice, synthetic validation and a proposal. Type `status` for actual local record counts, resource reservations, pending plan reviews and recent activity; `inspect OBJECTIVE_ID` shows the dossier. Choose `decide PROPOSAL_ID approve` (or `reject`, `revise`, `defer`), then type the exact displayed confirmation to record a plan disposition. `save PROPOSAL_ID` requires a separate exact confirmation before creating a new Markdown report. `outcome OBJECTIVE_ID inconclusive` records a local synthetic observation; `complete OBJECTIVE_ID` requires an outcome. `help` lists the bounded command vocabulary. `exit` discards pending approvals.

Simulate an eligible Grok outage and Copilot fallback without invoking either CLI:

```cmd
py -3.15 -m shadowpac.command_center --archive :memory: --fixture-grok unavailable
```

For persistence use an explicit SQLite path in an existing local directory outside the repository (for example `%USERPROFILE%\ShadowPAC-synthetic.sqlite3`). Use synthetic data only; do not enter private information. One local writer/session per database. In-memory resource counters reset on restart, pending approvals expire/disappear, and saved decisions are not execution authorization. There is no live model or network request, GUI server, automatic scheduler, arbitrary command execution, or real provider billing. The Windows-only Job Object test is a fixed local diagnostic, not a provider launcher or OS privacy sandbox. Run the independent review on Windows before accepting the diagnostic.

```cmd
py -3.15 -m unittest discover --start-directory=tests --verbose
```

223 tests are collected in this delivery; on Linux, 222 passed and the native Windows test was skipped. On Windows, the unsupported-platform test should be skipped instead, and the native test must pass. Independent QA is pending. See [consolidated review](docs/REVIEW_SP007_SP010.md).

## Documentation

| Document | Purpose |
|---|---|
| [Project reference](ShadowPAC_Project_Reference.md) | Master project context, principles, and proposed architecture |
| [Copilot instructions](.github/copilot-instructions.md) | Persistent development guidance |
| [Decisions](docs/DECISIONS.md) | Approved architectural decisions and history |
| [Roadmap](docs/ROADMAP.md) | Prioritized backlog and evaluation gates |
| [Security](docs/SECURITY.md) | Threat model and security requirements |
| [Upstream components](docs/UPSTREAM.md) | Candidate evaluation and provenance |
| [Status](docs/STATUS.md) | Implemented behavior and verification |
| [SP-007A provider evaluation](docs/SP007A_PROVIDER_EVALUATION.md) | Installed CLI capability evidence and live-readiness gates |
| [SP-007–010 consolidated review](docs/REVIEW_SP007_SP010.md) | Acceptance mapping, implementation limits and Windows QA |
| [SP-007B2A review](docs/REVIEW_SP007B2A.md) | Local synthetic process harness and remaining containment gates |
| [SP-007B1 review](docs/REVIEW_SP007B1.md) | Offline fixture adapter scope and independent QA |

Use the master reference for project context and the focused documents for current decisions, security, roadmap, upstream evaluation, and implementation status. Proposals are not approved requirements unless recorded in [DECISIONS.md](docs/DECISIONS.md).
