import json
import sqlite3
from pathlib import Path
from typing import List, Optional, Union

from .objectives import Objective, ObjectiveStatus
from .delegation import DelegatedTicket, Evidence, SourceProvenance
from .records import (
    DecisionRecord,
    OutcomeRecord,
    ProposalRecord,
)


SCHEMA_VERSION = 3
SQLITE_INTEGER_MIN = -(2 ** 63)
SQLITE_INTEGER_MAX = 2 ** 63 - 1


_METADATA_COLUMNS = {
    "key": ("TEXT", True, True),
    "value": ("TEXT", False, True),
}

_OBJECTIVE_COLUMNS = {
    "objective_id": ("TEXT", True, True),
    "title": ("TEXT", False, True),
    "description": ("TEXT", False, True),
    "work_type": ("TEXT", False, True),
    "status": ("TEXT", False, True),
    "constraints_json": ("TEXT", False, True),
    "success_criteria_json": ("TEXT", False, True),
    "created_at": ("TEXT", False, True),
    "target_date": ("TEXT", False, False),
    "review_interval_days": ("INTEGER", False, False),
}

_DELEGATED_TICKET_COLUMNS = {
    "ticket_id": ("TEXT", True, True),
    "objective_id": ("TEXT", False, True),
    "requested_by": ("TEXT", False, True),
    "task_type": ("TEXT", False, True),
    "instruction": ("TEXT", False, True),
    "constraints_json": ("TEXT", False, True),
    "expected_output": ("TEXT", False, True),
    "created_at": ("TEXT", False, True),
}

_EVIDENCE_COLUMNS = {
    "evidence_id": ("TEXT", True, True),
    "ticket_id": ("TEXT", False, True),
    "summary": ("TEXT", False, True),
    "provenance_json": ("TEXT", False, True),
    "evidence_level": ("TEXT", False, True),
    "limitations_json": ("TEXT", False, True),
}

_PROPOSAL_COLUMNS = {
    "proposal_id": ("TEXT", True, True),
    "objective_id": ("TEXT", False, True),
    "title": ("TEXT", False, True),
    "summary": ("TEXT", False, True),
    "proposed_action": ("TEXT", False, True),
    "rationale": ("TEXT", False, True),
    "risks_json": ("TEXT", False, True),
    "limitations_json": ("TEXT", False, True),
    "created_at": ("TEXT", False, True),
    "estimated_cost_json": ("TEXT", False, False),
    "estimated_effort": ("TEXT", False, False),
    "target_date": ("TEXT", False, False),
}

_DECISION_COLUMNS = {
    "decision_id": ("TEXT", True, True),
    "proposal_id": ("TEXT", False, True),
    "disposition": ("TEXT", False, True),
    "decided_by": ("TEXT", False, True),
    "decided_at": ("TEXT", False, True),
    "notes": ("TEXT", False, False),
}

_OUTCOME_COLUMNS = {
    "outcome_id": ("TEXT", True, True),
    "objective_id": ("TEXT", False, True),
    "summary": ("TEXT", False, True),
    "observed_at": ("TEXT", False, True),
    "outcome_status": ("TEXT", False, True),
    "lessons_json": ("TEXT", False, True),
    "limitations_json": ("TEXT", False, True),
    "proposal_id": ("TEXT", False, False),
    "actual_cost_json": ("TEXT", False, False),
}

_PROPOSAL_EVIDENCE_COLUMNS = {
    "proposal_id": ("TEXT", True, True),
    "evidence_id": ("TEXT", False, True),
    "position": ("INTEGER", True, True),
}

_OUTCOME_EVIDENCE_COLUMNS = {
    "outcome_id": ("TEXT", True, True),
    "evidence_id": ("TEXT", False, True),
    "position": ("INTEGER", True, True),
}


def _validate_table_schema(
    connection: sqlite3.Connection,
    table_name: str,
    expected_columns: dict,
) -> None:
    table_rows = connection.execute(
        f"PRAGMA table_info({table_name})"
    ).fetchall()
    if not table_rows:
        raise RuntimeError(
            f"Archive table {table_name} is missing or malformed."
        )

    columns = {
        row[1]: {
            "type": str(row[2]).upper(),
            "not_null": bool(row[3]),
            "primary_key": bool(row[5]),
        }
        for row in table_rows
    }

    missing = set(expected_columns) - set(columns)
    if missing:
        raise RuntimeError(
            f"Archive table {table_name} is missing required columns: "
            + ", ".join(sorted(missing))
            + "."
        )

    unexpected = set(columns) - set(expected_columns)
    if unexpected:
        raise RuntimeError(
            f"Archive table {table_name} contains unsupported columns: "
            + ", ".join(sorted(unexpected))
            + "."
        )

    for column_name, (expected_type, expected_pk, expected_not_null) in expected_columns.items():
        column = columns[column_name]
        if column["type"] != expected_type:
            raise RuntimeError(
                f"Archive table {table_name} column {column_name} "
                f"must use declared type {expected_type}, got "
                f"{column['type'] or 'no type'}."
            )
        if column["primary_key"] != expected_pk:
            raise RuntimeError(
                f"Archive table {table_name} column {column_name} "
                "has an incompatible primary-key definition."
            )
        if column["not_null"] != expected_not_null:
            raise RuntimeError(
                f"Archive table {table_name} column {column_name} "
                "has an incompatible NOT NULL constraint."
            )


def _validate_foreign_key(
    connection: sqlite3.Connection,
    table_name: str,
    from_column: str,
    referenced_table: str,
    to_column: str,
) -> None:
    rows = connection.execute(
        f"PRAGMA foreign_key_list({table_name})"
    ).fetchall()
    matching = [
        row for row in rows
        if (
            row[2] == referenced_table
            and row[3] == from_column
            and row[4] == to_column
        )
    ]
    if not matching:
        raise RuntimeError(
            f"Archive table {table_name} is missing the required "
            f"foreign key {from_column} -> "
            f"{referenced_table}.{to_column}."
        )
    if len(matching) > 1:
        raise RuntimeError(
            f"Archive table {table_name} contains duplicate "
            f"foreign-key definitions for {from_column}."
        )
    row = matching[0]
    on_update = str(row[5]).upper()
    on_delete = str(row[6]).upper()
    if on_update not in ("NO ACTION", "RESTRICT"):
        raise RuntimeError(
            f"Archive table {table_name} has an unsupported "
            f"ON UPDATE action for {from_column}."
        )
    if on_delete not in ("NO ACTION", "RESTRICT"):
        raise RuntimeError(
            f"Archive table {table_name} has an unsupported "
            f"ON DELETE action for {from_column}."
        )


def _validate_foreign_keys(
    connection: sqlite3.Connection,
    table_name: str,
    expected: set,
) -> None:
    rows = connection.execute(
        f"PRAGMA foreign_key_list({table_name})"
    ).fetchall()
    actual = []
    for row in rows:
        on_update = str(row[5]).upper()
        on_delete = str(row[6]).upper()
        if on_update not in ("NO ACTION", "RESTRICT"):
            raise RuntimeError(
                f"Archive table {table_name} has an unsupported "
                f"ON UPDATE action for {row[3]}."
            )
        if on_delete not in ("NO ACTION", "RESTRICT"):
            raise RuntimeError(
                f"Archive table {table_name} has an unsupported "
                f"ON DELETE action for {row[3]}."
            )
        actual.append(
            (row[3], row[2], row[4], on_update, on_delete)
        )
    normalized_expected = {
        (
            item[0],
            item[1],
            item[2],
            "NO ACTION" if item[3] in ("NO ACTION", "RESTRICT") else item[3],
            "NO ACTION" if item[4] in ("NO ACTION", "RESTRICT") else item[4],
        )
        for item in expected
    }
    canonical_actual = [
        (
            item[0],
            item[1],
            item[2],
            "NO ACTION",
            "NO ACTION",
        )
        for item in actual
    ]
    if len(actual) != len(set(actual)):
        raise RuntimeError(
            f"Archive table {table_name} contains duplicate "
            "foreign-key definitions."
        )
    if set(canonical_actual) != normalized_expected:
        raise RuntimeError(
            f"Archive table {table_name} has missing or unexpected "
            "foreign-key relationships."
        )


