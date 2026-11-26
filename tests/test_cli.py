import io
import tempfile
import unittest
from pathlib import Path

from shadowpac.cli import run


class CliTests(unittest.TestCase):
    def test_declining_save_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "proposal.md"
            answers = iter(("public OSS review", str(output_path), "no"))
            output = io.StringIO()
            errors = io.StringIO()

            result = run(
                input_fn=lambda _prompt: next(answers),
                output_stream=output,
                error_stream=errors,
            )

            self.assertEqual(result, 0)
            self.assertFalse(output_path.exists())
            self.assertIn("public OSS review", output.getvalue())
            self.assertIn("Approval not given", output.getvalue())
            self.assertEqual(errors.getvalue(), "")

    def test_explicit_approval_saves_exact_displayed_proposal(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "proposal.md"
            answers = iter(("public OSS review", str(output_path), "SAVE"))
            output = io.StringIO()

            result = run(
                input_fn=lambda _prompt: next(answers),
                output_stream=output,
                error_stream=io.StringIO(),
            )

            self.assertEqual(result, 0)
            self.assertTrue(output_path.is_file())
            shown_proposal = output.getvalue().split(
                "\n# ShadowPAC research proposal\n", 1
            )[1].split("\nExact file to be created:", 1)[0]
            self.assertEqual(
                output_path.read_text(encoding="utf-8"),
                "# ShadowPAC research proposal\n" + shown_proposal,
            )
            self.assertIn("Proposal saved:", output.getvalue())

    def test_end_of_input_cancels_without_saving(self):
        output = io.StringIO()
        errors = io.StringIO()

        def ended_input(_prompt):
            raise EOFError

        result = run(
            input_fn=ended_input,
            output_stream=output,
            error_stream=errors,
        )

        self.assertEqual(result, 130)
        self.assertIn("no proposal was saved", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
