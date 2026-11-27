import unittest
from datetime import date, datetime, timedelta, timezone

from shadowpac.objectives import Objective, ObjectiveStatus, WorkType


UTC_CREATED_AT = datetime(2026, 11, 27, 15, 30, tzinfo=timezone.utc)


class ObjectiveTests(unittest.TestCase):
    def test_valid_one_time_task(self):
        objective = Objective(
            objective_id="task-001",
            title="Review the monthly report",
            description="Review and summarize the approved monthly report.",
            work_type=WorkType.TASK,
            constraints=("Use the report in the local archive.",),
            success_criteria=("A written review is completed.",),
            created_at=UTC_CREATED_AT,
        )

        self.assertEqual(objective.work_type, WorkType.TASK)
        self.assertEqual(objective.status, ObjectiveStatus.DRAFT)

    def test_valid_finite_project(self):
        objective = Objective(
            objective_id="travel-001",
            title="Travel-planning project",
            description="Plan a finite synthetic vacation without booking or spending.",
            work_type=WorkType.PROJECT,
            status=ObjectiveStatus.ACTIVE,
            constraints=("Maximum seven-day trip.", "Prioritize total cost."),
            success_criteria=("Produce research and recommendations only.",),
            created_at=UTC_CREATED_AT,
            target_date=date(2026, 12, 1),
            review_interval_days=3,
        )

        self.assertEqual(objective.work_type, WorkType.PROJECT)
        self.assertEqual(objective.target_date, date(2026, 12, 1))

    def test_valid_recurring_vanguard_initiative(self):
        objective = Objective(
            objective_id="vanguard-001",
            title="Continuous technology reconnaissance",
            description="Research evidence-based architectural improvements.",
            work_type=WorkType.INITIATIVE,
            status=ObjectiveStatus.ACTIVE,
            constraints=("No independent installation or execution authority.",),
            success_criteria=("Recommendations are evidence-based.",),
            created_at=UTC_CREATED_AT,
            review_interval_days=7,
        )

        self.assertEqual(objective.work_type, WorkType.INITIATIVE)
        self.assertEqual(objective.review_interval_days, 7)

    def test_status_defaults_to_draft(self):
        objective = Objective(
            objective_id="draft-001",
            title="Draft objective",
            description="An objective that has not yet been activated.",
            work_type="TASK",
            constraints=(),
            success_criteria=(),
            created_at=UTC_CREATED_AT,
        )

        self.assertEqual(objective.status, ObjectiveStatus.DRAFT)

    def test_optional_fields_may_be_none(self):
        objective = Objective(
            objective_id="optional-001",
            title="Optional objective",
            description="An objective with no target date or review interval.",
            work_type="TASK",
            constraints=(),
            success_criteria=(),
            created_at=UTC_CREATED_AT,
            target_date=None,
            review_interval_days=None,
        )

        self.assertIsNone(objective.target_date)
        self.assertIsNone(objective.review_interval_days)

    def test_invalid_work_type_and_status(self):
        common = {
            "objective_id": "invalid-001",
            "title": "Invalid objective",
            "description": "Invalid enum values.",
            "constraints": (),
            "success_criteria": (),
            "created_at": UTC_CREATED_AT,
        }
        with self.assertRaisesRegex(ValueError, "work_type"):
            Objective(work_type="GOAL", **common)
        with self.assertRaisesRegex(ValueError, "status"):
            Objective(work_type="TASK", status="UNKNOWN", **common)

    def test_empty_required_fields_are_rejected(self):
        for field in ("objective_id", "title", "description"):
            values = {
                "objective_id": "required-001",
                "title": "Required fields",
                "description": "Required values.",
                "work_type": "TASK",
                "constraints": (),
                "success_criteria": (),
                "created_at": UTC_CREATED_AT,
            }
            values[field] = "   "
            with self.assertRaisesRegex(ValueError, field):
                Objective(**values)

    def test_constraints_and_success_criteria_validation(self):
        with self.assertRaisesRegex(ValueError, "constraints"):
            Objective(
                objective_id="collection-001",
                title="Collection validation",
                description="Reject invalid constraints.",
                work_type="TASK",
                constraints=(" ",),
                success_criteria=(),
                created_at=UTC_CREATED_AT,
            )
        with self.assertRaisesRegex(ValueError, "success_criteria"):
            Objective(
                objective_id="collection-002",
                title="Collection validation",
                description="Reject invalid success criteria.",
                work_type="TASK",
                constraints=(),
                success_criteria=("valid", 42),
                created_at=UTC_CREATED_AT,
            )

    def test_timestamps_are_timezone_aware_and_normalized_to_utc(self):
        eastern = timezone(timedelta(hours=-5))
        objective = Objective(
            objective_id="timestamp-001",
            title="Timestamp validation",
            description="Normalize an aware timestamp.",
            work_type="TASK",
            constraints=(),
            success_criteria=(),
            created_at=datetime(2026, 11, 27, 10, 30, tzinfo=eastern),
        )

        self.assertEqual(objective.created_at.tzinfo, timezone.utc)
        self.assertEqual(objective.created_at.hour, 15)

        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            Objective(
                objective_id="timestamp-002",
                title="Naive timestamp",
                description="Reject a naive timestamp.",
                work_type="TASK",
                constraints=(),
                success_criteria=(),
                created_at=datetime(2026, 11, 27, 10, 30),
            )

    def test_invalid_dates_and_target_order(self):
        with self.assertRaisesRegex(ValueError, "target_date"):
            Objective(
                objective_id="date-001",
                title="Invalid target date",
                description="Reject a target before creation.",
                work_type="PROJECT",
                constraints=(),
                success_criteria=(),
                created_at=UTC_CREATED_AT,
                target_date=date(2026, 11, 26),
            )
        with self.assertRaisesRegex(ValueError, "target_date"):
            Objective(
                objective_id="date-002",
                title="Invalid target date",
                description="Reject datetime as a date.",
                work_type="PROJECT",
                constraints=(),
                success_criteria=(),
                created_at=UTC_CREATED_AT,
                target_date=datetime(2026, 11, 28, 10, 0),
            )

    def test_invalid_review_intervals_reject_bools_and_nonpositive_values(self):
        for interval in (True, 0, -1, 1.5):
            with self.subTest(interval=interval):
                with self.assertRaisesRegex(ValueError, "positive integer"):
                    Objective(
                        objective_id="interval-001",
                        title="Invalid review interval",
                        description="Reject invalid intervals.",
                        work_type="INITIATIVE",
                        constraints=(),
                        success_criteria=(),
                        created_at=UTC_CREATED_AT,
                        review_interval_days=interval,
                    )

    def test_malformed_serialized_input_is_rejected(self):
        valid = Objective(
            objective_id="serialization-001",
            title="Serialized objective",
            description="Test malformed dictionaries.",
            work_type="TASK",
            constraints=("Synthetic constraint.",),
            success_criteria=("Synthetic result.",),
            created_at=UTC_CREATED_AT,
        ).to_dict()

        with self.assertRaisesRegex(ValueError, "mapping"):
            Objective.from_dict(["not", "a", "mapping"])

        missing = dict(valid)
        del missing["success_criteria"]
        with self.assertRaisesRegex(ValueError, "Missing"):
            Objective.from_dict(missing)

        unexpected = dict(valid)
        unexpected["permission"] = "execute"
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            Objective.from_dict(unexpected)

        invalid_timestamp = dict(valid)
        invalid_timestamp["created_at"] = "not-a-timestamp"
        with self.assertRaisesRegex(ValueError, "ISO 8601"):
            Objective.from_dict(invalid_timestamp)

    def test_serialization_round_trip(self):
        objective = Objective(
            objective_id="round-trip-001",
            title="Serialization round trip",
            description="Preserve a valid objective.",
            work_type="PROJECT",
            status="ACTIVE",
            constraints=("Limit to one day.",),
            success_criteria=("Review the result.",),
            created_at=datetime(
                2026,
                11,
                27,
                10,
                30,
                tzinfo=timezone(timedelta(hours=-5)),
            ),
            target_date=date(2026, 12, 1),
            review_interval_days=7,
        )

        restored = Objective.from_dict(objective.to_dict())

        self.assertEqual(restored, objective)
        self.assertEqual(restored.created_at, objective.created_at)

    def test_mutable_inputs_do_not_create_shared_defaults(self):
        constraints = ["Use only synthetic data."]
        criteria = ["No private information."]
        objective = Objective(
            objective_id="mutability-001",
            title="Independent collections",
            description="Test copied collection inputs.",
            work_type="TASK",
            constraints=constraints,
            success_criteria=criteria,
            created_at=UTC_CREATED_AT,
        )

        constraints.append("Changed outside.")
        criteria.append("Changed outside.")

        self.assertEqual(
            objective.constraints,
            ("Use only synthetic data.",),
        )
        self.assertEqual(
            objective.success_criteria,
            ("No private information.",),
        )


class SyntheticObjectiveExamplesTests(unittest.TestCase):
    def test_vanguard_and_travel_examples(self):
        vanguard = Objective(
            objective_id="example-vanguard",
            title="Vanguard initiative",
            description="Continuously research evidence-based architectural improvements.",
            work_type="INITIATIVE",
            constraints=("No independent installation or execution authority.",),
            success_criteria=("Provide evidence-based improvement recommendations.",),
            created_at=UTC_CREATED_AT,
            review_interval_days=7,
        )
        travel = Objective(
            objective_id="example-travel",
            title="Travel-planning project",
            description="Plan a finite synthetic vacation.",
            work_type="PROJECT",
            constraints=("Maximum seven-day trip.", "Prioritize total cost."),
            success_criteria=("Provide research and recommendations only.",),
            created_at=UTC_CREATED_AT,
            target_date=date(2026, 12, 7),
        )

        self.assertEqual(vanguard.review_interval_days, 7)
        self.assertIn(
            "No independent installation or execution authority.",
            vanguard.constraints,
        )
        self.assertIn("Prioritize total cost.", travel.constraints)
        self.assertIn(
            "Provide research and recommendations only.",
            travel.success_criteria,
        )


if __name__ == "__main__":
    unittest.main()
