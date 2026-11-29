import sqlite3
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from shadowpac.archive import Archive, SCHEMA_VERSION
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
    OutcomeRecord,
    ProposalRecord,
)


UTC = timezone.utc


def objective(
    identifier="objective-001",
    status="DRAFT",
    review_interval_days=7,
):
    return Objective(
        objective_id=identifier,
        title=f"Objective {identifier}",
        description="Synthetic objective description.",
        work_type="PROJECT",
        status=status,
        constraints=("Maximum seven days.",),
        success_criteria=("Record synthetic recommendations.",),
        created_at=datetime(2026, 11, 27, 15, 30, tzinfo=UTC),
        target_date=date(2026, 12, 1),
        review_interval_days=review_interval_days,
    )


def create_valid_version_one_database(path):
    connection = sqlite3.connect(str(path))
    connection.execute(
        "CREATE TABLE archive_metadata ("
        "key TEXT NOT NULL PRIMARY KEY, value TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE objectives ("
        "objective_id TEXT NOT NULL PRIMARY KEY,"
        "title TEXT NOT NULL,"
        "description TEXT NOT NULL,"
        "work_type TEXT NOT NULL,"
        "status TEXT NOT NULL,"
        "constraints_json TEXT NOT NULL,"
        "success_criteria_json TEXT NOT NULL,"
        "created_at TEXT NOT NULL,"
        "target_date TEXT,"
        "review_interval_days INTEGER)"
    )
    connection.execute(
        "INSERT INTO archive_metadata (key, value) "
        "VALUES ('schema_version', '1')"
    )
    connection.commit()
    connection.close()


