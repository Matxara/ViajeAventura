import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from domain.booking import clean_document, clean_person_name
from domain.destination import COST_MAX, clean_cost, clean_text
from domain.errors import ValidationError
from domain.package import DESCRIPTION_MAX, NAME_MAX, clean_package_description, clean_package_name
from domain.security import validate_password
from domain.user import EMAIL_MAX, clean_email, clean_name
from presentation.common import ID_MAX, parse_cost, parse_date, parse_id, parse_positive_int


class FieldLimitsTest(unittest.TestCase):
    def assertRejects(self, function, *values):
        for value in values:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                function(value)

    def test_account_name(self):
        self.assertRejects(clean_name, "", "  ", "A", "1234", "!!!!", "x" * 101)
        self.assertEqual(clean_name("  Ana Pérez  "), "Ana Pérez")
        self.assertEqual(clean_name("x" * 100), "x" * 100)

    def test_account_email(self):
        local = "a" * (EMAIL_MAX - len("@b.cl") + 1)
        self.assertRejects(clean_email, "", "sin-arroba", "a@b", "a b@c.cl", local + "@b.cl")
        self.assertEqual(clean_email("  ANA@Correo.CL "), "ana@correo.cl")

    def test_password_is_1_to_4_digits(self):
        self.assertRejects(validate_password, "", "12345", "12a4", "-1", "١٢٣")
        validate_password("1")
        validate_password("0000")

    def test_passenger_fields(self):
        self.assertRejects(clean_person_name, "", "A", "1234", "x" * 101)
        self.assertRejects(clean_document, "", "1234", "ab", "12.345.678-5!", "1" * 21)
        self.assertEqual(clean_document("12.345.678-5"), "12345678-5")

    def test_destination_and_package_text(self):
        self.assertRejects(lambda v: clean_text(v, "El nombre", 100, True), "", "123", "x" * 101)
        self.assertRejects(lambda v: clean_text(v, "La descripción", 500, False), "x" * 501)
        self.assertRejects(clean_package_name, "", "999", "x" * (NAME_MAX + 1))
        self.assertRejects(clean_package_description, "x" * (DESCRIPTION_MAX + 1))
        self.assertEqual(clean_text("", "La descripción", 500, False), "")

    def test_numbers_and_ids_typed_in_menus(self):
        self.assertRejects(parse_id, "", "0", "-1", "abc", "1.5", "²", "٣", str(ID_MAX + 1), "9" * 30)
        self.assertEqual(parse_id(str(ID_MAX)), ID_MAX)
        self.assertRejects(lambda v: parse_positive_int(v, "El cupo"), "", "0", "-3", "x", "2,5", "²", "9" * 30)
        self.assertRejects(lambda v: clean_cost(parse_cost(v)), "", "abc", "0", "-5", str(COST_MAX + 1), "nan", "inf")
        self.assertRejects(lambda v: parse_date(v, "La fecha"), "", "31-02-2027", "mañana", "5/1/27")


if __name__ == "__main__":
    unittest.main()
