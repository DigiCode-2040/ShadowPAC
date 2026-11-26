import argparse
import sys
from pathlib import Path
from typing import Callable, Optional, Sequence, TextIO

from .workflow import (
    build_proposal,
    create_research_ticket,
    resolve_proposal_path,
    save_proposal,
)


def _read_input(input_fn: Callable[[str], str], prompt: str) -> Optional[str]:
    try:
        return input_fn(prompt)
    except (EOFError, KeyboardInterrupt):
        return None


def _cancel(errors: TextIO) -> int:
    print("\nInput ended; no proposal was saved.", file=errors)
    return 130


def run(
    input_fn: Callable[[str], str] = input,
    output_stream: Optional[TextIO] = None,
    error_stream: Optional[TextIO] = None,
) -> int:
    output = output_stream if output_stream is not None else sys.stdout
    errors = error_stream if error_stream is not None else sys.stderr

    print(
        "Offline prototype: synthetic fixtures only; no network or model is used.",
        file=output,
    )
    topic = _read_input(
        input_fn,
        "Public research topic (shown in the terminal; do not enter sensitive information): "
    )
    if topic is None:
        return _cancel(errors)
    try:
        ticket = create_research_ticket(topic)
    except ValueError as error:
        print(f"Invalid topic: {error}", file=errors)
        return 2

    proposal = build_proposal(ticket)
    print("\n" + proposal, file=output)

    raw_path = _read_input(
        input_fn,
        "Output Markdown path (leave blank to decline saving): "
    )
    if raw_path is None:
        return _cancel(errors)
    if not raw_path.strip():
        print("No proposal saved.", file=output)
        return 0

    try:
        proposal_path = resolve_proposal_path(raw_path)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Cannot prepare proposal path: {error}", file=errors)
        return 2

    print(f"Exact file to be created: {proposal_path}", file=output)
    approval = _read_input(
        input_fn, "Type SAVE to approve writing this exact proposal: "
    )
    if approval is None:
        return _cancel(errors)
    if approval != "SAVE":
        print("Approval not given; no proposal saved.", file=output)
        return 0

    try:
        save_proposal(proposal_path, proposal)
    except OSError as error:
        print(f"Could not save proposal: {error}", file=errors)
        return 2

    print(f"Proposal saved: {proposal_path}", file=output)
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run ShadowPAC's offline mock-first research workflow."
    )
    parser.parse_args(argv)
    return run()
