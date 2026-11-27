import sqlite3
import os
import subprocess
import sys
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
