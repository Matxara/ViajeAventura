import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from domain.user import Administrator, Customer
from persistence import connection
from persistence.destination_repository import DestinationRepository
from persistence.schema import initialize_schema
from services.destination_service import DestinationService

ENV_KEYS = ("DB_ENGINE", "DB_PATH", "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


class DatabaseTestCase(unittest.TestCase):
    """Each test gets its own temporary SQLite database and fast password hashing."""

    ENGINE = os.environ.get("TEST_ENGINE", "sqlite")  # TEST_ENGINE=mysql runs the same tests on MySQL/MariaDB

    def setUp(self):
        patcher = mock.patch("domain.security.ITERATIONS", 1000)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.previous = {key: os.environ.get(key) for key in ENV_KEYS}
        self.temp_dir = tempfile.TemporaryDirectory()
        if self.ENGINE == "mysql":
            self.prepare_mysql()
        else:
            os.environ["DB_ENGINE"] = "sqlite"
            os.environ["DB_PATH"] = str(Path(self.temp_dir.name) / "test.db")
        initialize_schema()
        self.repository = DestinationRepository()
        self.service = DestinationService(self.repository)
        self.admin = Administrator("Admin Prueba", "admin@viajes.cl", "x")
        self.customer = Customer("Ana Prueba", "ana@correo.cl", "x")

    def prepare_mysql(self):
        """Uses DB_HOST/DB_PORT/DB_USER/DB_PASSWORD from the environment and a throwaway database."""
        import pymysql
        os.environ["DB_ENGINE"] = "mysql"
        os.environ["DB_NAME"] = "viajes_test"
        admin = pymysql.connect(host=os.environ.get("DB_HOST", "localhost"), port=int(os.environ.get("DB_PORT", "3306")),
                                user=os.environ.get("DB_USER", "root"), password=os.environ.get("DB_PASSWORD", ""))
        try:
            cursor = admin.cursor()
            cursor.execute("DROP DATABASE IF EXISTS viajes_test")
            cursor.execute("CREATE DATABASE viajes_test CHARACTER SET utf8mb4")
        finally:
            admin.close()

    def sql(self, statement, params=()):
        """Runs raw SQL on the test database (write '?' for parameters) and returns the rows."""
        conn = connection.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(statement.replace("?", connection.get_placeholder()), params)
            rows = cursor.fetchall() if cursor.description else []
            conn.commit()
            return rows
        finally:
            conn.close()

    def tearDown(self):
        self.temp_dir.cleanup()
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def add_package_using(self, destination_id):
        self.sql("INSERT INTO packages (name) VALUES ('Cono Sur')")
        self.sql("INSERT INTO package_destinations (package_id, destination_id, visit_order, nights) "
                 "VALUES (1, ?, 1, 3)", (destination_id,))
