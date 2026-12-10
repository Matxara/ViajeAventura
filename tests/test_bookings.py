import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import DatabaseTestCase

from domain.booking import Booking, Passenger
from domain.errors import (AuthenticationError, BusinessRuleError, NotFoundError, PermissionDeniedError,
                           ValidationError)
from persistence import connection
from persistence.booking_repository import BookingRepository
from persistence.destination_repository import DestinationRepository
from persistence.package_repository import PackageRepository
from persistence.user_repository import UserRepository
from presentation.booking_menu import BookingMenu
from services.auth_service import AuthService
from services.booking_service import BookingService
from services.package_service import PackageService

TODAY = date(2026, 12, 2)
START, END = TODAY + timedelta(days=30), TODAY + timedelta(days=37)


class BookingBase(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        auth = AuthService(UserRepository())
        self.ana = auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        self.pedro = auth.register_customer("Pedro Soto", "pedro@correo.cl", "1234")
        self.packages = PackageRepository()
        self.package_service = PackageService(self.packages, DestinationRepository())
        self.bookings = BookingRepository()
        self.svc = BookingService(self.bookings, self.packages, today=lambda: TODAY)
        a = self.service.create(self.admin, "Santiago", "Chile", "", 100000)
        b = self.service.create(self.admin, "Mendoza", "Argentina", "", 150000)
        self.package = self.package_service.create_package(self.admin, "Cono Sur", "", [(a.id, 3), (b.id, None)])
        self.departure = self.package_service.schedule_departure(self.admin, self.package.id, START, END, None, 3)

    def seats_left(self, departure_id=None):
        departure = self.packages.find_departure(departure_id or self.departure.id)
        return departure.available_seats()


class BookingDomainTest(DatabaseTestCase):
    def test_total_is_price_times_passengers(self):
        b = Booking(1, 1, TODAY, 250000, [Passenger("Ana Pérez", "12.345.678-5"), Passenger("Luis Soto", "9.876.543-2")])
        self.assertEqual((b.passenger_count, b.total_cost), (2, 500000))

    def test_booking_needs_a_passenger(self):
        with self.assertRaises(ValidationError):
            Booking(1, 1, TODAY, 1000).validate()

    def test_repeated_document_in_same_booking(self):
        b = Booking(1, 1, TODAY, 1000, [Passenger("Ana Pérez", "12.345.678-5")])
        with self.assertRaises(ValidationError):
            b.add_passenger(Passenger("Otra Persona", "12345678-5"))

    def test_passenger_validation(self):
        for name, doc in (("", "12345678-5"), ("A", "12345678-5"), ("Ana Pérez", ""), ("Ana Pérez", "12"),
                          ("Ana Pérez", "no válido!"), ("Ana Pérez", None), (None, "12345678-5")):
            with self.subTest(name=name, doc=doc), self.assertRaises(ValidationError):
                Passenger(name, doc)

    def test_document_is_normalized(self):
        self.assertEqual(Passenger("Ana Pérez", " 12.345.678-k ").document_id, "12345678-K")


class BookingServiceTest(BookingBase):
    def book(self, user, *docs):
        return self.svc.book(user, self.departure.id, [(f"Pasajero {d}", d) for d in docs])

    def test_successful_booking_discounts_seats_and_stores_everything(self):
        booking = self.book(self.ana, "11111111-1", "22222222-2")
        self.assertEqual((booking.passenger_count, booking.total_cost, booking.seats_left), (2, 500000, 1))
        self.assertEqual(self.seats_left(), 1)
        saved = self.svc.get_booking(self.ana, booking.id)
        self.assertEqual((saved.customer_id, saved.package_name, saved.start_date, saved.price_per_person,
                          saved.total_cost, saved.status), (self.ana.id, "Cono Sur", START, 250000, 500000, "CONFIRMED"))
        self.assertEqual([p.document_id for p in saved.passengers], ["11111111-1", "22222222-2"])

    def test_mini_challenge_three_seats(self):
        self.assertEqual(self.book(self.ana, "11111111-1", "22222222-2").seats_left, 1)
        with self.assertRaises(BusinessRuleError) as ctx:
            self.book(self.pedro, "33333333-3", "44444444-4")
        self.assertIn("solo quedan 1 cupos", str(ctx.exception))
        self.assertEqual(self.seats_left(), 1)
        self.assertEqual(self.svc.list_my_bookings(self.pedro), [])
        self.assertEqual(self.book(self.pedro, "33333333-3").seats_left, 0)
        self.assertEqual(self.seats_left(), 0)

    def test_sold_out_departure_is_rejected(self):
        self.book(self.ana, "11111111-1", "22222222-2", "33333333-3")
        with self.assertRaises(BusinessRuleError) as ctx:
            self.book(self.pedro, "44444444-4")
        self.assertIn("agotada", str(ctx.exception))

    def test_database_blocks_overbooking_even_without_the_service_check(self):
        b = Booking(self.ana.id, self.departure.id, TODAY, 250000,
                    [Passenger(f"P{n}", f"1000000{n}-1") for n in range(4)])
        with self.assertRaises(BusinessRuleError):
            self.bookings.insert(b)
        self.assertEqual(self.seats_left(), 3)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM passengers")[0][0], 0)

    def test_seats_are_independent_per_departure(self):
        other = self.package_service.schedule_departure(
            self.admin, self.package.id, START + timedelta(days=30), END + timedelta(days=30), 280000, 5)
        self.book(self.ana, "11111111-1", "22222222-2", "33333333-3")
        self.assertEqual(self.seats_left(), 0)
        booking = self.svc.book(self.pedro, other.id, [("Pedro Soto", "44444444-4")])
        self.assertEqual((booking.seats_left, booking.price_per_person), (4, 280000))

    def test_booking_keeps_the_contracted_price_if_the_offer_changes(self):
        booking = self.book(self.ana, "11111111-1")
        self.sql("UPDATE departures SET price_per_person = 999999 WHERE id = ?", (self.departure.id,))
        saved = self.svc.get_booking(self.ana, booking.id)
        self.assertEqual((saved.price_per_person, saved.total_cost), (250000, 250000))

    def test_same_person_cannot_be_booked_twice_in_one_departure_but_can_in_another(self):
        self.book(self.ana, "11111111-1")
        with self.assertRaises(ValidationError):
            self.book(self.pedro, "11111111-1")
        other = self.package_service.schedule_departure(
            self.admin, self.package.id, START + timedelta(days=30), END + timedelta(days=30), None, 5)
        self.svc.book(self.pedro, other.id, [("Pasajero", "11111111-1")])
        self.assertEqual(self.seats_left(), 2)

    def test_invalid_passengers_do_not_consume_seats(self):
        for passengers in ([], [("", "11111111-1")], [("Ana", "1")], [("Ana Pérez", "11111111-1"), ("Luis Soto", "11111111-1")]):
            with self.subTest(passengers=passengers), self.assertRaises(ValidationError):
                self.svc.book(self.ana, self.departure.id, passengers)
        self.assertEqual(self.seats_left(), 3)

    def test_unknown_and_past_departures(self):
        with self.assertRaises(NotFoundError):
            self.svc.book(self.ana, 999, [("Ana Pérez", "11111111-1")])
        past = self.package_service.schedule_departure(
            self.admin, self.package.id, TODAY - timedelta(days=10), TODAY - timedelta(days=3), None, 5)
        with self.assertRaises(BusinessRuleError):
            self.svc.book(self.ana, past.id, [("Ana Pérez", "11111111-1")])

    def test_only_customers_can_book(self):
        with self.assertRaises(PermissionDeniedError):
            self.svc.book(self.admin, self.departure.id, [("Ana Pérez", "11111111-1")])
        with self.assertRaises(AuthenticationError):
            self.svc.book(None, self.departure.id, [("Ana Pérez", "11111111-1")])
        self.assertEqual(self.seats_left(), 3)

    def test_customer_sees_only_own_bookings(self):
        mine = self.book(self.ana, "11111111-1")
        theirs = self.book(self.pedro, "22222222-2")
        self.assertEqual([b.id for b in self.svc.list_my_bookings(self.ana)], [mine.id])
        self.assertEqual([b.id for b in self.svc.list_my_bookings(self.pedro)], [theirs.id])

    def test_customer_cannot_open_someone_elses_booking(self):
        theirs = self.book(self.pedro, "22222222-2")
        with self.assertRaises(NotFoundError):
            self.svc.get_booking(self.ana, theirs.id)
        with self.assertRaises(NotFoundError):
            self.svc.get_booking(self.ana, 999)
        self.assertEqual(self.svc.get_booking(self.admin, theirs.id).customer_name, "Pedro Soto")

    def test_admin_lists_all_and_customer_cannot(self):
        self.book(self.ana, "11111111-1")
        self.book(self.pedro, "22222222-2")
        self.assertEqual(len(self.svc.list_all_bookings(self.admin)), 2)
        self.assertEqual(len(self.svc.list_all_bookings(self.admin, self.package.id)), 2)
        self.assertEqual(self.svc.list_all_bookings(self.admin, 999), [])
        with self.assertRaises(PermissionDeniedError):
            self.svc.list_all_bookings(self.ana)
        with self.assertRaises(PermissionDeniedError):
            self.svc.list_my_bookings(self.admin)

    def test_data_survives_restart(self):
        booking = self.book(self.ana, "11111111-1", "22222222-2")
        fresh = BookingService(BookingRepository(), PackageRepository(), today=lambda: TODAY)
        history = fresh.list_my_bookings(self.ana)
        self.assertEqual([(b.id, b.passenger_count, b.total_cost) for b in history], [(booking.id, 2, 500000)])
        self.assertEqual(len(history[0].passengers), 2)
        self.assertEqual(self.seats_left(), 1)

    def test_package_listing_shows_the_seats_left(self):
        self.book(self.ana, "11111111-1")
        departure = self.package_service.get_package(self.ana, self.package.id).departures[0]
        self.assertEqual((departure.total_seats, departure.seats_taken, departure.available_seats()), (3, 1, 2))


class BookingMenuTest(BookingBase):
    def run_menu(self, user, action, answers):
        out, feed = [], iter(answers)
        menu = BookingMenu(self.svc, input_fn=lambda _p: next(feed), print_fn=out.append)
        getattr(menu, action)(user)
        return "\n".join(out)

    def test_customer_books_and_sees_history(self):
        text = self.run_menu(self.ana, "book", [str(self.departure.id), "2", "Ana Pérez", "11.111.111-1", "Luis Soto", "22.222.222-2"])
        self.assertIn("Reserva confirmada. Quedan 1 cupos en esa salida.", text)
        self.assertIn("Total: $500.000", text)
        history = self.run_menu(self.ana, "show_my_bookings", [])
        self.assertIn("Cono Sur", history)
        self.assertIn("Confirmada", history)
        detail = self.run_menu(self.ana, "show_detail", ["1"])
        self.assertIn("Luis Soto (22222222-2)", detail)

    def test_menu_shows_clear_messages_for_invalid_input(self):
        text = self.run_menu(self.ana, "book", ["abc", "9999", "cancelar"])
        self.assertIn("El identificador debe ser un número entero positivo.", text)
        self.assertIn("No existe una salida con ese identificador.", text)
        d = str(self.departure.id)
        text = self.run_menu(self.ana, "book", [d, "x", "0", "cancelar"])
        self.assertIn("La cantidad de pasajeros debe ser un número entero positivo.", text)
        text = self.run_menu(self.ana, "book", [d, "1", "Ana Pérez", "1", "cancelar"])
        self.assertIn("El documento del pasajero no es válido", text)
        text = self.run_menu(self.ana, "book", [d, "1", "", "A", "cancelar"])
        self.assertIn("El nombre del pasajero es obligatorio.", text)
        self.assertIn("El nombre del pasajero debe tener entre 2 y 100 caracteres.", text)
        text = self.run_menu(self.ana, "book", [d, "2", "Ana Pérez", "11111111-1", "Luis Soto", "11.111.111-1",
                                                "cancelar"])
        self.assertIn("Ese documento ya está en esta reserva.", text)
        self.assertNotIn("Traceback", text)
        self.assertEqual(self.seats_left(), 3)

    def test_menu_asks_again_and_books_after_fixing_each_field(self):
        d = str(self.departure.id)
        text = self.run_menu(self.ana, "book", [d, "5", "1", "Ana Pérez", "xx", "11111111-1"])
        self.assertIn("Solo quedan 3 cupos en esa salida.", text)
        self.assertIn("Reserva confirmada. Quedan 2 cupos", text)
        self.assertEqual(self.seats_left(), 2)

    def test_not_enough_seats_message(self):
        text = self.run_menu(self.ana, "book", [str(self.departure.id), "4", "cancelar"])
        self.assertIn("Solo quedan 3 cupos", text)
        self.assertEqual(self.seats_left(), 3)

    def test_empty_history_and_wrong_booking_number(self):
        self.assertIn("Todavía no tiene reservas.", self.run_menu(self.ana, "show_my_bookings", []))
        self.assertIn("No existe una reserva tuya", self.run_menu(self.ana, "show_detail", ["5"]))
        self.assertIn("El identificador debe ser un número entero positivo.",
                      self.run_menu(self.ana, "show_detail", ["x", "cancelar"]))

    def test_admin_sees_all_with_customer_names(self):
        self.svc.book(self.ana, self.departure.id, [("Ana Pérez", "11111111-1")])
        text = self.run_menu(self.admin, "show_all", [])
        self.assertIn("Cliente: Ana Pérez", text)
        self.assertIn("Todavía no hay reservas.", self.run_menu_with_empty())

    def run_menu_with_empty(self):
        self.sql("DELETE FROM passengers")
        self.sql("DELETE FROM bookings")
        return self.run_menu(self.admin, "show_all", [])

    def test_customer_cannot_use_admin_listing(self):
        self.assertIn("No se pudo completar la operación", self.run_menu(self.ana, "show_all", []))
