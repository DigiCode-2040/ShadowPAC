import json
import sqlite3
from pathlib import Path
from typing import List, Optional, Union

from .objectives import Objective


SCHEMA_VERSION = 1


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


class Archive:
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
                connection.execute(
                    "INSERT INTO archive_metadata (key, value) "
                    "VALUES (?, ?)",
                    ("schema_version", str(SCHEMA_VERSION)),
                )
                connection.commit()
            except sqlite3.Error:
                connection.rollback()
                raise
            return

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
        if stored_version != SCHEMA_VERSION:
            raise RuntimeError(
                "Unsupported Archive schema version "
                f"{stored_version}; expected {SCHEMA_VERSION}."
            )
        if "objectives" not in existing_tables:
            raise RuntimeError(
                "Archive metadata exists but the objectives schema is missing."
            )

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
        try:
            connection.execute("BEGIN IMMEDIATE")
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
