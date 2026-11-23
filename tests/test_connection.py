import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from persistence import connection

ENV_KEYS = ("DB_ENGINE", "DB_PATH", "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


class EnvTestCase(unittest.TestCase):
    def setUp(self):
        self.previous = {key: os.environ.get(key) for key in ENV_KEYS}
        for key in ENV_KEYS:
            os.environ.pop(key, None)

    def tearDown(self):
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


class SQLiteConnectionTest(EnvTestCase):
    def setUp(self):
        super().setUp()
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["DB_ENGINE"] = "sqlite"
        os.environ["DB_PATH"] = str(Path(self.temp_dir.name) / "test.db")

    def tearDown(self):
        self.temp_dir.cleanup()
        super().tearDown()

    def test_check_connection(self):
        self.assertTrue(connection.check_connection())

    def test_database_file_is_created(self):
        connection.check_connection()
        self.assertTrue(connection.get_db_path().exists())

    def test_foreign_keys_enabled(self):
        conn = connection.get_connection()
        try:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        finally:
            conn.close()

    def test_foreign_key_violation_is_rejected(self):
        conn = connection.get_connection()
        try:
            conn.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
            conn.execute(
                "CREATE TABLE child (id INTEGER PRIMARY KEY, "
                "parent_id INTEGER NOT NULL, FOREIGN KEY (parent_id) REFERENCES parent(id))")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO child (parent_id) VALUES (999)")
        finally:
            conn.close()

    def test_placeholder_is_question_mark(self):
        self.assertEqual(connection.get_placeholder(), "?")


class EngineSelectionTest(EnvTestCase):
    def test_default_engine_is_sqlite(self):
        self.assertEqual(connection.get_engine(), "sqlite")

    def test_invalid_engine_is_rejected(self):
        os.environ["DB_ENGINE"] = "oracle"
        with self.assertRaises(ValueError):
            connection.get_engine()

    def test_engine_is_case_insensitive(self):
        os.environ["DB_ENGINE"] = " MySQL "
        self.assertEqual(connection.get_engine(), "mysql")


class MySQLConnectionTest(EnvTestCase):
    def setUp(self):
        super().setUp()
        os.environ.update({
            "DB_ENGINE": "mysql", "DB_HOST": "localhost", "DB_PORT": "3307",
            "DB_NAME": "viajes_aventura", "DB_USER": "root", "DB_PASSWORD": "",
        })

    def test_placeholder_is_percent_s(self):
        self.assertEqual(connection.get_placeholder(), "%s")

    def test_connection_uses_env_settings(self):
        with mock.patch("persistence.connection.pymysql.connect") as fake_connect:
            connection.get_connection()
        kwargs = fake_connect.call_args.kwargs
        self.assertEqual(kwargs["host"], "localhost")
        self.assertEqual(kwargs["port"], 3307)
        self.assertEqual(kwargs["user"], "root")
        self.assertEqual(kwargs["database"], "viajes_aventura")
        self.assertEqual(kwargs["charset"], "utf8mb4")

    def test_check_connection_runs_select_1(self):
        fake_conn = mock.MagicMock()
        fake_conn.cursor.return_value.fetchone.return_value = (1,)
        with mock.patch("persistence.connection.pymysql.connect", return_value=fake_conn):
            self.assertTrue(connection.check_connection())
        fake_conn.cursor.return_value.execute.assert_called_once_with("SELECT 1")
        fake_conn.close.assert_called_once()

    def test_describe_database(self):
        self.assertEqual(connection.describe_database(), "MySQL (localhost:3307/viajes_aventura)")


if __name__ == "__main__":
    unittest.main()