def _foreign_key_violations(
    connection: sqlite3.Connection,
) -> List[tuple]:
    return [
        tuple(row)
        for row in connection.execute("PRAGMA foreign_key_check").fetchall()
    ]


def _validate_composite_primary_key(
    connection: sqlite3.Connection,
    table_name: str,
    expected_columns: tuple,
) -> None:
    rows = connection.execute(
        f"PRAGMA table_info({table_name})"
    ).fetchall()
    actual = tuple(
        row[1]
        for row in sorted(
            (row for row in rows if row[5] > 0),
            key=lambda row: row[5],
        )
    )
    if actual != expected_columns:
        raise RuntimeError(
            f"Archive table {table_name} has an incompatible "
            "composite primary-key definition."
        )


def _validate_no_foreign_keys(
    connection: sqlite3.Connection,
    table_name: str,
) -> None:
    rows = connection.execute(
        f"PRAGMA foreign_key_list({table_name})"
    ).fetchall()
    if rows:
        raise RuntimeError(
            f"Archive table {table_name} has unexpected "
            "foreign-key relationships."
        )


class Archive:
    @classmethod
    def upgrade_to_v2(cls, database_path: Union[str, Path]) -> None:
        """Explicitly upgrade a validated version-1 Archive database."""
        if not isinstance(database_path, (str, Path)):
            raise ValueError("database_path must be a string or Path.")
        if isinstance(database_path, str):
            if not database_path or database_path == ":memory:":
                raise ValueError("upgrade_to_v2 requires a file database path.")
            path = Path(database_path).expanduser()
        else:
            path = database_path.expanduser()
        if not path.is_absolute():
            path = path.resolve()
        if not path.exists():
            raise RuntimeError("Archive database file does not exist.")
        if not path.is_file():
            raise RuntimeError("Archive database path is not a file.")

        connection = sqlite3.connect(str(path))
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                tables = {
                    row[0] for row in connection.execute(
                        "SELECT name FROM sqlite_master "
                        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                    ).fetchall()
                }
                if "archive_metadata" not in tables:
                    raise RuntimeError(
                        "Existing database has no recognizable Archive schema."
                    )
                _validate_table_schema(
                    connection,
                    "archive_metadata",
                    _METADATA_COLUMNS,
                )
                if "objectives" not in tables:
                    raise RuntimeError(
                        "Archive metadata exists but the objectives schema is missing."
                    )
                _validate_table_schema(
                    connection,
                    "objectives",
                    _OBJECTIVE_COLUMNS,
                )
                row = connection.execute(
                    "SELECT value FROM archive_metadata "
                    "WHERE key = ?",
                    ("schema_version",),
                ).fetchone()
                if row is None:
                    raise RuntimeError("Archive schema version is missing.")
                try:
                    stored_version = int(row[0])
                except (TypeError, ValueError) as error:
                    raise RuntimeError(
                        "Archive schema version is invalid."
                    ) from error
                if stored_version != 1:
                    raise RuntimeError(
                        "Explicit Archive upgrade requires schema version 1 "
                        f"(found {stored_version})."
                    )
                violations = _foreign_key_violations(connection)
                if violations:
                    raise RuntimeError(
                        "Archive contains existing foreign-key violations."
                    )
                cls._create_version_two_tables(connection)
                connection.execute(
                    "UPDATE archive_metadata "
                    "SET value = ? WHERE key = ?",
                    ("2", "schema_version"),
                )
                cls._validate_version_two_schema(connection)
                violations = _foreign_key_violations(connection)
                if violations:
                    raise RuntimeError(
                        "Archive upgrade would leave foreign-key violations."
                    )
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        finally:
            connection.close()

    @staticmethod
    def _create_version_two_schema(
        connection: sqlite3.Connection,
    ) -> None:
        # Version-1 databases use this function only through explicit upgrade.
        connection.execute(
            "CREATE TABLE archive_metadata ("
            "key TEXT NOT NULL PRIMARY KEY,"
            "value TEXT NOT NULL"
            ")"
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
            "review_interval_days INTEGER"
            ")"
        )
        Archive._create_version_two_tables(connection)
        connection.execute(
            "INSERT INTO archive_metadata (key, value) "
            "VALUES (?, ?)",
            ("schema_version", "2"),
        )

    @staticmethod
    def _create_version_three_schema(
        connection: sqlite3.Connection,
    ) -> None:
        connection.execute(
            "CREATE TABLE archive_metadata ("
            "key TEXT NOT NULL PRIMARY KEY,"
            "value TEXT NOT NULL"
            ")"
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
            "review_interval_days INTEGER"
            ")"
        )
        Archive._create_version_two_tables(connection)
        Archive._create_version_three_tables(connection)
        connection.execute(
            "INSERT INTO archive_metadata (key, value) "
            "VALUES (?, ?)",
            ("schema_version", "3"),
        )

    @staticmethod
    def _create_version_two_tables(
        connection: sqlite3.Connection,
    ) -> None:
        connection.execute(
            "CREATE TABLE delegated_tickets ("
            "ticket_id TEXT NOT NULL PRIMARY KEY,"
            "objective_id TEXT NOT NULL,"
            "requested_by TEXT NOT NULL,"
            "task_type TEXT NOT NULL,"
            "instruction TEXT NOT NULL,"
            "constraints_json TEXT NOT NULL,"
            "expected_output TEXT NOT NULL,"
            "created_at TEXT NOT NULL,"
            "FOREIGN KEY (objective_id) "
            "REFERENCES objectives(objective_id)"
            ")"
        )
        connection.execute(
            "CREATE TABLE evidence ("
            "evidence_id TEXT NOT NULL PRIMARY KEY,"
            "ticket_id TEXT NOT NULL,"
            "summary TEXT NOT NULL,"
            "provenance_json TEXT NOT NULL,"
            "evidence_level TEXT NOT NULL,"
            "limitations_json TEXT NOT NULL,"
            "FOREIGN KEY (ticket_id) "
            "REFERENCES delegated_tickets(ticket_id)"
            ")"
        )

    @staticmethod
    def _validate_version_two_schema(
        connection: sqlite3.Connection,
    ) -> None:
        _validate_table_schema(
            connection,
            "archive_metadata",
            _METADATA_COLUMNS,
        )
        _validate_table_schema(
            connection,
            "objectives",
            _OBJECTIVE_COLUMNS,
        )
        _validate_table_schema(
            connection,
            "delegated_tickets",
            _DELEGATED_TICKET_COLUMNS,
        )
        _validate_table_schema(
            connection,
            "evidence",
            _EVIDENCE_COLUMNS,
        )
        _validate_foreign_key(
            connection,
            "delegated_tickets",
            "objective_id",
            "objectives",
            "objective_id",
        )
        _validate_foreign_key(
            connection,
            "evidence",
            "ticket_id",
            "delegated_tickets",
            "ticket_id",
        )
        _validate_foreign_keys(
            connection,
            "delegated_tickets",
            {
                ("objective_id", "objectives", "objective_id", "NO ACTION", "NO ACTION"),
            },
        )
        _validate_foreign_keys(
            connection,
            "evidence",
            {
                ("ticket_id", "delegated_tickets", "ticket_id", "NO ACTION", "NO ACTION"),
            },
        )

    @classmethod
    def upgrade_to_v3(cls, database_path: Union[str, Path]) -> None:
        """Explicitly upgrade a validated version-2 Archive database."""
        if not isinstance(database_path, (str, Path)):
            raise ValueError("database_path must be a string or Path.")
        if isinstance(database_path, str):
            if not database_path or database_path == ":memory:":
                raise ValueError("upgrade_to_v3 requires a file database path.")
            path = Path(database_path).expanduser()
        else:
            path = database_path.expanduser()
        if not path.is_absolute():
            path = path.resolve()
        if not path.exists():
            raise RuntimeError("Archive database file does not exist.")
        if not path.is_file():
            raise RuntimeError("Archive database path is not a file.")

        connection = sqlite3.connect(str(path))
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                cls._validate_upgrade_metadata(connection, 2)
                cls._validate_version_two_schema(connection)
                violations = _foreign_key_violations(connection)
                if violations:
                    raise RuntimeError(
                        "Archive contains existing foreign-key violations."
                    )
                cls._create_version_three_tables(connection)
                connection.execute(
                    "UPDATE archive_metadata "
                    "SET value = ? WHERE key = ?",
                    ("3", "schema_version"),
                )
                cls._validate_version_three_schema(connection)
                violations = _foreign_key_violations(connection)
                if violations:
                    raise RuntimeError(
                        "Archive upgrade would leave foreign-key violations."
                    )
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        finally:
            connection.close()

    @staticmethod
    def _validate_upgrade_metadata(
        connection: sqlite3.Connection,
        required_version: int,
    ) -> None:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        if "archive_metadata" not in tables:
            raise RuntimeError(
                "Existing database has no recognizable Archive schema."
            )
        _validate_table_schema(
            connection,
            "archive_metadata",
            _METADATA_COLUMNS,
        )
        if "objectives" not in tables:
            raise RuntimeError(
                "Archive metadata exists but the objectives schema is missing."
            )
        row = connection.execute(
            "SELECT value FROM archive_metadata WHERE key = ?",
            ("schema_version",),
        ).fetchone()
        if row is None:
            raise RuntimeError("Archive schema version is missing.")
        try:
            stored_version = int(row[0])
        except (TypeError, ValueError) as error:
            raise RuntimeError("Archive schema version is invalid.") from error
        if stored_version != required_version:
            raise RuntimeError(
                f"Explicit Archive upgrade requires schema version "
                f"{required_version} (found {stored_version})."
            )

    @staticmethod
    def _create_version_three_tables(
        connection: sqlite3.Connection,
    ) -> None:
        connection.execute(
            "CREATE TABLE proposals ("
            "proposal_id TEXT NOT NULL PRIMARY KEY,"
            "objective_id TEXT NOT NULL,"
            "title TEXT NOT NULL,"
            "summary TEXT NOT NULL,"
            "proposed_action TEXT NOT NULL,"
            "rationale TEXT NOT NULL,"
            "risks_json TEXT NOT NULL,"
            "limitations_json TEXT NOT NULL,"
            "created_at TEXT NOT NULL,"
            "estimated_cost_json TEXT,"
            "estimated_effort TEXT,"
            "target_date TEXT,"
            "FOREIGN KEY (objective_id) "
            "REFERENCES objectives(objective_id)"
            ")"
        )
        connection.execute(
            "CREATE TABLE decisions ("
            "decision_id TEXT NOT NULL PRIMARY KEY,"
            "proposal_id TEXT NOT NULL,"
            "disposition TEXT NOT NULL,"
            "decided_by TEXT NOT NULL,"
            "decided_at TEXT NOT NULL,"
            "notes TEXT,"
            "FOREIGN KEY (proposal_id) "
            "REFERENCES proposals(proposal_id)"
            ")"
        )
        connection.execute(
            "CREATE TABLE outcomes ("
            "outcome_id TEXT NOT NULL PRIMARY KEY,"
            "objective_id TEXT NOT NULL,"
            "summary TEXT NOT NULL,"
            "observed_at TEXT NOT NULL,"
            "outcome_status TEXT NOT NULL,"
            "lessons_json TEXT NOT NULL,"
            "limitations_json TEXT NOT NULL,"
            "proposal_id TEXT,"
            "actual_cost_json TEXT,"
            "FOREIGN KEY (objective_id) "
            "REFERENCES objectives(objective_id),"
            "FOREIGN KEY (proposal_id) "
            "REFERENCES proposals(proposal_id)"
            ")"
        )
        connection.execute(
            "CREATE TABLE proposal_evidence ("
            "proposal_id TEXT NOT NULL,"
            "evidence_id TEXT NOT NULL,"
            "position INTEGER NOT NULL,"
            "PRIMARY KEY (proposal_id, position),"
            "FOREIGN KEY (proposal_id) "
            "REFERENCES proposals(proposal_id),"
            "FOREIGN KEY (evidence_id) "
            "REFERENCES evidence(evidence_id)"
            ")"
        )
        connection.execute(
            "CREATE TABLE outcome_evidence ("
            "outcome_id TEXT NOT NULL,"
            "evidence_id TEXT NOT NULL,"
            "position INTEGER NOT NULL,"
            "PRIMARY KEY (outcome_id, position),"
            "FOREIGN KEY (outcome_id) "
            "REFERENCES outcomes(outcome_id),"
            "FOREIGN KEY (evidence_id) "
            "REFERENCES evidence(evidence_id)"
            ")"
        )

    @staticmethod
    def _validate_version_three_schema(
        connection: sqlite3.Connection,
    ) -> None:
        cls = Archive
        cls._validate_version_two_schema(connection)
        _validate_table_schema(connection, "proposals", _PROPOSAL_COLUMNS)
        _validate_table_schema(connection, "decisions", _DECISION_COLUMNS)
        _validate_table_schema(connection, "outcomes", _OUTCOME_COLUMNS)
        _validate_table_schema(
            connection,
            "proposal_evidence",
            _PROPOSAL_EVIDENCE_COLUMNS,
        )
        _validate_table_schema(
            connection,
            "outcome_evidence",
            _OUTCOME_EVIDENCE_COLUMNS,
        )
        _validate_composite_primary_key(
            connection,
            "proposal_evidence",
            ("proposal_id", "position"),
        )
        _validate_composite_primary_key(
            connection,
            "outcome_evidence",
            ("outcome_id", "position"),
        )
        _validate_no_foreign_keys(connection, "archive_metadata")
        _validate_no_foreign_keys(connection, "objectives")
        _validate_foreign_keys(
            connection,
            "proposals",
            {("objective_id", "objectives", "objective_id", "NO ACTION", "NO ACTION")},
        )
        _validate_foreign_keys(
            connection,
            "decisions",
            {("proposal_id", "proposals", "proposal_id", "NO ACTION", "NO ACTION")},
        )
        _validate_foreign_keys(
            connection,
            "outcomes",
            {
                ("objective_id", "objectives", "objective_id", "NO ACTION", "NO ACTION"),
                ("proposal_id", "proposals", "proposal_id", "NO ACTION", "NO ACTION"),
            },
        )
        _validate_foreign_keys(
            connection,
            "proposal_evidence",
            {
                ("proposal_id", "proposals", "proposal_id", "NO ACTION", "NO ACTION"),
                ("evidence_id", "evidence", "evidence_id", "NO ACTION", "NO ACTION"),
            },
        )
        _validate_foreign_keys(
            connection,
            "outcome_evidence",
            {
                ("outcome_id", "outcomes", "outcome_id", "NO ACTION", "NO ACTION"),
                ("evidence_id", "evidence", "evidence_id", "NO ACTION", "NO ACTION"),
            },
        )

    def __init__(self, database_path: Union[str, Path]) -> None:
        if not isinstance(database_path, (str, Path)):
            raise ValueError("database_path must be a string or Path.")
        if isinstance(database_path, str):
            if not database_path:
                raise ValueError("database_path cannot be empty.")
            if database_path != ":memory:":
                path = Path(database_path).expanduser()
            else:
                path = None
        else:
            if not str(database_path):
                raise ValueError("database_path cannot be empty.")
            path = database_path.expanduser()

        self.database_path = database_path
        self._connection: Optional[sqlite3.Connection] = None

        if path is not None:
            if not path.is_absolute():
                path = path.resolve()
            if not path.parent.is_dir():
                raise ValueError(
                    "The Archive database parent directory must already exist."
                )

        try:
            connection = sqlite3.connect(
                str(path) if path is not None else ":memory:",
            )
        except sqlite3.Error as error:
            raise RuntimeError("Could not open the Archive database.") from error

        self._connection = connection
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            self._initialize_schema()
        except Exception:
            connection.close()
            self._connection = None
            raise

    def _initialize_schema(self) -> None:
        connection = self._require_connection()
        rows = connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        existing_tables = {row[0] for row in rows}

        if "archive_metadata" not in existing_tables:
            if existing_tables:
                raise RuntimeError(
                    "Existing database has no recognizable Archive schema."
                )
            connection.execute("BEGIN")
            try:
                self._create_version_three_schema(connection)
                connection.commit()
            except sqlite3.Error:
                connection.rollback()
                raise
            return

        _validate_table_schema(
            connection,
            "archive_metadata",
            _METADATA_COLUMNS,
        )

        row = connection.execute(
            "SELECT value FROM archive_metadata "
            "WHERE key = ?",
            ("schema_version",),
        ).fetchone()
        if row is None:
            raise RuntimeError("Archive schema version is missing.")
        try:
            stored_version = int(row[0])
        except (TypeError, ValueError) as error:
            raise RuntimeError("Archive schema version is invalid.") from error
        if "objectives" not in existing_tables:
            raise RuntimeError(
                "Archive metadata exists but the objectives schema is missing."
            )

        if stored_version > SCHEMA_VERSION:
            raise RuntimeError(
                "Unsupported Archive schema version "
                f"{stored_version}; expected {SCHEMA_VERSION}."
            )
        _validate_table_schema(
            connection,
            "objectives",
            _OBJECTIVE_COLUMNS,
        )
        if stored_version == 1:
            raise RuntimeError(
                "Archive schema version 1 requires an explicit upgrade "
                "via Archive.upgrade_to_v2(path)."
            )
        if stored_version == 2:
            raise RuntimeError(
                "Archive schema version 2 requires an explicit upgrade "
                "via Archive.upgrade_to_v3(path)."
            )
        if stored_version != SCHEMA_VERSION:
            raise RuntimeError(
                "Unsupported Archive schema version "
                f"{stored_version}; expected {SCHEMA_VERSION}."
            )

        _validate_table_schema(
            connection,
            "delegated_tickets",
            _DELEGATED_TICKET_COLUMNS,
        )
        _validate_table_schema(
            connection,
            "evidence",
            _EVIDENCE_COLUMNS,
        )
        _validate_foreign_key(
            connection,
            "delegated_tickets",
            "objective_id",
            "objectives",
            "objective_id",
        )
        _validate_foreign_key(
            connection,
            "evidence",
            "ticket_id",
            "delegated_tickets",
            "ticket_id",
        )
        _validate_foreign_keys(
            connection,
            "delegated_tickets",
            {("objective_id", "objectives", "objective_id", "NO ACTION", "NO ACTION")},
        )
        _validate_foreign_keys(
            connection,
            "evidence",
            {("ticket_id", "delegated_tickets", "ticket_id", "NO ACTION", "NO ACTION")},
        )
        _validate_no_foreign_keys(connection, "archive_metadata")
        _validate_no_foreign_keys(connection, "objectives")
        if stored_version == SCHEMA_VERSION:
            self._validate_version_three_schema(connection)
            violations = _foreign_key_violations(connection)
            if violations:
                raise RuntimeError(
                    "Archive contains existing foreign-key violations."
                )

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("Archive is closed.")
        return self._connection

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> "Archive":
        self._require_connection()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

    def insert_objective(self, objective: Objective) -> None:
        if not isinstance(objective, Objective):
            raise ValueError("objective must be an Objective.")
        connection = self._require_connection()
        if (
            objective.review_interval_days is not None
            and (
                objective.review_interval_days < SQLITE_INTEGER_MIN
                or objective.review_interval_days > SQLITE_INTEGER_MAX
            )
        ):
            raise ValueError(
                "review_interval_days exceeds the SQLite INTEGER range."
            )
        try:
            connection.execute("BEGIN IMMEDIATE")
            self._insert_objective_row(connection, objective)
            connection.commit()
        except sqlite3.IntegrityError as error:
            connection.rollback()
            existing = connection.execute(
                "SELECT 1 FROM objectives WHERE objective_id = ?",
                (objective.objective_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(
                    f"Objective identifier already exists: "
                    f"{objective.objective_id}"
                ) from error
            raise RuntimeError(
                "Objective write failed because of a database constraint."
            ) from error
        except sqlite3.Error:
            connection.rollback()
            raise
        except BaseException:
            connection.rollback()
            raise

    @staticmethod
    def _insert_objective_row(
        connection: sqlite3.Connection,
        objective: Objective,
    ) -> None:
        connection.execute(
            "INSERT INTO objectives ("
            "objective_id, title, description, work_type, status, "
            "constraints_json, success_criteria_json, created_at, "
            "target_date, review_interval_days"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                objective.objective_id,
                objective.title,
                objective.description,
                objective.work_type.value,
                objective.status.value,
                json.dumps(list(objective.constraints), ensure_ascii=True),
                json.dumps(
                    list(objective.success_criteria),
                    ensure_ascii=True,
                ),
                objective.created_at.isoformat(),
                (
                    objective.target_date.isoformat()
                    if objective.target_date is not None
                    else None
                ),
                objective.review_interval_days,
            ),
        )

    def transition_objective(self, objective_id: str, expected: ObjectiveStatus,
                             target: ObjectiveStatus) -> Objective:
        """Atomic compare-and-transition; terminal states cannot reopen.

        Trusted local orchestration only. Completing requires a recorded
        outcome. This is not execution authority or a status-change audit log.
        """
        allowed = {
            ObjectiveStatus.DRAFT: {ObjectiveStatus.ACTIVE, ObjectiveStatus.CANCELLED},
            ObjectiveStatus.ACTIVE: {ObjectiveStatus.PAUSED, ObjectiveStatus.COMPLETED,
                                     ObjectiveStatus.CANCELLED},
            ObjectiveStatus.PAUSED: {ObjectiveStatus.ACTIVE, ObjectiveStatus.CANCELLED},
        }
        if (type(expected) is not ObjectiveStatus or type(target) is not ObjectiveStatus
                or target not in allowed.get(expected, set())):
            raise ValueError("Invalid objective transition.")
        connection = self._require_connection()
        if connection.in_transaction:
            raise RuntimeError("Caller transaction is active.")
        try:
            connection.execute("BEGIN IMMEDIATE")
            objective = self.get_objective(objective_id)
            if objective is None or objective.status is not expected:
                raise ValueError("Objective state has changed or is unknown.")
            if target is ObjectiveStatus.COMPLETED and not connection.execute(
                    "SELECT 1 FROM outcomes WHERE objective_id = ? LIMIT 1", (objective_id,)).fetchone():
                raise ValueError("Record an outcome before completing an objective.")
            connection.execute("UPDATE objectives SET status = ? WHERE objective_id = ?",
                               (target.value, objective_id))
            updated = self.get_objective(objective_id)
            connection.commit()
            return updated
        except BaseException:
            connection.rollback()
            raise

    def get_objective(self, objective_id: str) -> Optional[Objective]:
        if not isinstance(objective_id, str) or not objective_id.strip():
            raise ValueError("objective_id must be a nonempty string.")
        connection = self._require_connection()
        row = connection.execute(
            "SELECT objective_id, title, description, work_type, status, "
            "constraints_json, success_criteria_json, created_at, "
            "target_date, review_interval_days "
            "FROM objectives WHERE objective_id = ?",
            (objective_id,),
        ).fetchone()
        if row is None:
            return None
        return self._objective_from_row(row)

    def list_objectives(self) -> List[Objective]:
        connection = self._require_connection()
        rows = connection.execute(
            "SELECT objective_id, title, description, work_type, status, "
            "constraints_json, success_criteria_json, created_at, "
            "target_date, review_interval_days "
            "FROM objectives "
            "ORDER BY created_at ASC, objective_id ASC"
        ).fetchall()
        return [self._objective_from_row(row) for row in rows]

    @staticmethod
    def _objective_from_row(row: sqlite3.Row) -> Objective:
        objective_id, title, description, work_type, status, constraints_json, success_json, created_at, target_date, review_interval = row
        try:
            constraints = json.loads(constraints_json)
            success_criteria = json.loads(success_json)
        except (json.JSONDecodeError, TypeError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Objective collections."
            ) from error
        if not isinstance(constraints, list) or not isinstance(
            success_criteria, list
        ):
            raise RuntimeError("Archive contains malformed Objective collections.")
        try:
            return Objective.from_dict({
                "objective_id": objective_id,
                "title": title,
                "description": description,
                "work_type": work_type,
                "status": status,
                "constraints": constraints,
                "success_criteria": success_criteria,
                "created_at": created_at,
                "target_date": target_date,
                "review_interval_days": review_interval,
            })
        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Objective data."
            ) from error

    def insert_delegated_ticket(self, ticket: DelegatedTicket) -> None:
        if not isinstance(ticket, DelegatedTicket):
            raise ValueError("ticket must be a DelegatedTicket.")
        connection = self._require_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO delegated_tickets ("
                "ticket_id, objective_id, requested_by, task_type, "
                "instruction, constraints_json, expected_output, created_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ticket.ticket_id,
                    ticket.objective_id,
                    ticket.requested_by,
                    ticket.task_type.value,
                    ticket.instruction,
                    json.dumps(
                        list(ticket.constraints),
                        ensure_ascii=True,
                    ),
                    ticket.expected_output,
                    ticket.created_at.isoformat(),
                ),
            )
            connection.commit()
        except sqlite3.IntegrityError as error:
            connection.rollback()
            existing = connection.execute(
                "SELECT 1 FROM delegated_tickets WHERE ticket_id = ?",
                (ticket.ticket_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(
                    f"Delegated ticket identifier already exists: "
                    f"{ticket.ticket_id}"
                ) from error
            parent = connection.execute(
                "SELECT 1 FROM objectives WHERE objective_id = ?",
                (ticket.objective_id,),
            ).fetchone()
            if parent is None:
                raise ValueError(
                    f"Parent Objective does not exist: "
                    f"{ticket.objective_id}"
                ) from error
            raise RuntimeError(
                "Delegated ticket write failed because of a database constraint."
            ) from error
        except sqlite3.Error:
            connection.rollback()
            raise
        except BaseException:
            connection.rollback()
            raise

    def get_delegated_ticket(
        self,
        ticket_id: str,
    ) -> Optional[DelegatedTicket]:
        if not isinstance(ticket_id, str) or not ticket_id.strip():
            raise ValueError("ticket_id must be a nonempty string.")
        row = self._require_connection().execute(
            "SELECT ticket_id, objective_id, requested_by, task_type, "
            "instruction, constraints_json, expected_output, created_at "
            "FROM delegated_tickets WHERE ticket_id = ?",
            (ticket_id,),
        ).fetchone()
        if row is None:
            return None
        return self._ticket_from_row(row)

    def list_delegated_tickets(
        self,
        objective_id: str,
    ) -> List[DelegatedTicket]:
        if not isinstance(objective_id, str) or not objective_id.strip():
            raise ValueError("objective_id must be a nonempty string.")
        rows = self._require_connection().execute(
            "SELECT ticket_id, objective_id, requested_by, task_type, "
            "instruction, constraints_json, expected_output, created_at "
            "FROM delegated_tickets "
            "WHERE objective_id = ? "
            "ORDER BY created_at ASC, ticket_id ASC",
            (objective_id,),
        ).fetchall()
        return [self._ticket_from_row(row) for row in rows]

    @staticmethod
    def _ticket_from_row(row: sqlite3.Row) -> DelegatedTicket:
        (
            ticket_id,
            objective_id,
            requested_by,
            task_type,
            instruction,
            constraints_json,
            expected_output,
            created_at,
        ) = row
        try:
            constraints = json.loads(constraints_json)
        except (json.JSONDecodeError, TypeError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted DelegatedTicket constraints."
            ) from error
        if not isinstance(constraints, list):
            raise RuntimeError(
                "Archive contains malformed persisted DelegatedTicket constraints."
            )
        try:
            return DelegatedTicket.from_dict({
                "ticket_id": ticket_id,
                "objective_id": objective_id,
                "requested_by": requested_by,
                "task_type": task_type,
                "instruction": instruction,
                "constraints": constraints,
                "expected_output": expected_output,
                "created_at": created_at,
            })
        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted DelegatedTicket data."
            ) from error

    def insert_evidence(self, evidence: Evidence) -> None:
        if not isinstance(evidence, Evidence):
            raise ValueError("evidence must be an Evidence.")
        connection = self._require_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO evidence ("
                "evidence_id, ticket_id, summary, provenance_json, "
                "evidence_level, limitations_json"
                ") VALUES (?, ?, ?, ?, ?, ?)",
                (
                    evidence.evidence_id,
                    evidence.ticket_id,
                    evidence.summary,
                    json.dumps(
                        evidence.provenance.to_dict(),
                        ensure_ascii=True,
                    ),
                    evidence.evidence_level.value,
                    json.dumps(
                        list(evidence.limitations),
                        ensure_ascii=True,
                    ),
                ),
            )
            connection.commit()
        except sqlite3.IntegrityError as error:
            connection.rollback()
            existing = connection.execute(
                "SELECT 1 FROM evidence WHERE evidence_id = ?",
                (evidence.evidence_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(
                    f"Evidence identifier already exists: "
                    f"{evidence.evidence_id}"
                ) from error
            parent = connection.execute(
                "SELECT 1 FROM delegated_tickets WHERE ticket_id = ?",
                (evidence.ticket_id,),
            ).fetchone()
            if parent is None:
                raise ValueError(
                    f"Parent DelegatedTicket does not exist: "
                    f"{evidence.ticket_id}"
                ) from error
            raise RuntimeError(
                "Evidence write failed because of a database constraint."
            ) from error
        except sqlite3.Error:
            connection.rollback()
            raise
        except BaseException:
            connection.rollback()
            raise

    def get_evidence(
        self,
        evidence_id: str,
    ) -> Optional[Evidence]:
        if not isinstance(evidence_id, str) or not evidence_id.strip():
            raise ValueError("evidence_id must be a nonempty string.")
        row = self._require_connection().execute(
            "SELECT evidence_id, ticket_id, summary, provenance_json, "
            "evidence_level, limitations_json "
            "FROM evidence WHERE evidence_id = ?",
            (evidence_id,),
        ).fetchone()
        if row is None:
            return None
        return self._evidence_from_row(row)

    def list_evidence(
        self,
        ticket_id: str,
    ) -> List[Evidence]:
        if not isinstance(ticket_id, str) or not ticket_id.strip():
            raise ValueError("ticket_id must be a nonempty string.")
        rows = self._require_connection().execute(
            "SELECT evidence_id, ticket_id, summary, provenance_json, "
            "evidence_level, limitations_json "
            "FROM evidence "
            "WHERE ticket_id = ? "
            "ORDER BY evidence_id ASC",
            (ticket_id,),
        ).fetchall()
        return [self._evidence_from_row(row) for row in rows]

    @staticmethod
    def _evidence_from_row(row: sqlite3.Row) -> Evidence:
        (
            evidence_id,
            ticket_id,
            summary,
            provenance_json,
            evidence_level,
            limitations_json,
        ) = row
        try:
            provenance = json.loads(provenance_json)
            limitations = json.loads(limitations_json)
        except (json.JSONDecodeError, TypeError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Evidence JSON."
            ) from error
        if not isinstance(provenance, dict) or not isinstance(
            limitations,
            list,
        ):
            raise RuntimeError(
                "Archive contains malformed persisted Evidence data."
            )
        try:
            return Evidence.from_dict({
                "evidence_id": evidence_id,
                "ticket_id": ticket_id,
                "summary": summary,
                "provenance": provenance,
                "evidence_level": evidence_level,
                "limitations": limitations,
            })
        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Evidence data."
            ) from error

    def insert_proposal(self, proposal: ProposalRecord) -> None:
        if not isinstance(proposal, ProposalRecord):
            raise ValueError("proposal must be a ProposalRecord.")
        connection = self._require_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT 1 FROM proposals WHERE proposal_id = ?",
                (proposal.proposal_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(
                    f"Proposal identifier already exists: {proposal.proposal_id}"
                )
            parent = connection.execute(
                "SELECT 1 FROM objectives WHERE objective_id = ?",
                (proposal.objective_id,),
            ).fetchone()
            if parent is None:
                raise ValueError(
                    f"Parent Objective does not exist: {proposal.objective_id}"
                )
            for evidence_id in proposal.evidence_ids:
                evidence = connection.execute(
                    "SELECT e.evidence_id FROM evidence AS e "
                    "JOIN delegated_tickets AS t "
                    "ON t.ticket_id = e.ticket_id "
                    "WHERE e.evidence_id = ? AND t.objective_id = ?",
                    (evidence_id, proposal.objective_id),
                ).fetchone()
                if evidence is None:
                    exists = connection.execute(
                        "SELECT 1 FROM evidence WHERE evidence_id = ?",
                        (evidence_id,),
                    ).fetchone()
                    if exists is None:
                        raise ValueError(
                            f"Referenced Evidence does not exist: {evidence_id}"
                        )
                    raise ValueError(
                        "Referenced Evidence belongs to a different Objective: "
                        f"{evidence_id}"
                    )
            self._insert_proposal_row(connection, proposal)
            for position, evidence_id in enumerate(proposal.evidence_ids):
                connection.execute(
                    "INSERT INTO proposal_evidence "
                    "(proposal_id, evidence_id, position) "
                    "VALUES (?, ?, ?)",
                    (proposal.proposal_id, evidence_id, position),
                )
            connection.commit()
        except (sqlite3.Error, ValueError, RuntimeError, TypeError):
            connection.rollback()
            raise
        except BaseException:
            connection.rollback()
            raise

    @staticmethod
    def _insert_proposal_row(
        connection: sqlite3.Connection,
        proposal: ProposalRecord,
    ) -> None:
        connection.execute(
            "INSERT INTO proposals ("
            "proposal_id, objective_id, title, summary, proposed_action, "
            "rationale, risks_json, limitations_json, created_at, "
            "estimated_cost_json, estimated_effort, target_date"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                proposal.proposal_id,
                proposal.objective_id,
                proposal.title,
                proposal.summary,
                proposal.proposed_action,
                proposal.rationale,
                json.dumps(list(proposal.risks), ensure_ascii=True),
                json.dumps(list(proposal.limitations), ensure_ascii=True),
                proposal.created_at.isoformat(),
                (
                    json.dumps(
                        proposal.estimated_cost.to_dict(),
                        ensure_ascii=True,
                    )
                    if proposal.estimated_cost is not None
                    else None
                ),
                proposal.estimated_effort,
                (
                    proposal.target_date.isoformat()
                    if proposal.target_date is not None
                    else None
                ),
            ),
        )

    def get_proposal(self, proposal_id: str) -> Optional[ProposalRecord]:
        if not isinstance(proposal_id, str) or not proposal_id.strip():
            raise ValueError("proposal_id must be a nonempty string.")
        row = self._require_connection().execute(
            "SELECT proposal_id, objective_id, title, summary, "
            "proposed_action, rationale, risks_json, limitations_json, "
            "created_at, estimated_cost_json, estimated_effort, target_date "
            "FROM proposals WHERE proposal_id = ?",
            (proposal_id,),
        ).fetchone()
        if row is None:
            return None
        evidence_rows = self._require_connection().execute(
            "SELECT evidence_id FROM proposal_evidence "
            "WHERE proposal_id = ? ORDER BY position ASC",
            (proposal_id,),
        ).fetchall()
        return self._proposal_from_row(
            row,
            [evidence_row[0] for evidence_row in evidence_rows],
        )

    def list_proposals(self, objective_id: str) -> List[ProposalRecord]:
        if not isinstance(objective_id, str) or not objective_id.strip():
            raise ValueError("objective_id must be a nonempty string.")
        rows = self._require_connection().execute(
            "SELECT proposal_id, objective_id, title, summary, "
            "proposed_action, rationale, risks_json, limitations_json, "
            "created_at, estimated_cost_json, estimated_effort, target_date "
            "FROM proposals WHERE objective_id = ? "
            "ORDER BY created_at ASC, proposal_id ASC",
            (objective_id,),
        ).fetchall()
        proposals = []
        for row in rows:
            evidence_rows = self._require_connection().execute(
                "SELECT evidence_id FROM proposal_evidence "
                "WHERE proposal_id = ? ORDER BY position ASC",
                (row[0],),
            ).fetchall()
            proposals.append(
                self._proposal_from_row(
                    row,
                    [evidence_row[0] for evidence_row in evidence_rows],
                )
            )
        return proposals

    @staticmethod
    def _proposal_from_row(
        row: sqlite3.Row,
        evidence_ids: List[str],
    ) -> ProposalRecord:
        (
            proposal_id,
            objective_id,
            title,
            summary,
            proposed_action,
            rationale,
            risks_json,
            limitations_json,
            created_at,
            estimated_cost_json,
            estimated_effort,
            target_date,
        ) = row
        try:
            risks = json.loads(risks_json)
            limitations = json.loads(limitations_json)
            estimated_cost = (
                json.loads(estimated_cost_json)
                if estimated_cost_json is not None
                else None
            )
        except (json.JSONDecodeError, TypeError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Proposal JSON."
            ) from error
        if not isinstance(risks, list) or not isinstance(limitations, list):
            raise RuntimeError(
                "Archive contains malformed persisted Proposal collections."
            )
        try:
            return ProposalRecord.from_dict({
                "proposal_id": proposal_id,
                "objective_id": objective_id,
                "title": title,
                "summary": summary,
                "proposed_action": proposed_action,
                "rationale": rationale,
                "evidence_ids": evidence_ids,
                "risks": risks,
                "limitations": limitations,
                "created_at": created_at,
                "estimated_cost": estimated_cost,
                "estimated_effort": estimated_effort,
                "target_date": target_date,
            })
        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Proposal data."
            ) from error

    def insert_decision(self, decision: DecisionRecord) -> None:
        if not isinstance(decision, DecisionRecord):
            raise ValueError("decision must be a DecisionRecord.")
        connection = self._require_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT 1 FROM decisions WHERE decision_id = ?",
                (decision.decision_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(
                    f"Decision identifier already exists: {decision.decision_id}"
                )
            parent = connection.execute(
                "SELECT 1 FROM proposals WHERE proposal_id = ?",
                (decision.proposal_id,),
            ).fetchone()
            if parent is None:
                raise ValueError(
                    f"Parent ProposalRecord does not exist: "
                    f"{decision.proposal_id}"
                )
            connection.execute(
                "INSERT INTO decisions ("
                "decision_id, proposal_id, disposition, decided_by, "
                "decided_at, notes"
                ") VALUES (?, ?, ?, ?, ?, ?)",
                (
                    decision.decision_id,
                    decision.proposal_id,
                    decision.disposition.value,
                    decision.decided_by,
                    decision.decided_at.isoformat(),
                    decision.notes,
                ),
            )
            connection.commit()
        except (sqlite3.Error, ValueError, RuntimeError, TypeError):
            connection.rollback()
            raise
        except BaseException:
            connection.rollback()
            raise

    def get_decision(self, decision_id: str) -> Optional[DecisionRecord]:
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise ValueError("decision_id must be a nonempty string.")
        row = self._require_connection().execute(
            "SELECT decision_id, proposal_id, disposition, decided_by, "
            "decided_at, notes FROM decisions WHERE decision_id = ?",
            (decision_id,),
        ).fetchone()
        if row is None:
            return None
        return self._decision_from_row(row)

    def list_decisions(self, proposal_id: str) -> List[DecisionRecord]:
        if not isinstance(proposal_id, str) or not proposal_id.strip():
            raise ValueError("proposal_id must be a nonempty string.")
        rows = self._require_connection().execute(
            "SELECT decision_id, proposal_id, disposition, decided_by, "
            "decided_at, notes FROM decisions "
            "WHERE proposal_id = ? "
            "ORDER BY decided_at ASC, decision_id ASC",
            (proposal_id,),
        ).fetchall()
        return [self._decision_from_row(row) for row in rows]

    @staticmethod
    def _decision_from_row(row: sqlite3.Row) -> DecisionRecord:
        decision_id, proposal_id, disposition, decided_by, decided_at, notes = row
        try:
            return DecisionRecord.from_dict({
                "decision_id": decision_id,
                "proposal_id": proposal_id,
                "disposition": disposition,
                "decided_by": decided_by,
                "decided_at": decided_at,
                "notes": notes,
            })
        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted DecisionRecord data."
            ) from error

    def insert_outcome(self, outcome: OutcomeRecord) -> None:
        if not isinstance(outcome, OutcomeRecord):
            raise ValueError("outcome must be an OutcomeRecord.")
        connection = self._require_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT 1 FROM outcomes WHERE outcome_id = ?",
                (outcome.outcome_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(
                    f"Outcome identifier already exists: {outcome.outcome_id}"
                )
            parent = connection.execute(
                "SELECT 1 FROM objectives WHERE objective_id = ?",
                (outcome.objective_id,),
            ).fetchone()
            if parent is None:
                raise ValueError(
                    f"Parent Objective does not exist: {outcome.objective_id}"
                )
            if outcome.proposal_id is not None:
                proposal = connection.execute(
                    "SELECT objective_id FROM proposals WHERE proposal_id = ?",
                    (outcome.proposal_id,),
                ).fetchone()
                if proposal is None:
                    raise ValueError(
                        f"Referenced ProposalRecord does not exist: "
                        f"{outcome.proposal_id}"
                    )
                if proposal[0] != outcome.objective_id:
                    raise ValueError(
                        "Referenced ProposalRecord belongs to a different Objective: "
                        f"{outcome.proposal_id}"
                    )
            for evidence_id in outcome.evidence_ids:
                evidence = connection.execute(
                    "SELECT e.evidence_id FROM evidence AS e "
                    "JOIN delegated_tickets AS t "
                    "ON t.ticket_id = e.ticket_id "
                    "WHERE e.evidence_id = ? AND t.objective_id = ?",
                    (evidence_id, outcome.objective_id),
                ).fetchone()
                if evidence is None:
                    exists = connection.execute(
                        "SELECT 1 FROM evidence WHERE evidence_id = ?",
                        (evidence_id,),
                    ).fetchone()
                    if exists is None:
                        raise ValueError(
                            f"Referenced Evidence does not exist: {evidence_id}"
                        )
                    raise ValueError(
                        "Referenced Evidence belongs to a different Objective: "
                        f"{evidence_id}"
                    )
            self._insert_outcome_row(connection, outcome)
            for position, evidence_id in enumerate(outcome.evidence_ids):
                connection.execute(
                    "INSERT INTO outcome_evidence "
                    "(outcome_id, evidence_id, position) "
                    "VALUES (?, ?, ?)",
                    (outcome.outcome_id, evidence_id, position),
                )
            connection.commit()
        except (sqlite3.Error, ValueError, RuntimeError, TypeError):
            connection.rollback()
            raise
        except BaseException:
            connection.rollback()
            raise

    @staticmethod
    def _insert_outcome_row(
        connection: sqlite3.Connection,
        outcome: OutcomeRecord,
    ) -> None:
        connection.execute(
            "INSERT INTO outcomes ("
            "outcome_id, objective_id, summary, observed_at, "
            "outcome_status, lessons_json, limitations_json, "
            "proposal_id, actual_cost_json"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                outcome.outcome_id,
                outcome.objective_id,
                outcome.summary,
                outcome.observed_at.isoformat(),
                outcome.outcome_status.value,
                json.dumps(list(outcome.lessons), ensure_ascii=True),
                json.dumps(list(outcome.limitations), ensure_ascii=True),
                outcome.proposal_id,
                (
                    json.dumps(outcome.actual_cost.to_dict(), ensure_ascii=True)
                    if outcome.actual_cost is not None
                    else None
                ),
            ),
        )

    def get_outcome(self, outcome_id: str) -> Optional[OutcomeRecord]:
        if not isinstance(outcome_id, str) or not outcome_id.strip():
            raise ValueError("outcome_id must be a nonempty string.")
        row = self._require_connection().execute(
            "SELECT outcome_id, objective_id, summary, observed_at, "
            "outcome_status, lessons_json, limitations_json, "
            "proposal_id, actual_cost_json "
            "FROM outcomes WHERE outcome_id = ?",
            (outcome_id,),
        ).fetchone()
        if row is None:
            return None
        evidence_rows = self._require_connection().execute(
            "SELECT evidence_id FROM outcome_evidence "
            "WHERE outcome_id = ? ORDER BY position ASC",
            (outcome_id,),
        ).fetchall()
        return self._outcome_from_row(
            row,
            [evidence_row[0] for evidence_row in evidence_rows],
        )

    def list_outcomes(self, objective_id: str) -> List[OutcomeRecord]:
        if not isinstance(objective_id, str) or not objective_id.strip():
            raise ValueError("objective_id must be a nonempty string.")
        rows = self._require_connection().execute(
            "SELECT outcome_id, objective_id, summary, observed_at, "
            "outcome_status, lessons_json, limitations_json, "
            "proposal_id, actual_cost_json "
            "FROM outcomes WHERE objective_id = ? "
            "ORDER BY observed_at ASC, outcome_id ASC",
            (objective_id,),
        ).fetchall()
        outcomes = []
        for row in rows:
            evidence_rows = self._require_connection().execute(
                "SELECT evidence_id FROM outcome_evidence "
                "WHERE outcome_id = ? ORDER BY position ASC",
                (row[0],),
            ).fetchall()
            outcomes.append(
                self._outcome_from_row(
                    row,
                    [evidence_row[0] for evidence_row in evidence_rows],
                )
            )
        return outcomes

    @staticmethod
    def _outcome_from_row(
        row: sqlite3.Row,
        evidence_ids: List[str],
    ) -> OutcomeRecord:
        (
            outcome_id,
            objective_id,
            summary,
            observed_at,
            outcome_status,
            lessons_json,
            limitations_json,
            proposal_id,
            actual_cost_json,
        ) = row
        try:
            lessons = json.loads(lessons_json)
            limitations = json.loads(limitations_json)
            actual_cost = (
                json.loads(actual_cost_json)
                if actual_cost_json is not None
                else None
            )
        except (json.JSONDecodeError, TypeError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted Outcome JSON."
            ) from error
        if not isinstance(lessons, list) or not isinstance(limitations, list):
            raise RuntimeError(
                "Archive contains malformed persisted Outcome collections."
            )
        try:
            return OutcomeRecord.from_dict({
                "outcome_id": outcome_id,
                "objective_id": objective_id,
                "summary": summary,
                "observed_at": observed_at,
                "outcome_status": outcome_status,
                "lessons": lessons,
                "limitations": limitations,
                "proposal_id": proposal_id,
                "evidence_ids": evidence_ids,
                "actual_cost": actual_cost,
            })
        except (TypeError, ValueError) as error:
            raise RuntimeError(
                "Archive contains malformed persisted OutcomeRecord data."
            ) from error

    def inspect_integrity(self) -> dict:
        """Return a read-only, concise integrity inspection result."""
        connection = self._require_connection()
        result = {
            "status": "healthy",
            "healthy": True,
            "violations": [],
            "failures": [],
        }
        violations = result["violations"]
        failures = result["failures"]

        if connection.in_transaction:
            failures.append(
                "Integrity inspection requires an inactive caller transaction."
            )
            result["status"] = "failed"
            result["healthy"] = False
            return result

        inspection_owned_transaction = False
        try:
            connection.execute("BEGIN")
            inspection_owned_transaction = True
            physical = [
                str(row[0])
                for row in connection.execute("PRAGMA integrity_check").fetchall()
            ]
            if physical != ["ok"]:
                violations.append("physical_integrity")

            try:
                row = connection.execute(
                    "SELECT value FROM archive_metadata "
                    "WHERE key = ?",
                    ("schema_version",),
                ).fetchone()
                stored_version = int(row[0]) if row is not None else None
                if stored_version != 3:
                    violations.append("unsupported_schema_version")
                else:
                    self._validate_version_three_schema(connection)
            except (RuntimeError, ValueError, TypeError, sqlite3.Error) as error:
                failures.append(
                    "Schema validation failed: " + str(error).splitlines()[0]
                )
            fk_violations = _foreign_key_violations(connection)
            if fk_violations:
                violations.append("foreign_key")

            record_getters = (
                ("objective", "objectives", "objective_id", self.get_objective),
                ("ticket", "delegated_tickets", "ticket_id", self.get_delegated_ticket),
                ("evidence", "evidence", "evidence_id", self.get_evidence),
                ("proposal", "proposals", "proposal_id", self.get_proposal),
                ("decision", "decisions", "decision_id", self.get_decision),
                ("outcome", "outcomes", "outcome_id", self.get_outcome),
            )
            for contract_name, table_name, id_column, getter in record_getters:
                try:
                    rows = connection.execute(
                        f"SELECT {id_column} FROM {table_name}"
                    ).fetchall()
                    for row in rows:
                        getter(row[0])
                except (RuntimeError, ValueError, TypeError, sqlite3.Error) as error:
                    violations.append("malformed_" + contract_name)

            cross_proposal = connection.execute(
                "SELECT p.proposal_id "
                "FROM proposals AS p "
                "JOIN evidence AS e ON e.evidence_id IN "
                "(SELECT evidence_id FROM proposal_evidence "
                "WHERE proposal_id = p.proposal_id) "
                "JOIN delegated_tickets AS t ON t.ticket_id = e.ticket_id "
                "WHERE t.objective_id != p.objective_id "
                "LIMIT 1"
            ).fetchone()
            if cross_proposal is not None:
                violations.append("cross_objective_proposal_evidence")

            cross_outcome_evidence = connection.execute(
                "SELECT o.outcome_id "
                "FROM outcomes AS o "
                "JOIN evidence AS e ON e.evidence_id IN "
                "(SELECT evidence_id FROM outcome_evidence "
                "WHERE outcome_id = o.outcome_id) "
                "JOIN delegated_tickets AS t ON t.ticket_id = e.ticket_id "
                "WHERE t.objective_id != o.objective_id "
                "LIMIT 1"
            ).fetchone()
            if cross_outcome_evidence is not None:
                violations.append("cross_objective_outcome_evidence")

            cross_outcome_proposal = connection.execute(
                "SELECT o.outcome_id "
                "FROM outcomes AS o "
                "JOIN proposals AS p ON p.proposal_id = o.proposal_id "
                "WHERE p.objective_id != o.objective_id "
                "LIMIT 1"
            ).fetchone()
            if cross_outcome_proposal is not None:
                violations.append("cross_objective_outcome_proposal")

            for association_table, parent_column, parent_table in (
                ("proposal_evidence", "proposal_id", "proposals"),
                ("outcome_evidence", "outcome_id", "outcomes"),
            ):
                rows = connection.execute(
                    f"SELECT {parent_column}, position "
                    f"FROM {association_table}"
                ).fetchall()
                positions = {}
                for parent_id, position in rows:
                    positions.setdefault(parent_id, []).append(position)
                for parent_id, parent_positions in positions.items():
                    if (
                        any(
                            not isinstance(position, int) or position < 0
                            for position in parent_positions
                        )
                        or sorted(parent_positions)
                        != list(range(len(parent_positions)))
                    ):
                        violations.append(
                            "invalid_" + association_table + "_positions"
                        )
                        break

            connection.rollback()
        except BaseException as error:
            if connection.in_transaction and inspection_owned_transaction:
                connection.rollback()
            failures.append(
                "Integrity inspection failed: " + str(error).splitlines()[0]
            )
            result["status"] = "failed"
            result["healthy"] = False
            return result

        if failures:
            result["status"] = "failed"
            result["healthy"] = False
        elif violations:
            result["status"] = "violations"
            result["healthy"] = False
        return result
