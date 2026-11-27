import json
import unittest
from datetime import datetime, timedelta, timezone

from shadowpac.delegation import (
    DelegatedTicket,
    Evidence,
    EvidenceLevel,
    SourceProvenance,
    SourceType,
    TaskType,
)
from shadowpac.objectives import Objective


UTC = timezone.utc
CREATED_AT = datetime(2026, 11, 27, 15, 30, tzinfo=UTC)


class DelegatedTicketTests(unittest.TestCase):
    def ticket(self, task_type):
        return DelegatedTicket(
            ticket_id="ticket-001",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type=task_type,
            instruction="Inspect synthetic documentation.",
            constraints=("Do not install anything.",),
            expected_output="A written synthetic summary.",
            created_at=CREATED_AT,
        )

    def test_valid_task_types(self):
        for task_type in TaskType:
            with self.subTest(task_type=task_type):
                ticket = self.ticket(task_type)
                self.assertEqual(ticket.task_type, task_type)

    def test_invalid_required_fields_and_enum(self):
        with self.assertRaisesRegex(ValueError, "ticket_id"):
            self.ticket(TaskType.RESEARCH).__class__(
                ticket_id=" ",
                objective_id="objective-001",
                requested_by="Vanguard",
                task_type=TaskType.RESEARCH,
                instruction="Inspect.",
                constraints=(),
                expected_output="Summary.",
                created_at=CREATED_AT,
            )
        with self.assertRaisesRegex(ValueError, "task_type"):
            self.ticket("UNKNOWN")

    def test_malformed_timestamp_and_collections(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            DelegatedTicket(
                ticket_id="ticket-naive",
                objective_id="objective-001",
                requested_by="Vanguard",
                task_type="RESEARCH",
                instruction="Inspect.",
                constraints=(),
                expected_output="Summary.",
                created_at=datetime(2026, 11, 27, 15, 30),
            )
        with self.assertRaisesRegex(ValueError, "constraints"):
            DelegatedTicket(
                ticket_id="ticket-collection",
                objective_id="objective-001",
                requested_by="Vanguard",
                task_type="ANALYSIS",
                instruction="Inspect.",
                constraints=(" ",),
                expected_output="Summary.",
                created_at=CREATED_AT,
            )

    def test_unexpected_and_permission_fields_are_rejected(self):
        serialized = self.ticket(TaskType.RESEARCH).to_dict()
        serialized["network_access"] = True
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            DelegatedTicket.from_dict(serialized)

        for injected in (
            "execute",
            "financial_authority",
            "credential_access",
            "approval",
        ):
            injected_data = dict(serialized)
            injected_data.pop("network_access", None)
            injected_data[injected] = True
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                DelegatedTicket.from_dict(injected_data)

    def test_input_collections_are_copied(self):
        constraints = ["No installation."]
        ticket = DelegatedTicket(
            ticket_id="ticket-copy",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="VALIDATION",
            instruction="Validate the synthetic proposal.",
            constraints=constraints,
            expected_output="Validation summary.",
            created_at=CREATED_AT,
        )
        constraints.append("Changed outside.")
        self.assertEqual(ticket.constraints, ("No installation.",))

    def test_actual_json_round_trip(self):
        ticket = self.ticket(TaskType.DRAFTING)
        restored = DelegatedTicket.from_dict(
            json.loads(json.dumps(ticket.to_dict()))
        )
        self.assertEqual(restored, ticket)


class SourceProvenanceTests(unittest.TestCase):
    def test_valid_source_provenance(self):
        provenance = SourceProvenance(
            source_type=SourceType.REPOSITORY,
            source_ref="synthetic://repository/example",
            title="Synthetic repository metadata",
            retrieved_at=CREATED_AT,
            revision="v1.0.0",
        )
        self.assertEqual(provenance.revision, "v1.0.0")

    def test_optional_retrieval_and_revision(self):
        provenance = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-fixture",
            title="Synthetic fixture",
        )
        self.assertIsNone(provenance.retrieved_at)
        self.assertIsNone(provenance.revision)

    def test_invalid_provenance_timestamp_is_rejected(self):
        data = {
            "source_type": "WEB_PAGE",
            "source_ref": "synthetic://example",
            "title": "Example",
            "retrieved_at": "2026-11-27 15:30:00+00:00",
            "revision": None,
        }
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            SourceProvenance.from_dict(data)


