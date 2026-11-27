import json
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from shadowpac.delegation import (
    DelegatedTicket,
    Evidence,
    EvidenceLevel,
    SourceProvenance,
    SourceType,
    TaskType,
)
from shadowpac.objectives import Objective
from shadowpac.records import (
    CostEstimate,
    DecisionRecord,
    Disposition,
    OutcomeRecord,
    OutcomeStatus,
    ProposalRecord,
)
from shadowpac.records import MAX_COST_INTEGER_DIGITS, MAX_COST_FRACTION_DIGITS, MAX_COST_STRING_LENGTH


UTC = timezone.utc
NOW = datetime(2026, 11, 27, 15, 30, tzinfo=UTC)


class CostEstimateTests(unittest.TestCase):
    def test_valid_decimal_and_nested_serialization(self):
        cost = CostEstimate(
            amount=Decimal("125.125"),
            currency="USD",
            basis="Synthetic planning estimate",
        )
        restored = CostEstimate.from_dict(
            json.loads(json.dumps(cost.to_dict()))
        )
        self.assertEqual(restored.amount, Decimal("125.125"))
        self.assertEqual(cost.to_dict()["amount"], "125.125")

    def test_zero_and_unknown_cost_are_distinct(self):
        zero = CostEstimate(amount=Decimal("0"), currency="USD", basis="No cost")
        unknown = None
        self.assertEqual(zero.amount, Decimal("0"))
        self.assertIsNone(unknown)

    def test_signed_decimal_zero_is_rejected(self):
        for amount in (
            Decimal("-0"),
            Decimal("-0.00"),
            Decimal("-0E+3"),
        ):
            with self.subTest(amount=amount):
                with self.assertRaisesRegex(ValueError, "explicit sign"):
                    CostEstimate(amount=amount, currency="USD", basis="Signed zero")

    def test_signed_serialized_zero_is_rejected(self):
        for amount in ("-0", "-0.00"):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    CostEstimate.from_dict({
                        "amount": amount,
                        "currency": "USD",
                        "basis": "Signed serialized zero",
                    })

    def test_unsigned_zero_and_valid_nonzero_round_trip(self):
        for amount in (Decimal("0"), Decimal("0.00"), Decimal("123.456")):
            with self.subTest(amount=amount):
                cost = CostEstimate(
                    amount=amount,
                    currency="USD",
                    basis="Unsigned monetary amount",
                )
                restored = CostEstimate.from_dict(
                    json.loads(json.dumps(cost.to_dict()))
                )
                self.assertEqual(restored.amount, amount)

    def test_invalid_monetary_values(self):
        for amount in (Decimal("-1"), Decimal("NaN"), Decimal("Infinity"), True, 1.25, "not-money"):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    CostEstimate(amount=amount, currency="USD", basis="Invalid test")
        with self.assertRaises(ValueError):
            CostEstimate(amount=Decimal("1"), currency="usd", basis="Invalid code")

    def test_monetary_safety_limits_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "integer digit"):
            CostEstimate(
                amount=Decimal("1" + ("0" * 18)),
                currency="USD",
                basis="Too many integer digits",
            )
        with self.assertRaisesRegex(ValueError, "fractional digit"):
            CostEstimate(
                amount=Decimal("1.123456789"),
                currency="USD",
                basis="Too many fractional digits",
            )
        with self.assertRaisesRegex(ValueError, "length"):
            CostEstimate(
                amount="1" * (MAX_COST_STRING_LENGTH + 1),
                currency="USD",
                basis="Too long",
            )
        CostEstimate(
            amount=Decimal("9" * MAX_COST_INTEGER_DIGITS),
            currency="USD",
            basis="Maximum integer digits",
        )
        CostEstimate(
            amount=Decimal("1." + ("1" * MAX_COST_FRACTION_DIGITS)),
            currency="USD",
            basis="Maximum fractional digits",
        )

    def test_serialized_decimal_format_is_ascii_plain_decimal(self):
        for amount in (
            "1e3",
            "1_000",
            "١٢",
            "+1.00",
            ".50",
            "1.",
            " 1.00",
        ):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    CostEstimate.from_dict({
                        "amount": amount,
                        "currency": "USD",
                        "basis": "Serialized format test",
                    })


