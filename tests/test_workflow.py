import tempfile
import unittest
from pathlib import Path

from shadowpac.workflow import (
    MAX_TOPIC_LENGTH,
    build_proposal,
    create_research_ticket,
    resolve_proposal_path,
    save_proposal,
)


class ResearchTicketTests(unittest.TestCase):
    def test_ticket_trims_topic_and_creates_identifier(self):
        ticket = create_research_ticket("  public OSS review  ")

        self.assertEqual(ticket.topic, "public OSS review")
        self.assertTrue(ticket.ticket_id)

    def test_ticket_rejects_empty_topic(self):
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            create_research_ticket("   ")

    def test_ticket_rejects_long_and_control_character_topics(self):
        with self.assertRaisesRegex(ValueError, "160 characters or fewer"):
            create_research_ticket("x" * (MAX_TOPIC_LENGTH + 1))
        with self.assertRaisesRegex(ValueError, "control characters"):
            create_research_ticket("public\nresearch")


class ProposalTests(unittest.TestCase):
    def test_proposal_identifies_synthetic_unverified_content(self):
        proposal = build_proposal(create_research_ticket("public OSS review"))

        self.assertIn("Synthetic fixtures only; not factual research.", proposal)
        self.assertIn("No network request, model inference", proposal)

    def test_save_creates_new_file_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = resolve_proposal_path(str(Path(directory) / "proposal.md"))
            save_proposal(path, "approved report")

            self.assertEqual(path.read_text(encoding="utf-8"), "approved report")
            with self.assertRaises(FileExistsError):
                resolve_proposal_path(str(path))

    def test_path_requires_existing_parent_and_markdown_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "must end in .md"):
                resolve_proposal_path(str(Path(directory) / "proposal.txt"))
            with self.assertRaisesRegex(ValueError, "parent directory"):
                resolve_proposal_path(
                    str(Path(directory) / "missing" / "proposal.md")
                )


if __name__ == "__main__":
    unittest.main()
