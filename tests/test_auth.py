import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import DatabaseTestCase

from domain import security
from domain.errors import AuthenticationError, DuplicateError, PermissionDeniedError, ValidationError
from domain.user import Administrator, Customer
from persistence import connection
from persistence.user_repository import UserRepository
from presentation.app_menu import AppMenu
from presentation.auth_menu import AuthMenu
from services.auth_service import AuthService
from services.permissions import require_admin, require_login


class PasswordTest(DatabaseTestCase):
    def test_hash_is_not_the_password_and_verifies(self):
        stored = security.hash_password("1234")
        self.assertNotIn("1234", stored)
        self.assertTrue(security.verify_password("1234", stored))
        self.assertFalse(security.verify_password("1235", stored))

    def test_same_password_gives_different_hashes(self):
        self.assertNotEqual(security.hash_password("1234"), security.hash_password("1234"))

    def test_malformed_hash_never_verifies(self):
        for bad in ("", "abc", "a$b$c$d", None):
            self.assertFalse(security.verify_password("1234", bad))

    def test_password_policy(self):
        for bad in ("", "12345", "abcd", "12a4", "1 2", "-123", "１２３", None):
            with self.subTest(password=bad), self.assertRaises(ValidationError):
                security.validate_password(bad)
        for good in ("1", "12", "1234", "0000"):
            security.validate_password(good)


class AuthServiceTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.users = UserRepository()
        self.auth = AuthService(self.users)

    def test_register_and_login(self):
        self.auth.register_customer("Ana Pérez", "Ana@Correo.cl ", "1234")
        user = self.auth.login("ana@correo.cl", "1234")
        self.assertIsInstance(user, Customer)
        self.assertFalse(user.can_manage_catalog())

    def test_administrator_role(self):
        self.auth.register_administrator("Admin", "admin@viajes.cl", "1234")
        user = self.auth.login("admin@viajes.cl", "1234")
        self.assertIsInstance(user, Administrator)
        self.assertTrue(user.can_manage_catalog())
        self.assertTrue(self.auth.has_administrator())

    def test_password_is_stored_as_hash(self):
        self.auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        stored = self.sql("SELECT password_hash FROM users")[0][0]
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        self.assertNotIn("1234", stored)

    def test_duplicate_email_rejected(self):
        self.auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        with self.assertRaises(DuplicateError):
            self.auth.register_customer("Otra Ana", "ANA@correo.cl", "5678")

    def test_invalid_registration_data(self):
        for name, email, password in (("", "a@b.cl", "1234"), ("Ana", "sin-arroba", "1234"),
                                      ("Ana", "a@b.cl", "abcd")):
            with self.subTest(email=email), self.assertRaises(ValidationError):
                self.auth.register_customer(name, email, password)

    def test_wrong_password_and_unknown_email_give_the_same_message(self):
        self.auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        messages = []
        for email, password in (("ana@correo.cl", "9999"), ("nadie@correo.cl", "1234")):
            with self.assertRaises(AuthenticationError) as ctx:
                self.auth.login(email, password)
            messages.append(str(ctx.exception))
        self.assertEqual(messages[0], messages[1])

    def test_sql_injection_in_login_does_nothing(self):
        self.auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        for email in ("' OR 1=1 --", "ana@correo.cl' --", "x'; DROP TABLE users; --"):
            with self.subTest(email=email), self.assertRaises(AuthenticationError):
                self.auth.login(email, "cualquiera1")
        self.assertEqual(self.users.count_by_role("CUSTOMER"), 1)

    def test_login_with_empty_values(self):
        with self.assertRaises(AuthenticationError):
            self.auth.login("", "")
        with self.assertRaises(AuthenticationError):
            self.auth.login(None, None)

    def test_has_no_administrator_at_start(self):
        self.assertFalse(self.auth.has_administrator())

    def test_users_survive_restart(self):
        self.auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        self.assertEqual(AuthService(UserRepository()).login("ana@correo.cl", "1234").full_name, "Ana Pérez")


class PermissionsTest(DatabaseTestCase):
    def test_require_login(self):
        with self.assertRaises(AuthenticationError):
            require_login(None)
        self.assertIs(require_login(self.customer), self.customer)

    def test_require_admin(self):
        with self.assertRaises(PermissionDeniedError):
            require_admin(self.customer)
        with self.assertRaises(AuthenticationError):
            require_admin(None)
        self.assertIs(require_admin(self.admin), self.admin)

    def test_customer_cannot_manage_destinations(self):
        with self.assertRaises(PermissionDeniedError):
            self.service.create(self.customer, "Santiago", "Chile", "", 1000)
        with self.assertRaises(PermissionDeniedError):
            self.service.list_destinations(self.customer)
        with self.assertRaises(AuthenticationError):
            self.service.create(None, "Santiago", "Chile", "", 1000)
        self.assertEqual(self.service.list_destinations(self.admin), [])


class LoginMenuTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.auth = AuthService(UserRepository())
        self.auth.register_administrator("Admin", "admin@viajes.cl", "1234")
        self.auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")

    def build(self, inputs, secrets):
        out, feed, secret_feed = [], iter(inputs), iter(secrets)
        auth_menu = AuthMenu(self.auth, input_fn=lambda _p: next(feed),
                             secret_fn=lambda _p: next(secret_feed), print_fn=out.append)
        return auth_menu, out

    def test_login_success_and_failure(self):
        menu, out = self.build(["ana@correo.cl", "ana@correo.cl"], ["1234", "9999"])
        self.assertIsNotNone(menu.login())
        self.assertIsNone(menu.login())
        self.assertIn("Correo o contraseña incorrectos.", out)

    def test_register_password_mismatch_asks_again(self):
        menu, out = self.build(["Luis Soto", "luis@correo.cl"], ["1234", "9999", "1234", "1234"])
        self.assertIsNotNone(menu.register())
        self.assertIn("Las contraseñas no coinciden.", "\n".join(out))
        self.assertIsNotNone(self.auth.login("luis@correo.cl", "1234"))

    def test_each_field_is_checked_before_the_next_one(self):
        menu, out = self.build(["", "L", "Luis Soto", "sin-arroba", "ana@correo.cl", "luis@correo.cl"],
                               ["12345", "abcd", "", "1234", "1234"])
        user = menu.register()
        text = "\n".join(out)
        self.assertIsNotNone(user)
        self.assertIn("El nombre es obligatorio.", text)
        self.assertIn("El nombre debe tener entre 2 y 100 caracteres.", text)
        self.assertIn("El correo no tiene un formato válido", text)
        self.assertIn("Ya existe una cuenta con ese correo.", text)
        self.assertIn("La contraseña debe tener entre 1 y 4 dígitos.", text)
        self.assertIn("La contraseña solo puede tener números", text)
        self.assertIn("La contraseña es obligatoria.", text)
        self.assertEqual(user.email, "luis@correo.cl")

    def test_cancel_returns_without_creating_the_account(self):
        menu, out = self.build(["Luis Soto", "cancelar"], [])
        self.assertIsNone(menu.register())
        self.assertIn("Operación cancelada.", "\n".join(out))
        self.assertIsNone(self.auth.repository.find_by_email("luis@correo.cl"))

    def test_create_administrator_validates_each_entry(self):
        menu, out = self.build(["", "Admin Viajes", "admin", "jefe@viajes.cl"], ["99999", "1234", "1234"])
        admin = menu.create_administrator()
        self.assertEqual(admin.role, "ADMIN")
        self.assertIn("El nombre es obligatorio.", "\n".join(out))
        self.assertIn("entre 1 y 4 dígitos", "\n".join(out))

    def test_register_success(self):
        menu, out = self.build(["Luis Soto", "luis@correo.cl"], ["1234", "1234"])
        self.assertIsNotNone(menu.register())
        self.assertIsNotNone(self.auth.login("luis@correo.cl", "1234"))

    def test_customer_menu_has_no_admin_options(self):
        shown = []
        auth_menu, _ = self.build(["ana@correo.cl"], ["1234"])
        package_menu, booking_menu, destination_menu = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
        answers = iter(["1", "1", "2", "9", "0", "0"])
        app = AppMenu(auth_menu, destination_menu, package_menu, booking_menu, mock.MagicMock(), mock.MagicMock(),
                      input_fn=lambda _p: next(answers), print_fn=shown.append)
        app.run()
        package_menu.show_offer.assert_called_once()
        booking_menu.book.assert_called_once()
        destination_menu.run.assert_not_called()
        package_menu.run_admin.assert_not_called()
        booking_menu.show_all.assert_not_called()
        self.assertTrue(any("Opción no válida" in line for line in shown))

    def test_admin_menu_reaches_admin_options_only(self):
        auth_menu, _ = self.build(["admin@viajes.cl"], ["1234"])
        package_menu, booking_menu, destination_menu = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
        answers = iter(["1", "1", "2", "3", "0", "0"])
        app = AppMenu(auth_menu, destination_menu, package_menu, booking_menu, mock.MagicMock(), mock.MagicMock(),
                      input_fn=lambda _p: next(answers), print_fn=lambda _t: None)
        app.run()
        destination_menu.run.assert_called_once()
        package_menu.run_admin.assert_called_once()
        booking_menu.show_all.assert_called_once()
        booking_menu.book.assert_not_called()