class ProposalRecordTests(unittest.TestCase):
    def valid_proposal(self):
        return ProposalRecord(
            proposal_id="proposal-001",
            objective_id="objective-001",
            title="Isolated Vanguard evaluation",
            summary="Evaluate an improvement in isolation.",
            proposed_action="Create an isolated synthetic evaluation plan.",
            rationale="It allows evidence gathering without execution.",
            evidence_ids=("evidence-001",),
            risks=("Maintenance cost.",),
            limitations=("Synthetic evidence only.",),
            created_at=NOW,
            estimated_cost=CostEstimate(
                amount=Decimal("12.50"),
                currency="USD",
                basis="Estimated review effort",
            ),
            estimated_effort="One analyst hour",
            target_date=date(2026, 12, 1),
        )

    def test_valid_proposal_and_optional_fields(self):
        proposal = self.valid_proposal()
        self.assertEqual(proposal.evidence_ids, ("evidence-001",))
        self.assertEqual(proposal.estimated_cost.amount, Decimal("12.50"))

        minimal = ProposalRecord(
            proposal_id="proposal-002",
            objective_id="objective-002",
            title="Saved travel plan",
            summary="Compare synthetic options.",
            proposed_action="Record recommendations for future review.",
            rationale="No booking is authorized.",
            evidence_ids=(),
            risks=(),
            limitations=("Synthetic prices.",),
            created_at=NOW,
        )
        self.assertIsNone(minimal.estimated_cost)
        self.assertIsNone(minimal.target_date)

    def test_invalid_fields_enums_dates_and_collections(self):
        with self.assertRaisesRegex(ValueError, "summary"):
            ProposalRecord(
                proposal_id="proposal-invalid",
                objective_id="objective-001",
                title="Invalid",
                summary=" ",
                proposed_action="No execution.",
                rationale="Synthetic.",
                evidence_ids=(),
                risks=(),
                limitations=("Synthetic.",),
                created_at=NOW,
            )
        with self.assertRaisesRegex(ValueError, "risks"):
            ProposalRecord(
                proposal_id="proposal-invalid",
                objective_id="objective-001",
                title="Invalid",
                summary="Invalid collection.",
                proposed_action="No execution.",
                rationale="Synthetic.",
                evidence_ids=(),
                risks=(" ",),
                limitations=("Synthetic.",),
                created_at=NOW,
            )
        with self.assertRaisesRegex(ValueError, "target_date"):
            ProposalRecord(
                proposal_id="proposal-invalid",
                objective_id="objective-001",
                title="Invalid",
                summary="Invalid date.",
                proposed_action="No execution.",
                rationale="Synthetic.",
                evidence_ids=(),
                risks=(),
                limitations=("Synthetic.",),
                created_at=NOW,
                target_date=date(2026, 11, 26),
            )

    def test_preserved_references_risks_limitations_and_json_round_trip(self):
        evidence_ids = ["evidence-001"]
        risks = ["Maintenance."]
        limitations = ["Synthetic fixture."]
        proposal = ProposalRecord(
            proposal_id="proposal-copy",
            objective_id="objective-001",
            title="Copied collections",
            summary="Preserve immutable fields.",
            proposed_action="Future isolated evaluation.",
            rationale="Evidence-based planning.",
            evidence_ids=evidence_ids,
            risks=risks,
            limitations=limitations,
            created_at=NOW,
        )
        evidence_ids.append("outside")
        risks.append("outside")
        limitations.append("outside")
        restored = ProposalRecord.from_dict(
            json.loads(json.dumps(proposal.to_dict()))
        )
        self.assertEqual(restored, proposal)

    def test_unexpected_authorization_fields_are_rejected(self):
        data = self.valid_proposal().to_dict()
        data["execute"] = True
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            ProposalRecord.from_dict(data)


class DecisionRecordTests(unittest.TestCase):
    def test_valid_decision_for_every_disposition(self):
        for disposition in Disposition:
            with self.subTest(disposition=disposition):
                decision = DecisionRecord(
                    decision_id=f"decision-{disposition.value}",
                    proposal_id="proposal-001",
                    disposition=disposition,
                    decided_by="human-sovereign",
                    decided_at=NOW,
                    notes="Recorded without execution.",
                )
                self.assertEqual(decision.disposition, disposition)
        saved = DecisionRecord(
            decision_id="decision-saved",
            proposal_id="proposal-001",
            disposition=Disposition.SAVED,
            decided_by="human-sovereign",
            decided_at=NOW,
        )
        self.assertIsNone(saved.notes)

    def test_invalid_disposition_missing_fields_and_json_round_trip(self):
        with self.assertRaisesRegex(ValueError, "disposition"):
            DecisionRecord(
                decision_id="decision-invalid",
                proposal_id="proposal-001",
                disposition="APPROVE",
                decided_by="human",
                decided_at=NOW,
            )
        with self.assertRaisesRegex(ValueError, "decided_by"):
            DecisionRecord(
                decision_id="decision-invalid",
                proposal_id="proposal-001",
                disposition="APPROVED",
                decided_by=" ",
                decided_at=NOW,
            )
        decision = DecisionRecord(
            decision_id="decision-round-trip",
            proposal_id="proposal-001",
            disposition="APPROVED",
            decided_by="human",
            decided_at=NOW,
        )
        restored = DecisionRecord.from_dict(
            json.loads(json.dumps(decision.to_dict()))
        )
        self.assertEqual(restored, decision)