class ArchiveTests(unittest.TestCase):
    def test_module_import_does_not_create_database(self):
        with tempfile.TemporaryDirectory() as directory:
            repository_root = str(Path(__file__).resolve().parents[1])
            environment = os.environ.copy()
            environment["PYTHONPATH"] = repository_root
            subprocess.run(
                [sys.executable, "-c", "import shadowpac.archive"],
                cwd=directory,
                env=environment,
                check=True,
            )
            database_artifacts = [
                path for path in Path(directory).iterdir()
                if path.suffix in (".db", ".sqlite", ".sqlite3")
            ]
            self.assertEqual(database_artifacts, [])

    def test_in_memory_archive_and_objective_lifecycle(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective())

        restored = archive.get_objective("objective-001")
        self.assertEqual(restored, objective())
        archive.close()

        with self.assertRaisesRegex(RuntimeError, "closed"):
            archive.list_objectives()

    def test_close_and_reopen_preserves_objectives(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shadowpac.sqlite3"
            archive = Archive(path)
            archive.insert_objective(objective())
            archive.insert_objective(objective("objective-002", "ACTIVE"))
            archive.close()

            reopened = Archive(path)
            listed = reopened.list_objectives()
            self.assertEqual(
                [item.objective_id for item in listed],
                ["objective-001", "objective-002"],
            )
            reopened.close()

    def test_missing_parent_directory_is_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing" / "archive.sqlite3"
            with self.assertRaisesRegex(ValueError, "parent directory"):
                Archive(path)
            self.assertFalse(path.parent.exists())

    def test_duplicate_identifier_is_rejected(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective())
        with self.assertRaisesRegex(ValueError, "already exists"):
            archive.insert_objective(objective())
        archive.close()

    def test_list_is_deterministic_and_missing_record_is_none(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-b"))
        archive.insert_objective(objective("objective-a"))
        ids = [item.objective_id for item in archive.list_objectives()]
        self.assertEqual(ids, ["objective-a", "objective-b"])
        self.assertIsNone(archive.get_objective("missing"))
        archive.close()

    def test_complete_objective_fields_round_trip(self):
        original = Objective(
            objective_id="objective-full",
            title="Full objective",
            description="Preserve every Objective field.",
            work_type="INITIATIVE",
            status="PAUSED",
            constraints=("Constraint one.", "Constraint two."),
            success_criteria=("Criteria one.", "Criteria two."),
            created_at=datetime(
                2026,
                11,
                27,
                10,
                30,
                tzinfo=timezone.utc,
            ),
            target_date=date(2026, 12, 31),
            review_interval_days=14,
        )
        archive = Archive(":memory:")
        archive.insert_objective(original)
        restored = archive.get_objective(original.objective_id)
        self.assertEqual(restored, original)
        archive.close()

    def test_parameterized_objective_identifier_query(self):
        archive = Archive(":memory:")
        odd = objective("objective-'quote")
        archive.insert_objective(odd)
        self.assertIsNotNone(archive.get_objective("objective-'quote"))
        archive.close()

    def test_foreign_keys_are_enabled_on_connection(self):
        archive = Archive(":memory:")
        connection = archive._require_connection()
        enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        self.assertEqual(enabled, 1)
        archive.close()

    def test_schema_version_is_recorded(self):
        archive = Archive(":memory:")
        connection = archive._require_connection()
        version = connection.execute(
            "SELECT value FROM archive_metadata WHERE key = ?",
            ("schema_version",),
        ).fetchone()[0]
        self.assertEqual(int(version), SCHEMA_VERSION)
        archive.close()

    def test_unsupported_schema_version_is_rejected_without_modification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            connection = sqlite3.connect(str(path))
            connection.execute(
                "CREATE TABLE archive_metadata "
                "(key TEXT NOT NULL PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO archive_metadata (key, value) "
                "VALUES (?, ?)",
                ("schema_version", "999"),
            )
            connection.execute(
                "CREATE TABLE objectives "
                "(objective_id TEXT PRIMARY KEY)"
            )
            connection.commit()
            connection.close()

            with self.assertRaisesRegex(RuntimeError, "Unsupported"):
                Archive(path)

            verification = sqlite3.connect(str(path))
            version = verification.execute(
                "SELECT value FROM archive_metadata WHERE key = ?",
                ("schema_version",),
            ).fetchone()[0]
            verification.close()
            self.assertEqual(version, "999")

    def test_existing_unrecognized_database_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            connection = sqlite3.connect(str(path))
            connection.execute("CREATE TABLE unrelated (id INTEGER)")
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(RuntimeError, "no recognizable"):
                Archive(path)

    def test_malformed_version_one_database_missing_objective_column_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE objectives RENAME TO objectives_old")
            connection.execute(
                "CREATE TABLE objectives ("
                "objective_id TEXT NOT NULL PRIMARY KEY,"
                "title TEXT NOT NULL,"
                "description TEXT NOT NULL,"
                "work_type TEXT NOT NULL,"
                "status TEXT NOT NULL,"
                "constraints_json TEXT NOT NULL,"
                "created_at TEXT NOT NULL,"
                "target_date TEXT,"
                "review_interval_days INTEGER)"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(RuntimeError, "success_criteria_json"):
                Archive(path)

    def test_malformed_version_one_database_incompatible_primary_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE objectives RENAME TO objectives_old")
            connection.execute(
                "CREATE TABLE objectives ("
                "objective_id TEXT NOT NULL,"
                "title TEXT NOT NULL,"
                "description TEXT NOT NULL,"
                "work_type TEXT NOT NULL,"
                "status TEXT NOT NULL,"
                "constraints_json TEXT NOT NULL,"
                "success_criteria_json TEXT NOT NULL,"
                "created_at TEXT NOT NULL,"
                "target_date TEXT,"
                "review_interval_days INTEGER)"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(RuntimeError, "primary-key"):
                Archive(path)

    def test_malformed_version_one_database_incompatible_column_type_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE objectives RENAME TO objectives_old")
            connection.execute(
                "CREATE TABLE objectives ("
                "objective_id TEXT NOT NULL PRIMARY KEY,"
                "title TEXT NOT NULL,"
                "description TEXT NOT NULL,"
                "work_type TEXT NOT NULL,"
                "status TEXT NOT NULL,"
                "constraints_json TEXT NOT NULL,"
                "success_criteria_json TEXT NOT NULL,"
                "created_at TEXT NOT NULL,"
                "target_date TEXT,"
                "review_interval_days TEXT)"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(RuntimeError, "declared type INTEGER"):
                Archive(path)

    def test_incompatible_database_is_preserved_after_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)
            connection = sqlite3.connect(str(path))
            connection.execute(
                "CREATE TABLE sentinel (id INTEGER PRIMARY KEY)"
            )
            connection.execute("INSERT INTO sentinel (id) VALUES (42)")
            connection.execute(
                "ALTER TABLE objectives RENAME TO objectives_old"
            )
            connection.execute(
                "CREATE TABLE objectives (wrong TEXT)"
            )
            connection.commit()
            connection.close()

            with self.assertRaisesRegex(RuntimeError, "missing required"):
                Archive(path)

            verification = sqlite3.connect(str(path))
            sentinel = verification.execute(
                "SELECT id FROM sentinel"
            ).fetchone()[0]
            objectives_columns = verification.execute(
                "PRAGMA table_info(objectives)"
            ).fetchall()
            verification.close()
            self.assertEqual(sentinel, 42)
            self.assertEqual(objectives_columns[0][1], "wrong")

    def test_failed_write_rolls_back_and_existing_record_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.insert_objective(objective("existing"))

            connection = archive._require_connection()
            connection.execute(
                "CREATE TRIGGER reject_blocked_objective "
                "BEFORE INSERT ON objectives "
                "WHEN NEW.objective_id = 'blocked' "
                "BEGIN SELECT RAISE(ABORT, 'blocked insertion'); END"
            )
            with self.assertRaises(RuntimeError):
                archive.insert_objective(objective("blocked"))
            self.assertIsNotNone(archive.get_objective("existing"))
            self.assertIsNone(archive.get_objective("blocked"))

            connection.execute("DROP TRIGGER reject_blocked_objective")
            archive.insert_objective(objective("blocked"))
            self.assertIsNotNone(archive.get_objective("blocked"))
            archive.close()

    def test_malformed_persisted_objective_records_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.insert_objective(objective())
            archive.close()

            connection = sqlite3.connect(str(path))
            connection.execute(
                "UPDATE objectives SET constraints_json = ? "
                "WHERE objective_id = ?",
                ("not-json", "objective-001"),
            )
            connection.commit()
            connection.close()

            reopened = Archive(path)
            with self.assertRaisesRegex(
                RuntimeError,
                "malformed persisted Objective",
            ):
                reopened.get_objective("objective-001")
            reopened.close()

    def test_metadata_missing_value_column_is_rejected_before_query(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            connection = sqlite3.connect(str(path))
            connection.execute(
                "CREATE TABLE archive_metadata "
                "(key TEXT NOT NULL PRIMARY KEY)"
            )
            connection.execute(
                "INSERT INTO archive_metadata (key) "
                "VALUES ('schema_version')"
            )
            connection.execute(
                "CREATE TABLE objectives "
                "(objective_id TEXT NOT NULL PRIMARY KEY)"
            )
            connection.commit()
            connection.close()

            with self.assertRaisesRegex(RuntimeError, "missing required columns"):
                Archive(path)

            verification = sqlite3.connect(str(path))
            metadata_columns = verification.execute(
                "PRAGMA table_info(archive_metadata)"
            ).fetchall()
            verification.close()
            self.assertEqual(
                [column[1] for column in metadata_columns],
                ["key"],
            )

    def test_oversized_review_interval_is_rejected_before_transaction(self):
        archive = Archive(":memory:")
        oversized = objective(
            "oversized",
            review_interval_days=2 ** 63,
        )
        with self.assertRaisesRegex(ValueError, "SQLite INTEGER range"):
            archive.insert_objective(oversized)
        self.assertFalse(archive._require_connection().in_transaction)

        archive.insert_objective(objective("existing"))
        self.assertIsNotNone(archive.get_objective("existing"))
        archive.insert_objective(objective("after-recovery"))
        self.assertIsNotNone(archive.get_objective("after-recovery"))
        archive.close()

    def test_non_sqlite_exception_during_write_rolls_back_transaction(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("existing"))

        with patch.object(
            Archive,
            "_insert_objective_row",
            side_effect=RuntimeError("synthetic write failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "synthetic write failure"):
                archive.insert_objective(objective("blocked"))

        connection = archive._require_connection()
        self.assertFalse(connection.in_transaction)
        self.assertIsNotNone(archive.get_objective("existing"))
        self.assertIsNone(archive.get_objective("blocked"))

        archive.insert_objective(objective("after-recovery"))
        self.assertIsNotNone(archive.get_objective("after-recovery"))
        archive.close()

    def test_new_database_initializes_schema_version_three_legacy_name(self):
        archive = Archive(":memory:")
        connection = archive._require_connection()
        version = connection.execute(
            "SELECT value FROM archive_metadata WHERE key = ?",
            ("schema_version",),
        ).fetchone()[0]
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        self.assertEqual(int(version), 3)
        self.assertIn("delegated_tickets", tables)
        self.assertIn("evidence", tables)
        archive.close()

    def test_version_one_database_requires_explicit_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)
            with self.assertRaisesRegex(RuntimeError, "explicit upgrade"):
                Archive(path)

    def test_explicit_upgrade_preserves_objectives(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)
            connection = sqlite3.connect(str(path))
            original = objective("preserved")
            connection.execute(
                "INSERT INTO objectives ("
                "objective_id, title, description, work_type, status, "
                "constraints_json, success_criteria_json, created_at, "
                "target_date, review_interval_days"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    original.objective_id,
                    original.title,
                    original.description,
                    original.work_type.value,
                    original.status.value,
                    '["Maximum seven days."]',
                    '["Record synthetic recommendations."]',
                    original.created_at.isoformat(),
                    "2026-12-01",
                    7,
                ),
            )
            connection.commit()
            connection.close()

            Archive.upgrade_to_v2(path)
            Archive.upgrade_to_v3(path)
            reopened = Archive(path)
            self.assertIsNotNone(reopened.get_objective("preserved"))
            reopened.close()

    def test_failed_upgrade_rolls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            create_valid_version_one_database(path)

            def fail_after_delegated(connection):
                connection.execute(
                    "CREATE TABLE delegated_tickets ("
                    "ticket_id TEXT NOT NULL PRIMARY KEY)"
                )
                raise RuntimeError("synthetic upgrade failure")

            with patch.object(
                Archive,
                "_create_version_two_tables",
                side_effect=fail_after_delegated,
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "synthetic upgrade failure",
                ):
                    Archive.upgrade_to_v2(path)

            verification = sqlite3.connect(str(path))
            version = verification.execute(
                "SELECT value FROM archive_metadata WHERE key = ?",
                ("schema_version",),
            ).fetchone()[0]
            evidence_table = verification.execute(
                "SELECT 1 FROM sqlite_master "
                "WHERE type = 'table' AND name = 'evidence'"
            ).fetchone()
            delegated_table = verification.execute(
                "SELECT 1 FROM sqlite_master "
                "WHERE type = 'table' AND name = 'delegated_tickets'"
            ).fetchone()
            self.assertEqual(version, "1")
            self.assertIsNone(evidence_table)
            self.assertIsNone(delegated_table)
            verification.close()

    def test_ticket_insertion_retrieval_and_objective_listing(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        for identifier in ("ticket-b", "ticket-a"):
            ticket = DelegatedTicket(
                ticket_id=identifier,
                objective_id="objective-001",
                requested_by="Vanguard",
                task_type=TaskType.RESEARCH,
                instruction="Inspect synthetic capabilities.",
                constraints=("No installation.",),
                expected_output="Synthetic summary.",
                created_at=datetime(
                    2026,
                    11,
                    27,
                    15,
                    30,
                    tzinfo=timezone.utc,
                ),
            )
            archive.insert_delegated_ticket(ticket)

        restored = archive.get_delegated_ticket("ticket-a")
        self.assertEqual(restored.ticket_id, "ticket-a")
        listed = archive.list_delegated_tickets("objective-001")
        self.assertEqual(
            [ticket.ticket_id for ticket in listed],
            ["ticket-a", "ticket-b"],
        )
        archive.close()

    def test_missing_objective_rejects_ticket_insertion(self):
        archive = Archive(":memory:")
        ticket = DelegatedTicket(
            ticket_id="ticket-missing-parent",
            objective_id="missing",
            requested_by="Vanguard",
            task_type="ANALYSIS",
            instruction="Synthetic analysis.",
            constraints=(),
            expected_output="Synthetic result.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        with self.assertRaisesRegex(ValueError, "Parent Objective"):
            archive.insert_delegated_ticket(ticket)
        archive.close()

    def test_duplicate_ticket_identifier_is_rejected(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        ticket = DelegatedTicket(
            ticket_id="ticket-duplicate",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="VALIDATION",
            instruction="Synthetic validation.",
            constraints=(),
            expected_output="Synthetic result.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        archive.insert_delegated_ticket(ticket)
        with self.assertRaisesRegex(ValueError, "already exists"):
            archive.insert_delegated_ticket(ticket)
        archive.close()

    def test_evidence_round_trip_and_ticket_listing(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        ticket = DelegatedTicket(
            ticket_id="ticket-001",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="RESEARCH",
            instruction="Inspect synthetic source metadata.",
            constraints=("No live research.",),
            expected_output="Synthetic evidence.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-b",
            ticket_id="ticket-001",
            summary="Synthetic finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
                retrieved_at=datetime(
                    2026,
                    11,
                    27,
                    tzinfo=timezone.utc,
                ),
                revision="fixture-1",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Not live source evidence.",),
        )
        archive.insert_evidence(evidence)

        restored = archive.get_evidence("evidence-b")
        self.assertEqual(restored, evidence)
        listed = archive.list_evidence("ticket-001")
        self.assertEqual([item.evidence_id for item in listed], ["evidence-b"])
        archive.close()

    def test_missing_ticket_rejects_evidence_insertion(self):
        archive = Archive(":memory:")
        evidence = Evidence(
            evidence_id="evidence-missing",
            ticket_id="missing",
            summary="Synthetic finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic only.",),
        )
        with self.assertRaisesRegex(ValueError, "Parent DelegatedTicket"):
            archive.insert_evidence(evidence)
        archive.close()

    def test_duplicate_evidence_identifier_is_rejected(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        ticket = DelegatedTicket(
            ticket_id="ticket-001",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="VALIDATION",
            instruction="Synthetic validation.",
            constraints=(),
            expected_output="Synthetic result.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-duplicate",
            ticket_id="ticket-001",
            summary="Synthetic finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic only.",),
        )
        archive.insert_evidence(evidence)
        with self.assertRaisesRegex(ValueError, "already exists"):
            archive.insert_evidence(evidence)
        archive.close()

    def test_malformed_persisted_ticket_and_evidence_are_rejected(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        ticket = DelegatedTicket(
            ticket_id="ticket-malformed",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="ANALYSIS",
            instruction="Synthetic analysis.",
            constraints=("No execution.",),
            expected_output="Synthetic result.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-malformed",
            ticket_id="ticket-001",
            summary="Synthetic finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic only.",),
        )
        with self.assertRaises(ValueError):
            archive.insert_evidence(evidence)

        connection = archive._require_connection()
        connection.execute(
            "UPDATE delegated_tickets SET constraints_json = ? "
            "WHERE ticket_id = ?",
            ("not-json", "ticket-malformed"),
        )
        connection.commit()
        with self.assertRaisesRegex(
            RuntimeError,
            "malformed persisted DelegatedTicket",
        ):
            archive.get_delegated_ticket("ticket-malformed")
        archive.close()

    def test_synthetic_end_to_end_objective_ticket_evidence_persistence(self):
        archive = Archive(":memory:")
        original = objective("objective-vanguard")
        archive.insert_objective(original)
        ticket = DelegatedTicket(
            ticket_id="ticket-vanguard",
            objective_id=original.objective_id,
            requested_by="Vanguard",
            task_type=TaskType.VALIDATION,
            instruction="Inspect documented capabilities.",
            constraints=("No installation.",),
            expected_output="Synthetic review.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-vanguard",
            ticket_id=ticket.ticket_id,
            summary="Synthetic improvement finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://vanguard",
                title="Vanguard synthetic fixture",
                revision="fixture-1",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("No live source inspection.",),
        )
        archive.insert_evidence(evidence)

        self.assertEqual(
            archive.get_objective(original.objective_id),
            original,
        )
        self.assertEqual(
            archive.get_delegated_ticket(ticket.ticket_id),
            ticket,
        )
        self.assertEqual(
            archive.get_evidence(evidence.evidence_id),
            evidence,
        )
        archive.close()

    def test_persistence_across_close_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.insert_objective(objective("objective-001"))
            ticket = DelegatedTicket(
                ticket_id="ticket-001",
                objective_id="objective-001",
                requested_by="Vanguard",
                task_type="RESEARCH",
                instruction="Synthetic research.",
                constraints=(),
                expected_output="Synthetic result.",
                created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
            )
            archive.insert_delegated_ticket(ticket)
            evidence = Evidence(
                evidence_id="evidence-001",
                ticket_id="ticket-001",
                summary="Synthetic result.",
                provenance=SourceProvenance(
                    source_type=SourceType.SYNTHETIC,
                    source_ref="synthetic://fixture",
                    title="Synthetic fixture",
                ),
                evidence_level=EvidenceLevel.SYNTHETIC,
                limitations=("Synthetic only.",),
            )
            archive.insert_evidence(evidence)
            archive.close()

            reopened = Archive(path)
            self.assertEqual(
                reopened.get_delegated_ticket("ticket-001"),
                ticket,
            )
            self.assertEqual(
                reopened.get_evidence("evidence-001"),
                evidence,
            )
            reopened.close()

    def test_malformed_persisted_evidence_is_rejected(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        ticket = DelegatedTicket(
            ticket_id="ticket-001",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="VALIDATION",
            instruction="Synthetic validation.",
            constraints=(),
            expected_output="Synthetic result.",
            created_at=datetime(2026, 11, 27, tzinfo=timezone.utc),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-001",
            ticket_id="ticket-001",
            summary="Synthetic result.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic only.",),
        )
        archive.insert_evidence(evidence)
        connection = archive._require_connection()
        connection.execute(
            "UPDATE evidence SET provenance_json = ? "
            "WHERE evidence_id = ?",
            ("not-json", "evidence-001"),
        )
        connection.commit()
        with self.assertRaisesRegex(
            RuntimeError,
            "malformed persisted Evidence",
        ):
            archive.get_evidence("evidence-001")
        archive.close()

    def test_missing_or_incompatible_foreign_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.close()

            connection = sqlite3.connect(str(path))
            connection.execute(
                "ALTER TABLE evidence RENAME TO evidence_old"
            )
            connection.execute(
                "CREATE TABLE evidence ("
                "evidence_id TEXT NOT NULL PRIMARY KEY,"
                "ticket_id TEXT NOT NULL,"
                "summary TEXT NOT NULL,"
                "provenance_json TEXT NOT NULL,"
                "evidence_level TEXT NOT NULL,"
                "limitations_json TEXT NOT NULL)"
            )
            connection.commit()
            connection.close()

            with self.assertRaisesRegex(RuntimeError, "missing the required foreign key"):
                Archive(path)

    def test_reversed_composite_primary_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.close()
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE proposal_evidence RENAME TO proposal_evidence_old")
            connection.execute(
                "CREATE TABLE proposal_evidence ("
                "proposal_id TEXT NOT NULL,"
                "evidence_id TEXT NOT NULL,"
                "position INTEGER NOT NULL,"
                "PRIMARY KEY (position, proposal_id),"
                "FOREIGN KEY (proposal_id) REFERENCES proposals(proposal_id),"
                "FOREIGN KEY (evidence_id) REFERENCES evidence(evidence_id))"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(
                RuntimeError,
                "composite primary-key",
            ):
                Archive(path)

    def test_duplicate_and_unexpected_foreign_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.close()
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE evidence RENAME TO evidence_old")
            connection.execute(
                "CREATE TABLE evidence ("
                "evidence_id TEXT NOT NULL PRIMARY KEY,"
                "ticket_id TEXT NOT NULL,"
                "summary TEXT NOT NULL,"
                "provenance_json TEXT NOT NULL,"
                "evidence_level TEXT NOT NULL,"
                "limitations_json TEXT NOT NULL,"
                "FOREIGN KEY (ticket_id) REFERENCES delegated_tickets(ticket_id),"
                "FOREIGN KEY (ticket_id) REFERENCES delegated_tickets(ticket_id))"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(
                RuntimeError,
                "duplicate foreign-key",
            ):
                Archive(path)

    def test_unexpected_foreign_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.close()
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE archive_metadata RENAME TO archive_metadata_old")
            connection.execute(
                "CREATE TABLE archive_metadata ("
                "key TEXT NOT NULL PRIMARY KEY,"
                "value TEXT NOT NULL,"
                "FOREIGN KEY (value) REFERENCES objectives(objective_id))"
            )
            connection.execute(
                "INSERT INTO archive_metadata (key, value) "
                "VALUES ('schema_version', '3')"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(
                RuntimeError,
                "unexpected foreign-key",
            ):
                Archive(path)

    def test_unsupported_foreign_key_action_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.close()
            connection = sqlite3.connect(str(path))
            connection.execute("ALTER TABLE evidence RENAME TO evidence_old")
            connection.execute(
                "CREATE TABLE evidence ("
                "evidence_id TEXT NOT NULL PRIMARY KEY,"
                "ticket_id TEXT NOT NULL,"
                "summary TEXT NOT NULL,"
                "provenance_json TEXT NOT NULL,"
                "evidence_level TEXT NOT NULL,"
                "limitations_json TEXT NOT NULL,"
                "FOREIGN KEY (ticket_id) "
                "REFERENCES delegated_tickets(ticket_id) "
                "ON UPDATE CASCADE ON DELETE CASCADE)"
            )
            connection.commit()
            connection.close()
            with self.assertRaisesRegex(
                RuntimeError,
                "unsupported.*action|unsupported foreign-key",
            ):
                Archive(path)

    def test_healthy_v3_integrity_inspection(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-integrity"))
        result = archive.inspect_integrity()
        self.assertEqual(result["status"], "healthy")
        self.assertTrue(result["healthy"])
        self.assertEqual(result["violations"], [])
        self.assertEqual(result["failures"], [])
        archive.close()

    def test_inspection_preserves_caller_transaction_and_changes(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-caller"))
        connection = archive._require_connection()
        connection.execute("BEGIN")
        connection.execute(
            "UPDATE objectives SET title = 'Uncommitted title' "
            "WHERE objective_id = 'objective-caller'"
        )

        result = archive.inspect_integrity()

        self.assertEqual(result["status"], "failed")
        self.assertTrue(connection.in_transaction)
        title = connection.execute(
            "SELECT title FROM objectives "
            "WHERE objective_id = 'objective-caller'"
        ).fetchone()[0]
        self.assertEqual(title, "Uncommitted title")
        connection.rollback()
        title = connection.execute(
            "SELECT title FROM objectives "
            "WHERE objective_id = 'objective-caller'"
        ).fetchone()[0]
        self.assertEqual(title, "Objective objective-caller")
        archive.close()

    def test_existing_orphan_is_rejected_during_initialization(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.close()

            connection = sqlite3.connect(str(path))
            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute(
                "INSERT INTO delegated_tickets "
                "(ticket_id, objective_id, requested_by, task_type, "
                "instruction, constraints_json, expected_output, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "orphan-ticket",
                    "missing-objective",
                    "Vanguard",
                    "RESEARCH",
                    "Synthetic.",
                    "[]",
                    "Synthetic.",
                    datetime(2026, 11, 27, tzinfo=UTC).isoformat(),
                ),
            )
            connection.commit()
            connection.close()

            with self.assertRaisesRegex(
                RuntimeError,
                "foreign-key violations",
            ):
                Archive(path)

    def test_invalid_association_positions_are_reported(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-position"))
        ticket = DelegatedTicket(
            ticket_id="ticket-position",
            objective_id="objective-position",
            requested_by="Vanguard",
            task_type="RESEARCH",
            instruction="Synthetic.",
            constraints=(),
            expected_output="Synthetic.",
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-position",
            ticket_id="ticket-position",
            summary="Synthetic.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic.",),
        )
        archive.insert_evidence(evidence)
        proposal = ProposalRecord(
            proposal_id="proposal-position",
            objective_id="objective-position",
            title="Synthetic.",
            summary="Synthetic.",
            proposed_action="No execution.",
            rationale="Synthetic.",
            evidence_ids=("evidence-position",),
            risks=(),
            limitations=("Synthetic.",),
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        archive.insert_proposal(proposal)
        connection = archive._require_connection()
        connection.execute(
            "UPDATE proposal_evidence SET position = 2 "
            "WHERE proposal_id = 'proposal-position'"
        )
        connection.commit()

        result = archive.inspect_integrity()
        self.assertEqual(result["status"], "violations")
        self.assertIn(
            "invalid_proposal_evidence_positions",
            result["violations"],
        )
        archive.close()

    def test_proposal_association_failure_rolls_back_proposal(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-rollback"))
        ticket = DelegatedTicket(
            ticket_id="ticket-rollback",
            objective_id="objective-rollback",
            requested_by="Vanguard",
            task_type="RESEARCH",
            instruction="Synthetic.",
            constraints=(),
            expected_output="Synthetic.",
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-rollback",
            ticket_id="ticket-rollback",
            summary="Synthetic.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic.",),
        )
        archive.insert_evidence(evidence)
        proposal = ProposalRecord(
            proposal_id="proposal-rollback",
            objective_id="objective-rollback",
            title="Synthetic.",
            summary="Synthetic.",
            proposed_action="No execution.",
            rationale="Synthetic.",
            evidence_ids=("evidence-rollback",),
            risks=(),
            limitations=("Synthetic.",),
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        connection = archive._require_connection()
        connection.execute(
            "CREATE TRIGGER reject_proposal_evidence "
            "BEFORE INSERT ON proposal_evidence "
            "BEGIN SELECT RAISE(ABORT, 'association failure'); END"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            archive.insert_proposal(proposal)
        self.assertIsNone(archive.get_proposal("proposal-rollback"))

        connection.execute("DROP TRIGGER reject_proposal_evidence")
        archive.insert_proposal(proposal)
        self.assertIsNotNone(archive.get_proposal("proposal-rollback"))
        archive.close()

    def test_outcome_association_failure_rolls_back_outcome(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-outcome-rollback"))
        ticket = DelegatedTicket(
            ticket_id="ticket-outcome-rollback",
            objective_id="objective-outcome-rollback",
            requested_by="Vanguard",
            task_type="RESEARCH",
            instruction="Synthetic.",
            constraints=(),
            expected_output="Synthetic.",
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-outcome-rollback",
            ticket_id="ticket-outcome-rollback",
            summary="Synthetic.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic.",),
        )
        archive.insert_evidence(evidence)
        outcome = OutcomeRecord(
            outcome_id="outcome-rollback",
            objective_id="objective-outcome-rollback",
            summary="Synthetic.",
            observed_at=datetime(2026, 11, 28, tzinfo=UTC),
            outcome_status="SUCCESS",
            lessons=("Synthetic.",),
            limitations=("Synthetic.",),
            evidence_ids=("evidence-outcome-rollback",),
        )
        connection = archive._require_connection()
        connection.execute(
            "CREATE TRIGGER reject_outcome_evidence "
            "BEFORE INSERT ON outcome_evidence "
            "BEGIN SELECT RAISE(ABORT, 'association failure'); END"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            archive.insert_outcome(outcome)
        self.assertIsNone(archive.get_outcome("outcome-rollback"))
        association_count = connection.execute(
            "SELECT COUNT(*) FROM outcome_evidence "
            "WHERE outcome_id = 'outcome-rollback'"
        ).fetchone()[0]
        self.assertEqual(association_count, 0)

        connection.execute("DROP TRIGGER reject_outcome_evidence")
        archive.insert_outcome(outcome)
        self.assertIsNotNone(archive.get_outcome("outcome-rollback"))
        archive.close()

    def test_new_database_initializes_schema_version_three(self):
        archive = Archive(":memory:")
        connection = archive._require_connection()
        version = connection.execute(
            "SELECT value FROM archive_metadata WHERE key = ?",
            ("schema_version",),
        ).fetchone()[0]
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        self.assertEqual(version, "3")
        self.assertTrue({
            "proposals",
            "decisions",
            "outcomes",
            "proposal_evidence",
            "outcome_evidence",
        }.issubset(tables))
        archive.close()

    def test_explicit_v2_to_v3_upgrade_preserves_existing_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.insert_objective(objective("objective-preserved"))
            ticket = DelegatedTicket(
                ticket_id="ticket-preserved",
                objective_id="objective-preserved",
                requested_by="Vanguard",
                task_type="RESEARCH",
                instruction="Synthetic.",
                constraints=(),
                expected_output="Synthetic.",
                created_at=datetime(2026, 11, 27, tzinfo=UTC),
            )
            archive.insert_delegated_ticket(ticket)
            evidence = Evidence(
                evidence_id="evidence-preserved",
                ticket_id="ticket-preserved",
                summary="Synthetic.",
                provenance=SourceProvenance(
                    source_type=SourceType.SYNTHETIC,
                    source_ref="synthetic://fixture",
                    title="Synthetic fixture",
                ),
                evidence_level=EvidenceLevel.SYNTHETIC,
                limitations=("Synthetic.",),
            )
            archive.insert_evidence(evidence)
            archive.close()

            connection = sqlite3.connect(str(path))
            connection.execute(
                "UPDATE archive_metadata SET value = '2' "
                "WHERE key = 'schema_version'"
            )
            connection.execute("DROP TABLE proposal_evidence")
            connection.execute("DROP TABLE outcome_evidence")
            connection.execute("DROP TABLE outcomes")
            connection.execute("DROP TABLE decisions")
            connection.execute("DROP TABLE proposals")
            connection.commit()
            connection.close()

            Archive.upgrade_to_v3(path)
            reopened = Archive(path)
            self.assertEqual(
                reopened._require_connection().execute(
                    "SELECT value FROM archive_metadata WHERE key = 'schema_version'"
                ).fetchone()[0],
                "3",
            )
            reopened._require_connection()
            self.assertEqual(
                reopened.get_objective("objective-preserved").objective_id,
                "objective-preserved",
            )
            self.assertEqual(
                reopened.get_delegated_ticket("ticket-preserved"),
                ticket,
            )
            self.assertEqual(
                reopened.get_evidence("evidence-preserved"),
                evidence,
            )
            reopened.close()

    def test_failed_v3_upgrade_rolls_back_and_later_succeeds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite3"
            archive = Archive(path)
            archive.insert_objective(objective("objective-v3-rollback"))
            archive.close()

            connection = sqlite3.connect(str(path))
            connection.execute(
                "UPDATE archive_metadata SET value = '2' "
                "WHERE key = 'schema_version'"
            )
            connection.execute("DROP TABLE outcome_evidence")
            connection.execute("DROP TABLE proposal_evidence")
            connection.execute("DROP TABLE outcomes")
            connection.execute("DROP TABLE decisions")
            connection.execute("DROP TABLE proposals")
            connection.commit()
            connection.close()

            def fail_after_proposals(connection):
                connection.execute(
                    "CREATE TABLE proposals "
                    "(proposal_id TEXT NOT NULL PRIMARY KEY)"
                )
                raise RuntimeError("synthetic v3 upgrade failure")

            with patch.object(
                Archive,
                "_create_version_three_tables",
                side_effect=fail_after_proposals,
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "synthetic v3 upgrade failure",
                ):
                    Archive.upgrade_to_v3(path)

            verification = sqlite3.connect(str(path))
            version = verification.execute(
                "SELECT value FROM archive_metadata WHERE key = 'schema_version'"
            ).fetchone()[0]
            objective_count = verification.execute(
                "SELECT COUNT(*) FROM objectives "
                "WHERE objective_id = 'objective-v3-rollback'"
            ).fetchone()[0]
            partial_tables = [
                name for (name,) in verification.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' "
                    "AND name IN ('proposals','decisions','outcomes',"
                    "'proposal_evidence','outcome_evidence')"
                ).fetchall()
            ]
            verification.close()
            self.assertEqual(version, "2")
            self.assertEqual(objective_count, 1)
            self.assertEqual(partial_tables, [])

            Archive.upgrade_to_v3(path)
            reopened = Archive(path)
            self.assertIsNotNone(
                reopened.get_objective("objective-v3-rollback")
            )
            reopened.close()

    def test_proposal_decision_outcome_persistence(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-001"))
        ticket = DelegatedTicket(
            ticket_id="ticket-001",
            objective_id="objective-001",
            requested_by="Vanguard",
            task_type="VALIDATION",
            instruction="Synthetic validation.",
            constraints=(),
            expected_output="Synthetic evidence.",
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-b",
            ticket_id="ticket-001",
            summary="Synthetic finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic only.",),
        )
        archive.insert_evidence(evidence)

        proposal = ProposalRecord(
            proposal_id="proposal-001",
            objective_id="objective-001",
            title="Synthetic proposal",
            summary="Preserve the proposal.",
            proposed_action="Isolated future evaluation.",
            rationale="Synthetic rationale.",
            evidence_ids=("evidence-b", "evidence-b"),
            risks=("Maintenance.",),
            limitations=("No live execution.",),
            created_at=datetime(2026, 11, 27, 16, tzinfo=UTC),
            estimated_cost=CostEstimate(
                amount=Decimal("12.50"),
                currency="USD",
                basis="Synthetic estimate",
            ),
            estimated_effort="Two hours.",
            target_date=date(2026, 12, 1),
        )
        archive.insert_proposal(proposal)
        restored_proposal = archive.get_proposal("proposal-001")
        self.assertEqual(restored_proposal, proposal)
        self.assertEqual(
            [item.proposal_id for item in archive.list_proposals("objective-001")],
            ["proposal-001"],
        )

        first = DecisionRecord(
            decision_id="decision-b",
            proposal_id="proposal-001",
            disposition="APPROVED",
            decided_by="human-sovereign",
            decided_at=datetime(2026, 11, 27, 17, tzinfo=UTC),
            notes="Recorded only.",
        )
        second = DecisionRecord(
            decision_id="decision-a",
            proposal_id="proposal-001",
            disposition="SAVED",
            decided_by="human-sovereign",
            decided_at=datetime(2026, 11, 27, 17, tzinfo=UTC),
        )
        archive.insert_decision(first)
        archive.insert_decision(second)
        self.assertEqual(
            [item.decision_id for item in archive.list_decisions("proposal-001")],
            ["decision-a", "decision-b"],
        )

        outcome = OutcomeRecord(
            outcome_id="outcome-001",
            objective_id="objective-001",
            summary="Synthetic outcome.",
            observed_at=datetime(2026, 11, 28, tzinfo=UTC),
            outcome_status="SUCCESS",
            lessons=("Record lessons.",),
            limitations=("Synthetic only.",),
            proposal_id="proposal-001",
            evidence_ids=("evidence-b",),
            actual_cost=CostEstimate(
                amount=Decimal("0"),
                currency="USD",
                basis="Synthetic actual",
            ),
        )
        archive.insert_outcome(outcome)
        self.assertEqual(archive.get_outcome("outcome-001"), outcome)
        archive.close()

    def test_complete_lifecycle_close_reopen_and_integrity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lifecycle.sqlite3"
            archive = Archive(path)
            original_objective = objective("objective-lifecycle")
            archive.insert_objective(original_objective)
            ticket = DelegatedTicket(
                ticket_id="ticket-lifecycle",
                objective_id="objective-lifecycle",
                requested_by="Vanguard",
                task_type="VALIDATION",
                instruction="Synthetic lifecycle.",
                constraints=(),
                expected_output="Synthetic result.",
                created_at=datetime(2026, 11, 27, tzinfo=UTC),
            )
            archive.insert_delegated_ticket(ticket)
            evidence = Evidence(
                evidence_id="evidence-lifecycle",
                ticket_id="ticket-lifecycle",
                summary="Synthetic finding.",
                provenance=SourceProvenance(
                    source_type=SourceType.SYNTHETIC,
                    source_ref="synthetic://lifecycle",
                    title="Synthetic lifecycle fixture",
                ),
                evidence_level=EvidenceLevel.SYNTHETIC,
                limitations=("Synthetic only.",),
            )
            archive.insert_evidence(evidence)
            proposal = ProposalRecord(
                proposal_id="proposal-lifecycle",
                objective_id="objective-lifecycle",
                title="Lifecycle proposal",
                summary="Synthetic proposal.",
                proposed_action="No execution.",
                rationale="Synthetic rationale.",
                evidence_ids=("evidence-lifecycle", "evidence-lifecycle"),
                risks=("Synthetic risk.",),
                limitations=("Synthetic only.",),
                created_at=datetime(2026, 11, 27, 15, tzinfo=UTC),
                estimated_cost=CostEstimate(
                    amount=Decimal("0"),
                    currency="USD",
                    basis="Synthetic estimate",
                ),
            )
            archive.insert_proposal(proposal)
            decision = DecisionRecord(
                decision_id="decision-lifecycle",
                proposal_id="proposal-lifecycle",
                disposition="APPROVED",
                decided_by="human-sovereign",
                decided_at=datetime(2026, 11, 27, 16, tzinfo=UTC),
                notes="Recorded without execution.",
            )
            archive.insert_decision(decision)
            outcome = OutcomeRecord(
                outcome_id="outcome-lifecycle",
                objective_id="objective-lifecycle",
                summary="Synthetic outcome.",
                observed_at=datetime(2026, 11, 28, tzinfo=UTC),
                outcome_status="SUCCESS",
                lessons=("Synthetic lesson.",),
                limitations=("Synthetic only.",),
                proposal_id="proposal-lifecycle",
                evidence_ids=("evidence-lifecycle", "evidence-lifecycle"),
                actual_cost=None,
            )
            archive.insert_outcome(outcome)
            archive.close()

            reopened = Archive(path)
            self.assertEqual(
                reopened.get_objective("objective-lifecycle"),
                original_objective,
            )
            self.assertEqual(
                reopened.get_delegated_ticket("ticket-lifecycle"),
                ticket,
            )
            self.assertEqual(
                reopened.get_evidence("evidence-lifecycle"),
                evidence,
            )
            self.assertEqual(
                reopened.get_proposal("proposal-lifecycle"),
                proposal,
            )
            self.assertEqual(
                reopened.get_decision("decision-lifecycle"),
                decision,
            )
            self.assertEqual(
                reopened.get_outcome("outcome-lifecycle"),
                outcome,
            )
            self.assertTrue(reopened.inspect_integrity()["healthy"])
            reopened.close()

    def test_missing_and_cross_objective_v3_references_are_rejected(self):
        archive = Archive(":memory:")
        archive.insert_objective(objective("objective-a"))
        archive.insert_objective(objective("objective-b"))
        ticket = DelegatedTicket(
            ticket_id="ticket-a",
            objective_id="objective-a",
            requested_by="Vanguard",
            task_type="RESEARCH",
            instruction="Synthetic research.",
            constraints=(),
            expected_output="Synthetic evidence.",
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        archive.insert_delegated_ticket(ticket)
        evidence = Evidence(
            evidence_id="evidence-a",
            ticket_id="ticket-a",
            summary="Synthetic finding.",
            provenance=SourceProvenance(
                source_type=SourceType.SYNTHETIC,
                source_ref="synthetic://fixture",
                title="Synthetic fixture",
            ),
            evidence_level=EvidenceLevel.SYNTHETIC,
            limitations=("Synthetic only.",),
        )
        archive.insert_evidence(evidence)

        missing = ProposalRecord(
            proposal_id="proposal-missing",
            objective_id="objective-b",
            title="Missing evidence",
            summary="Synthetic.",
            proposed_action="No execution.",
            rationale="Synthetic.",
            evidence_ids=("missing",),
            risks=(),
            limitations=("Synthetic.",),
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        with self.assertRaisesRegex(ValueError, "does not exist"):
            archive.insert_proposal(missing)

        cross_objective = ProposalRecord(
            proposal_id="proposal-cross",
            objective_id="objective-b",
            title="Cross-objective evidence",
            summary="Synthetic.",
            proposed_action="No execution.",
            rationale="Synthetic.",
            evidence_ids=("evidence-a",),
            risks=(),
            limitations=("Synthetic.",),
            created_at=datetime(2026, 11, 27, tzinfo=UTC),
        )
        with self.assertRaisesRegex(ValueError, "different Objective"):
            archive.insert_proposal(cross_objective)
        archive.close()
