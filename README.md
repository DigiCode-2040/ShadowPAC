# ShadowPAC

**Personal Assistant Council** — pronounced “Shadow Pack”

> Many minds. One purpose. Your authority.

ShadowPAC aims to amplify human potential while preserving human authority, privacy, and control. The repository currently contains a small, offline Python CLI prototype; the broader assistant architecture remains proposed.
The 2026-11-27 approved architecture permits governed external advisory models and provider adapters, one persistent project lifecycle, Royal Seal decision cards, Vanguard continuous improvement, governed self-evolution, adaptive intelligence allocation, and attention-aware monitoring. These are approved architectural directions, not implemented runtime capabilities.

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
| [SP-007B2A review](docs/REVIEW_SP007B2A.md) | Local synthetic process harness and remaining containment gates |
| [SP-007B1 review](docs/REVIEW_SP007B1.md) | Offline fixture adapter scope and independent QA |

Use the master reference for project context and the focused documents for current decisions, security, roadmap, upstream evaluation, and implementation status. Proposals are not approved requirements unless recorded in [DECISIONS.md](docs/DECISIONS.md).