class EvidenceTests(unittest.TestCase):
    def synthetic_evidence(self):
        provenance = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-fixture-vanguard",
            title="Vanguard synthetic fixture",
        )
        return Evidence(
            evidence_id="evidence-001",
            ticket_id="ticket-001",
            summary="A synthetic finding about total cost and maintenance.",
            provenance=provenance,
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Not a live repository review.",),
        )

    def test_valid_nested_evidence_and_limitations(self):
        evidence = self.synthetic_evidence()
        self.assertEqual(
            evidence.limitations,
            ("Not a live repository review.",),
        )

    def test_synthetic_classifications_must_agree(self):
        synthetic = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-fixture",
            title="Synthetic fixture",
        )
        actual = SourceProvenance(
            source_type=SourceType.DOCUMENT,
            source_ref="synthetic://document",
            title="Synthetic document",
        )
        with self.assertRaisesRegex(ValueError, "must agree"):
            Evidence(
                evidence_id="evidence-002",
                ticket_id="ticket-002",
                summary="Contradictory classification.",
                provenance=synthetic,
                evidence_level=EvidenceLevel.DOCUMENTATION_REVIEWED,
                limitations=("Synthetic classification test.",),
            )
        with self.assertRaisesRegex(ValueError, "must agree"):
            Evidence(
                evidence_id="evidence-003",
                ticket_id="ticket-003",
                summary="Contradictory classification.",
                provenance=actual,
                evidence_level=EvidenceLevel.SYNTHETIC,
                limitations=("Synthetic classification test.",),
            )

    def test_actual_json_nested_round_trip(self):
        evidence = self.synthetic_evidence()
        restored = Evidence.from_dict(
            json.loads(json.dumps(evidence.to_dict()))
        )
        self.assertEqual(restored, evidence)

    def test_unexpected_evidence_field_is_rejected(self):
        data = self.synthetic_evidence().to_dict()
        data["confidence"] = 0.99
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            Evidence.from_dict(data)


class ObjectiveRegressionAndExamplesTests(unittest.TestCase):
    def test_overflow_timestamp_is_controlled_validation_error(self):
        extreme = datetime.max.replace(
            tzinfo=timezone(timedelta(hours=-14))
        )
        with self.assertRaisesRegex(ValueError, "UTC"):
            Objective(
                objective_id="objective-overflow",
                title="Extreme timestamp",
                description="Reject timestamps that overflow UTC.",
                work_type="TASK",
                constraints=(),
                success_criteria=(),
                created_at=extreme,
            )

    def test_supported_timestamp_formats_are_consistent(self):
        objective_data = {
            "objective_id": "objective-format",
            "title": "Format test",
            "description": "Use a documented ISO 8601 subset.",
            "work_type": "TASK",
            "status": "DRAFT",
            "constraints": [],
            "success_criteria": [],
            "created_at": "2026-11-27T15:30:00Z",
            "target_date": "2026-12-01",
            "review_interval_days": 7,
        }
        objective = Objective.from_dict(objective_data)
        self.assertEqual(objective.created_at.isoformat(), "2026-11-27T15:30:00+00:00")

        alternate = dict(objective_data)
        alternate["created_at"] = "2026-11-27 15:30:00+00:00"
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            Objective.from_dict(alternate)

        week_date = dict(objective_data)
        week_date["target_date"] = "202648"
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            Objective.from_dict(week_date)

    def test_nullable_annotations_are_explicit(self):
        from typing import get_args, get_origin, get_type_hints, Union

        hints = get_type_hints(Objective)
        for field in ("target_date", "review_interval_days"):
            annotation = hints[field]
            self.assertIn(type(None), get_args(annotation))

    def test_vanguard_and_travel_synthetic_examples(self):
        vanguard = DelegatedTicket(
            ticket_id="ticket-vanguard",
            objective_id="objective-vanguard",
            requested_by="Vanguard",
            task_type=TaskType.VALIDATION,
            instruction="Inspect documented capabilities, licensing, and maintenance considerations.",
            constraints=("No installation.", "No independent authorization."),
            expected_output="Evidence-based synthetic recommendations.",
            created_at=CREATED_AT,
        )
        provenance = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-vanguard-fixture",
            title="Vanguard synthetic fixture",
        )
        evidence = Evidence(
            evidence_id="evidence-vanguard",
            ticket_id=vanguard.ticket_id,
            summary="Synthetic evidence suggests evaluating total cost.",
            provenance=provenance,
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("No live source or behavior was inspected.",),
        )

        travel = DelegatedTicket(
            ticket_id="ticket-travel",
            objective_id="objective-travel",
            requested_by="Steward",
            task_type=TaskType.RESEARCH,
            instruction="Estimate synthetic travel options.",
            constraints=("Maximum seven days.", "No booking or spending."),
            expected_output="Synthetic travel recommendations.",
            created_at=CREATED_AT,
        )
        travel_provenance = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-travel-price-fixture",
            title="Synthetic travel price fixture",
        )
        travel_evidence = Evidence(
            evidence_id="evidence-travel",
            ticket_id=travel.ticket_id,
            summary="A synthetic fare is $500; it is not verified travel information.",
            provenance=travel_provenance,
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("No live prices or availability were checked.",),
        )

        self.assertIn("No installation.", vanguard.constraints)
        self.assertIn("No live source", evidence.limitations[0])
        self.assertIn("No booking", travel.constraints[1])
        self.assertIn("not verified", travel_evidence.summary)


if __name__ == "__main__":
    unittest.main()