class OutcomeRecordTests(unittest.TestCase):
    def test_valid_outcome_for_every_classification(self):
        for outcome_status in OutcomeStatus:
            with self.subTest(outcome_status=outcome_status):
                outcome = OutcomeRecord(
                    outcome_id=f"outcome-{outcome_status.value}",
                    objective_id="objective-001",
                    summary="Recorded hypothetical result.",
                    observed_at=NOW,
                    outcome_status=outcome_status,
                    lessons=("Review the evidence.",),
                    limitations=("Hypothetical only.",),
                )
                self.assertEqual(outcome.outcome_status, outcome_status)

    def test_optional_fields_and_nested_cost_round_trip(self):
        outcome = OutcomeRecord(
            outcome_id="outcome-cost",
            objective_id="objective-001",
            summary="Synthetic planning completed.",
            observed_at=NOW,
            outcome_status="PARTIAL_SUCCESS",
            lessons=("Synthetic result.",),
            limitations=("No real outcome.",),
            proposal_id="proposal-001",
            evidence_ids=("evidence-001",),
            actual_cost=CostEstimate(
                amount=Decimal("500.00"),
                currency="USD",
                basis="Synthetic accommodation estimate",
            ),
        )
        restored = OutcomeRecord.from_dict(
            json.loads(json.dumps(outcome.to_dict()))
        )
        self.assertEqual(restored, outcome)
        self.assertEqual(restored.actual_cost.amount, Decimal("500.00"))

    def test_invalid_status_missing_fields_and_injected_permissions(self):
        with self.assertRaisesRegex(ValueError, "outcome_status"):
            OutcomeRecord(
                outcome_id="outcome-invalid",
                objective_id="objective-001",
                summary="Invalid.",
                observed_at=NOW,
                outcome_status="COMPLETE",
                lessons=(),
                limitations=("Synthetic.",),
            )
        data = {
            "outcome_id": "outcome-001",
            "objective_id": "objective-001",
            "summary": "Invalid.",
            "observed_at": NOW.isoformat(),
            "outcome_status": "SUCCESS",
            "lessons": [],
            "limitations": [],
            "permission_grant": "execute",
        }
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            OutcomeRecord.from_dict(data)


