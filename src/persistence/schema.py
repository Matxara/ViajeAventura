from pathlib import Path

from persistence.connection import get_connection, get_engine

SQL_DIR = Path(__file__).resolve().parent.parent.parent / "sql"


def _read_statements(path):
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if not line.strip().startswith("--")]
    return [statement.strip() for statement in "\n".join(lines).split(";") if statement.strip()]


def get_schema_path():
    return SQL_DIR / f"schema_{get_engine()}.sql"


def initialize_schema():
    """Create the tables if they do not exist yet. Safe to run on every start."""
    statements = _read_statements(get_schema_path())
    connection = get_connection()
    try:
        cursor = connection.cursor()
        for statement in statements:
            cursor.execute(statement)
        connection.commit()
    finally:
        connection.close()
