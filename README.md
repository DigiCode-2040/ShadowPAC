# ShadowPAC

**Personal Assistant Council** — pronounced “Shadow Pack”

> Many minds. One purpose. Your authority.

ShadowPAC aims to amplify human potential while preserving human authority, privacy, and control. The repository currently contains a small, offline Python CLI prototype; the broader assistant architecture remains proposed.
The 2026-11-27 approved architecture permits governed external advisory models and provider adapters, one persistent project lifecycle, Royal Seal decision cards, Vanguard continuous improvement, governed self-evolution, adaptive intelligence allocation, and attention-aware monitoring. These are approved architectural directions, not implemented runtime capabilities.

## Run the prototype

The declared target is Python 3.10 or later. Tests have been verified with Python 3.12 and 3.14; Python 3.10 and 3.11 have not yet been tested.

From the repository root:

```powershell
python -m shadowpac
```

The prototype accepts a topic and displays a proposal made from synthetic fixtures. **The topic appears in the terminal before you decide whether to save. Do not enter private or sensitive information.** To save, enter an existing destination directory and type `SAVE` after reviewing the displayed proposal and exact path. It creates a new Markdown file and refuses to overwrite an existing one. Leave the path blank or decline approval to save nothing.

Run tests with:

```powershell
python -m unittest discover -s tests -v
```

The prototype does not perform research, use an AI model, access the network, filter private information, or execute tools. Its synthetic output is a workflow demonstration—not evidence or a recommendation.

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

Use the master reference for project context and the focused documents for current decisions, security, roadmap, upstream evaluation, and implementation status. Proposals are not approved requirements unless recorded in [DECISIONS.md](docs/DECISIONS.md).
