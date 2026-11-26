import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from domain.destination import Destination
from domain.errors import BusinessRuleError, DuplicateError, NotFoundError, PersistenceError, ValidationError
from persistence import connection
from persistence.destination_repository import DestinationRepository
from persistence.schema import get_schema_path, initialize_schema
from presentation.destination_menu import DestinationMenu, format_cost, parse_cost
from services.destination_service import DestinationService

ENV_KEYS = ("DB_ENGINE", "DB_PATH", "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


class DatabaseTestCase(unittest.TestCase):
    """Each test gets its own temporary SQLite database."""

    def setUp(self):
        self.previous = {key: os.environ.get(key) for key in ENV_KEYS}
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["DB_ENGINE"] = "sqlite"
        os.environ["DB_PATH"] = str(Path(self.temp_dir.name) / "test.db")
        initialize_schema()
        self.repository = DestinationRepository()
        self.service = DestinationService(self.repository)

    def tearDown(self):
        self.temp_dir.cleanup()
        for key, value in self.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def add_package_using(self, destination_id):
        conn = connection.get_connection()
        try:
            conn.execute("INSERT INTO packages (name) VALUES ('Cono Sur')")
            conn.execute("INSERT INTO package_destinations (package_id, destination_id, visit_order, nights) "
                         "VALUES (1, ?, 1, 3)", (destination_id,))
            conn.commit()
        finally:
            conn.close()


class DestinationDomainTest(unittest.TestCase):
    def test_valid_destination(self):
        d = Destination("  Santiago ", "Chile", "", 100000)
        self.assertEqual((d.name, d.country, d.active), ("Santiago", "Chile", True))

    def test_required_fields(self):
        with self.assertRaises(ValidationError):
            Destination("", "Chile", "", 1000)
        with self.assertRaises(ValidationError):
            Destination("Mendoza", "   ", "", 1000)

    def test_cost_must_be_positive_number(self):
        for bad in (0, -5, "100", None, True, float("nan"), float("inf"), 10 ** 12):
            with self.subTest(cost=bad), self.assertRaises(ValidationError):
                Destination("Mendoza", "Argentina", "", bad)

    def test_text_length_limits(self):
        with self.assertRaises(ValidationError):
            Destination("x" * 101, "Chile", "", 1000)
        with self.assertRaises(ValidationError):
            Destination("Mendoza", "Argentina", "x" * 501, 1000)

    def test_failed_update_keeps_values(self):
        d = Destination("Mendoza", "Argentina", "", 1000)
        with self.assertRaises(ValidationError):
            d.update("Otro", "Chile", "", -1)
        self.assertEqual((d.name, d.country, d.base_cost), ("Mendoza", "Argentina", 1000))

    def test_retire(self):
        d = Destination("Mendoza", "Argentina", "", 1000)
        d.retire()
        self.assertFalse(d.is_available())
        self.assertIsNotNone(d.retired_at)
        with self.assertRaises(BusinessRuleError):
            d.retire()


class DestinationCrudTest(DatabaseTestCase):
    def test_create_and_list(self):
        d = self.service.create("Santiago", "Chile", "Capital", 120000)
        self.assertEqual(d.id, 1)
        listed = self.service.list_destinations()
        self.assertEqual([(x.id, x.name, x.country, x.base_cost) for x in listed],
                         [(1, "Santiago", "Chile", 120000.0)])

    def test_list_is_empty_at_start(self):
        self.assertEqual(self.service.list_destinations(), [])

    def test_update_changes_cost(self):
        d = self.service.create("Santiago", "Chile", "", 120000)
        self.service.update(d.id, base_cost=150000)
        self.assertEqual(self.service.get(d.id).base_cost, 150000.0)
        self.assertEqual(self.service.get(d.id).name, "Santiago")

    def test_update_unknown_id(self):
        with self.assertRaises(NotFoundError):
            self.service.update(99, name="X")

    def test_invalid_update_does_not_change_database(self):
        d = self.service.create("Santiago", "Chile", "", 120000)
        with self.assertRaises(ValidationError):
            self.service.update(d.id, base_cost=-1)
        self.assertEqual(self.service.get(d.id).base_cost, 120000.0)

    def test_duplicate_name_and_country_rejected_ignoring_case(self):
        self.service.create("Santiago", "Chile", "", 1000)
        with self.assertRaises(DuplicateError):
            self.service.create("santiago", "CHILE", "", 2000)

    def test_same_name_other_country_allowed(self):
        self.service.create("Córdoba", "Argentina", "", 1000)
        self.service.create("Córdoba", "España", "", 1000)
        self.assertEqual(len(self.service.list_destinations()), 2)

    def test_update_to_duplicate_rejected(self):
        self.service.create("Santiago", "Chile", "", 1000)
        other = self.service.create("Mendoza", "Argentina", "", 1000)
        with self.assertRaises(DuplicateError):
            self.service.update(other.id, name="Santiago", country="Chile")

    def test_delete_when_no_packages(self):
        d = self.service.create("Mendoza", "Argentina", "", 1000)
        self.assertEqual(self.service.retire_or_delete(d.id), DestinationService.DELETED)
        self.assertEqual(self.service.list_destinations(True), [])

    def test_retire_when_used_by_package(self):
        d = self.service.create("Mendoza", "Argentina", "", 1000)
        self.add_package_using(d.id)
        self.assertEqual(self.service.retire_or_delete(d.id), DestinationService.RETIRED)
        self.assertEqual(self.service.list_destinations(), [])
        retired = self.service.list_destinations(True)
        self.assertEqual(len(retired), 1)
        self.assertFalse(retired[0].active)
        self.assertIsNotNone(retired[0].retired_at)

    def test_retired_destination_keeps_its_link_with_the_package(self):
        d = self.service.create("Mendoza", "Argentina", "", 1000)
        self.add_package_using(d.id)
        self.service.retire_or_delete(d.id)
        self.assertTrue(self.repository.has_packages(d.id))

    def test_database_blocks_deleting_a_destination_used_by_a_package(self):
        d = self.service.create("Mendoza", "Argentina", "", 1000)
        self.add_package_using(d.id)
        with self.assertRaises(BusinessRuleError):
            self.repository.delete(d.id)

    def test_delete_unknown_id(self):
        with self.assertRaises(NotFoundError):
            self.repository.delete(99)

    def test_data_survives_restart(self):
        self.service.create("Santiago", "Chile", "", 120000)
        initialize_schema()  # a restart runs the schema again: it must not erase anything
        new_service = DestinationService(DestinationRepository())
        self.assertEqual([d.name for d in new_service.list_destinations()], ["Santiago"])

    def test_sql_injection_text_is_stored_as_plain_text(self):
        evil = "'); DROP TABLE destinations; --"
        self.service.create(evil, "Chile", "", 1000)
        self.assertEqual(self.service.list_destinations()[0].name, evil)

    def test_stored_values_cannot_break_database_checks(self):
        conn = connection.get_connection()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO destinations (name, country, base_cost) VALUES ('A', 'B', -1)")
        finally:
            conn.close()

    def test_database_error_becomes_persistence_error(self):
        os.environ["DB_PATH"] = str(Path(self.temp_dir.name) / "missing_dir" / "x.db")
        with self.assertRaises(PersistenceError) as ctx:
            self.service.list_destinations()
        self.assertNotIn("Traceback", str(ctx.exception))


class ParsingTest(unittest.TestCase):
    def test_parse_cost(self):
        self.assertEqual(parse_cost("150000"), 150000.0)
        self.assertEqual(parse_cost("150.000"), 150000.0)
        self.assertEqual(parse_cost("$ 1.250.000"), 1250000.0)
        self.assertEqual(parse_cost("1500,50"), 1500.5)
        self.assertEqual(parse_cost("1500.50"), 1500.5)

    def test_parse_cost_rejects_text(self):
        for bad in ("", "abc", "12abc"):
            with self.subTest(text=bad), self.assertRaises(ValidationError):
                parse_cost(bad)

    def test_format_cost(self):
        self.assertEqual(format_cost(150000.0), "$150.000")
        self.assertEqual(format_cost(1500.5), "$1.500,50")


class MenuTest(DatabaseTestCase):
    def run_menu(self, answers):
        outputs = []
        feed = iter(answers)
        DestinationMenu(self.service, input_fn=lambda _prompt: next(feed), print_fn=outputs.append).run()
        return "\n".join(outputs)

    def test_full_flow(self):
        text = self.run_menu([
            "1", "Santiago", "Chile", "Capital", "120.000",   # create
            "2",                                              # list
            "4", "1", "", "", "", "150000",                   # update cost
            "2",                                              # list again
            "5", "1", "s",                                    # delete (no packages)
            "2", "0"])
        self.assertIn("Destino registrado con el identificador 1.", text)
        self.assertIn("$120.000", text)
        self.assertIn("Destino modificado correctamente.", text)
        self.assertIn("$150.000", text)
        self.assertIn("se eliminó", text)
        self.assertIn("No hay destinos registrados.", text)

    def test_retire_message_when_used(self):
        d = self.service.create("Mendoza", "Argentina", "", 1000)
        self.add_package_using(d.id)
        text = self.run_menu(["5", str(d.id), "s", "3", "0"])
        self.assertIn("se retiró", text)
        self.assertIn("Retirado", text)

    def test_cancel_keeps_destination(self):
        d = self.service.create("Mendoza", "Argentina", "", 1000)
        text = self.run_menu(["5", str(d.id), "n", "0"])
        self.assertIn("Operación cancelada.", text)
        self.assertEqual(len(self.service.list_destinations()), 1)

    def test_errors_show_spanish_messages_and_menu_continues(self):
        text = self.run_menu(["1", "", "Chile", "", "100", "1", "X", "Chile", "", "abc",
                              "4", "zz", "5", "99", "9", "0"])
        self.assertIn("El nombre es obligatorio.", text)
        self.assertIn("El costo por persona debe ser un número", text)
        self.assertIn("El identificador debe ser un número entero positivo.", text)
        self.assertIn("No existe un destino con ese identificador.", text)
        self.assertIn("Opción no válida", text)
        self.assertNotIn("Traceback", text)


class MySQLSchemaTest(unittest.TestCase):
    def test_schema_script_matches_engine(self):
        previous = os.environ.get("DB_ENGINE")
        try:
            os.environ["DB_ENGINE"] = "mysql"
            self.assertEqual(get_schema_path().name, "schema_mysql.sql")
            os.environ["DB_ENGINE"] = "sqlite"
            self.assertEqual(get_schema_path().name, "schema_sqlite.sql")
        finally:
            if previous is None:
                os.environ.pop("DB_ENGINE", None)
            else:
                os.environ["DB_ENGINE"] = previous

    def test_mysql_uses_percent_s_placeholders_and_commits(self):
        fake_cursor = mock.MagicMock()
        fake_cursor.lastrowid = 7
        fake_conn = mock.MagicMock()
        fake_conn.cursor.return_value = fake_cursor
        env = {"DB_ENGINE": "mysql", "DB_HOST": "localhost", "DB_PORT": "3307",
               "DB_NAME": "viajes_aventura", "DB_USER": "root", "DB_PASSWORD": ""}
        with mock.patch.dict(os.environ, env), \
                mock.patch("persistence.connection.pymysql.connect", return_value=fake_conn):
            created = DestinationService(DestinationRepository()).create("Santiago", "Chile", "", 1000)
        sql = fake_cursor.execute.call_args.args[0]
        self.assertIn("%s", sql)
        self.assertNotIn("?", sql)
        self.assertEqual(created.id, 7)
        fake_conn.commit.assert_called_once()
        fake_conn.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
