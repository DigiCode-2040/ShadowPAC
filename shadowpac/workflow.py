from dataclasses import dataclass
from pathlib import Path
from typing import Tuple
from uuid import uuid4


MAX_TOPIC_LENGTH = 160


@dataclass(frozen=True)
class ResearchTicket:
    ticket_id: str
    topic: str


@dataclass(frozen=True)
class MockEvidence:
    label: str
    note: str


MOCK_EVIDENCE: Tuple[MockEvidence, ...] = (
    MockEvidence(
        label="Synthetic fixture 1",
        note="Compare a candidate's stated purpose with its source, pinned revision, and license.",
    ),
    MockEvidence(
        label="Synthetic fixture 2",
        note="Review dependencies, maintenance, security, compatibility, and total cost before adoption.",
    ),
)


def create_research_ticket(topic: str) -> ResearchTicket:
    if not isinstance(topic, str):
        raise ValueError("The research topic must be text.")

    normalized_topic = topic.strip()
    if not normalized_topic:
        raise ValueError("The research topic cannot be empty.")
    if len(normalized_topic) > MAX_TOPIC_LENGTH:
        raise ValueError(
            "The research topic must be "
            f"{MAX_TOPIC_LENGTH} characters or fewer."
        )
    if not normalized_topic.isprintable():
        raise ValueError("The research topic cannot contain control characters.")

    return ResearchTicket(ticket_id=uuid4().hex, topic=normalized_topic)


def build_proposal(ticket: ResearchTicket) -> str:
    evidence = "\n".join(
        f"- **{item.label}:** {item.note}" for item in MOCK_EVIDENCE
    )
    return (
        "# ShadowPAC research proposal\n\n"
        f"- **Ticket:** `{ticket.ticket_id}`\n"
        f"- **Topic:** {ticket.topic}\n"
        "- **Evidence status:** Synthetic fixtures only; not factual research.\n\n"
        "## Review notes\n\n"
        f"{evidence}\n\n"
        "## Limitations\n\n"
        "This proposal was generated offline. No network request, model inference, "
        "or source verification was performed. Treat the fixture notes as a workflow "
        "demo, not as evidence or a recommendation to adopt a component.\n"
    )


def resolve_proposal_path(raw_path: str) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError("A proposal file path is required.")

    proposal_path = Path(raw_path).expanduser().resolve()
    if proposal_path.suffix.lower() != ".md":
        raise ValueError("The proposal path must end in .md.")
    if not proposal_path.parent.is_dir():
        raise ValueError("The proposal's parent directory must already exist.")
    if proposal_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {proposal_path}")
    return proposal_path


def save_proposal(proposal_path: Path, proposal: str) -> None:
    with proposal_path.open("x", encoding="utf-8", newline="\n") as output_file:
        output_file.write(proposal)
