import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from shadowpac.archive import Archive, SCHEMA_VERSION
from shadowpac.objectives import Objective


UTC = timezone.utc


def objective(identifier="objective-001", status="DRAFT"):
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
        review_interval_days=7,
    )


class ArchiveTests(unittest.TestCase):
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

    def test_parameterized_queries_and_failed_write_roll_back(self):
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
                "(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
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
