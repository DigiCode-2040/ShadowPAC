import json
import sqlite3
from pathlib import Path
from typing import List, Optional, Union

from .objectives import Objective
from .delegation import DelegatedTicket, Evidence, SourceProvenance


SCHEMA_VERSION = 2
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
    for row in rows:
        if (
            row[2] == referenced_table
            and row[3] == from_column
            and row[4] == to_column
        ):
            if str(row[6]).upper() not in ("NO ACTION", "RESTRICT"):
                raise RuntimeError(
                    f"Archive table {table_name} has an unsupported "
                    f"foreign-key action for {from_column}."
                )
            return
    raise RuntimeError(
        f"Archive table {table_name} is missing the required "
        f"foreign key {from_column} -> "
        f"{referenced_table}.{to_column}."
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

            connection.execute("BEGIN IMMEDIATE")
            try:
                cls._create_version_two_tables(connection)
                connection.execute(
                    "UPDATE archive_metadata "
                    "SET value = ? WHERE key = ?",
                    (str(SCHEMA_VERSION), "schema_version"),
                )
                cls._validate_version_two_schema(connection)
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
            ("schema_version", str(SCHEMA_VERSION)),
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
                self._create_version_two_schema(connection)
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