class TimestampAndExampleTests(unittest.TestCase):
    def test_malformed_timezone_offsets_are_rejected(self):
        for timestamp in (
            "2026-11-27T15:30:00+00:60",
            "2026-11-27T15:30:00+01:99",
            "2026-11-27T15:30:00+24:00",
        ):
            with self.subTest(timestamp=timestamp):
                with self.assertRaises(ValueError):
                    Objective.from_dict({
                        "objective_id": "objective-f010",
                        "title": "F-010",
                        "description": "Malformed offset test.",
                        "work_type": "TASK",
                        "constraints": [],
                        "success_criteria": [],
                        "created_at": timestamp,
                    })

    def test_valid_timezone_offset_is_normalized(self):
        objective = Objective.from_dict({
            "objective_id": "objective-offset",
            "title": "Valid offset",
            "description": "Normalize a valid offset.",
            "work_type": "TASK",
            "constraints": [],
            "success_criteria": [],
            "created_at": "2026-11-27T10:30:00-05:30",
        })
        self.assertEqual(
            objective.created_at.isoformat(),
            "2026-11-27T16:00:00+00:00",
        )

    def test_vanguard_and_travel_end_to_end_examples(self):
        objective = Objective(
            objective_id="objective-vanguard",
            title="Evaluate an open-source improvement",
            description="Assess one improvement in isolation.",
            work_type="INITIATIVE",
            constraints=("No independent implementation.",),
            success_criteria=("Record an evidence-based recommendation.",),
            created_at=NOW,
        )
        ticket = DelegatedTicket(
            ticket_id="ticket-vanguard",
            objective_id=objective.objective_id,
            requested_by="Vanguard",
            task_type=TaskType.VALIDATION,
            instruction="Inspect documented capabilities.",
            constraints=("No installation.",),
            expected_output="Synthetic review.",
            created_at=NOW,
        )
        provenance = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-vanguard",
            title="Synthetic Vanguard fixture",
        )
        evidence = Evidence(
            evidence_id="evidence-vanguard",
            ticket_id=ticket.ticket_id,
            summary="Synthetic isolated evaluation is recommended.",
            provenance=provenance,
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("No live source inspection.",),
        )
        proposal = ProposalRecord(
            proposal_id="proposal-vanguard",
            objective_id=objective.objective_id,
            title="Recommend isolated evaluation",
            summary="Planning only.",
            proposed_action="Prepare an isolated evaluation.",
            rationale="Limit risk and preserve oversight.",
            evidence_ids=(evidence.evidence_id,),
            risks=("Maintenance cost.",),
            limitations=("Synthetic evidence.",),
            created_at=NOW,
        )
        decision = DecisionRecord(
            decision_id="decision-vanguard",
            proposal_id=proposal.proposal_id,
            disposition=Disposition.APPROVED,
            decided_by="human-sovereign",
            decided_at=NOW,
            notes="Planning approval only.",
        )
        outcome = OutcomeRecord(
            outcome_id="outcome-vanguard",
            objective_id=objective.objective_id,
            summary="A hypothetical evaluation was recorded.",
            observed_at=NOW,
            outcome_status=OutcomeStatus.INCONCLUSIVE,
            lessons=("Separate approval from execution.",),
            limitations=("No implementation occurred.",),
            proposal_id=proposal.proposal_id,
            evidence_ids=(evidence.evidence_id,),
        )

        self.assertEqual(decision.disposition, Disposition.APPROVED)
        self.assertEqual(outcome.outcome_status, OutcomeStatus.INCONCLUSIVE)

        travel_objective = Objective(
            objective_id="objective-travel",
            title="Plan a cost-efficient vacation",
            description="Synthetic travel planning without bookings.",
            work_type="PROJECT",
            constraints=("Maximum seven days.",),
            success_criteria=("Save recommendations.",),
            created_at=NOW,
        )
        travel_ticket = DelegatedTicket(
            ticket_id="ticket-travel",
            objective_id=travel_objective.objective_id,
            requested_by="Steward",
            task_type=TaskType.RESEARCH,
            instruction="Compare accommodation options.",
            constraints=("No booking or spending.",),
            expected_output="Synthetic accommodation comparison.",
            created_at=NOW,
        )
        travel_provenance = SourceProvenance(
            source_type=SourceType.SYNTHETIC,
            source_ref="synthetic-travel-prices",
            title="Synthetic travel price fixture",
        )
        travel_evidence = Evidence(
            evidence_id="evidence-travel",
            ticket_id=travel_ticket.ticket_id,
            summary="Synthetic price $500.",
            provenance=travel_provenance,
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Not a verified live travel price.",),
        )
        travel_proposal = ProposalRecord(
            proposal_id="proposal-travel",
            objective_id=travel_objective.objective_id,
            title="Synthetic itinerary",
            summary="Save a cost-efficient itinerary for review.",
            proposed_action="Record the synthetic itinerary.",
            rationale="Compare total cost.",
            evidence_ids=(travel_evidence.evidence_id,),
            risks=("Prices may change.",),
            limitations=("No availability was verified.",),
            created_at=NOW,
            estimated_cost=CostEstimate(
                amount=Decimal("500.00"),
                currency="USD",
                basis="Synthetic total accommodation estimate",
            ),
        )
        travel_decision = DecisionRecord(
            decision_id="decision-travel",
            proposal_id=travel_proposal.proposal_id,
            disposition=Disposition.SAVED,
            decided_by="human-sovereign",
            decided_at=NOW,
            notes="Future review only.",
        )
        travel_outcome = OutcomeRecord(
            outcome_id="outcome-travel",
            objective_id=travel_objective.objective_id,
            summary="Synthetic planning result recorded.",
            observed_at=NOW,
            outcome_status=OutcomeStatus.INCONCLUSIVE,
            lessons=("No booking occurred.",),
            limitations=("Synthetic prices only.",),
            proposal_id=travel_proposal.proposal_id,
            evidence_ids=(travel_evidence.evidence_id,),
        )

        self.assertEqual(travel_decision.disposition, Disposition.SAVED)
        self.assertEqual(travel_outcome.outcome_status, OutcomeStatus.INCONCLUSIVE)


if __name__ == "__main__":
    unittest.main()
