import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from base import DatabaseTestCase

from domain.destination import Destination
from domain.errors import (BusinessRuleError, DuplicateError, NotFoundError, PermissionDeniedError,
                           ValidationError)
from domain.package import Departure, Package
from persistence import connection
from persistence.destination_repository import DestinationRepository
from persistence.package_repository import PackageRepository
from persistence.user_repository import UserRepository
from presentation.common import parse_date
from presentation.package_menu import PackageMenu
from services.auth_service import AuthService
from services.package_service import PackageService


def dest(id, cost, name="X"):
    return Destination(name, "Chile", "", cost, id=id)


class PackageDomainTest(DatabaseTestCase):
    def test_cost_is_the_sum_of_destinations(self):
        p = Package("Cono Sur")
        p.add_stop(dest(1, 100000, "Santiago"))
        p.add_stop(dest(2, 150000, "Mendoza"))
        self.assertEqual(p.calculate_cost_per_person(), 250000)

    def test_needs_at_least_two_destinations(self):
        p = Package("Cono Sur")
        p.add_stop(dest(1, 100000))
        self.assertFalse(p.is_valid())
        with self.assertRaises(ValidationError):
            p.validate()

    def test_stops_keep_visiting_order(self):
        p = Package("Cono Sur")
        p.add_stop(dest(5, 1000, "A"))
        p.add_stop(dest(3, 1000, "B"))
        self.assertEqual([(s.visit_order, s.destination.id) for s in p.stops], [(1, 5), (2, 3)])

    def test_repeated_or_retired_destination_rejected(self):
        p = Package("Cono Sur")
        p.add_stop(dest(1, 1000))
        with self.assertRaises(ValidationError):
            p.add_stop(dest(1, 1000))
        retired = dest(2, 1000)
        retired.retire()
        with self.assertRaises(BusinessRuleError):
            p.add_stop(retired)

    def test_invalid_nights(self):
        for nights in (0, -1, 400, "3"):
            with self.subTest(nights=nights), self.assertRaises(ValidationError):
                Package("P").add_stop(dest(1, 1000), nights)

    def test_package_name_required(self):
        for name in ("", "   ", None):
            with self.assertRaises(ValidationError):
                Package(name)

    def test_departure_rules(self):
        ok = Departure(date(2027, 1, 5), date(2027, 1, 12), 250000, 10)
        self.assertEqual(ok.available_seats(), 10)
        with self.assertRaises(ValidationError):
            Departure(date(2027, 1, 12), date(2027, 1, 5), 250000, 10)
        Departure(date(2027, 1, 5), date(2027, 1, 5), 250000, 10)
        for seats in (0, -3, 1.5, "10"):
            with self.subTest(seats=seats), self.assertRaises(ValidationError):
                Departure(date(2027, 1, 5), date(2027, 1, 12), 250000, seats)
        for price in (0, -1, "100", None):
            with self.subTest(price=price), self.assertRaises(ValidationError):
                Departure(date(2027, 1, 5), date(2027, 1, 12), price, 5)
        with self.assertRaises(ValidationError):
            Departure("2027-01-05", date(2027, 1, 12), 100, 5)

    def test_available_seats_and_sold_out(self):
        d = Departure(date(2027, 1, 5), date(2027, 1, 12), 1000, 10, seats_taken=4)
        self.assertEqual(d.available_seats(), 6)
        self.assertTrue(d.has_seats(6))
        self.assertFalse(d.has_seats(7))
        self.assertFalse(d.is_sold_out())
        self.assertTrue(Departure(date(2027, 1, 5), date(2027, 1, 12), 1000, 10, seats_taken=10).is_sold_out())

    def test_same_start_date_twice_rejected(self):
        p = Package("P")
        p.schedule_departure(date(2027, 1, 5), date(2027, 1, 12), 1000, 5)
        with self.assertRaises(ValidationError):
            p.schedule_departure(date(2027, 1, 5), date(2027, 1, 20), 1000, 5)


class PackageServiceTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.destinations = DestinationRepository()
        self.packages = PackageRepository()
        self.svc = PackageService(self.packages, self.destinations)
        self.santiago = self.service.create(self.admin, "Santiago", "Chile", "", 100000)
        self.mendoza = self.service.create(self.admin, "Mendoza", "Argentina", "", 150000)
        self.baires = self.service.create(self.admin, "Buenos Aires", "Argentina", "", 200000)

    def make_package(self, name="Cono Sur"):
        return self.svc.create_package(self.admin, name, "Ruta andina",
                                       [(self.santiago.id, 3), (self.mendoza.id, None)])

    def test_create_package_and_read_it_back(self):
        created = self.make_package()
        loaded = self.svc.get_package(self.customer, created.id)
        self.assertEqual(loaded.name, "Cono Sur")
        self.assertEqual([(s.visit_order, s.destination.name, s.nights) for s in loaded.stops],
                         [(1, "Santiago", 3), (2, "Mendoza", None)])
        self.assertEqual(loaded.calculate_cost_per_person(), 250000)

    def test_route_order_is_the_order_given(self):
        created = self.svc.create_package(self.admin, "Al revés", "", [(self.mendoza.id, None), (self.santiago.id, None)])
        names = [s.destination.name for s in self.svc.get_package(self.admin, created.id).stops]
        self.assertEqual(names, ["Mendoza", "Santiago"])

    def test_package_without_destinations_or_with_one_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.svc.create_package(self.admin, "Vacío", "", [])
        with self.assertRaises(ValidationError):
            self.svc.create_package(self.admin, "Uno", "", [(self.santiago.id, None)])
        self.assertEqual(self.svc.list_packages(self.admin), [])

    def test_unknown_destination_rejected_and_nothing_saved(self):
        with self.assertRaises(NotFoundError):
            self.svc.create_package(self.admin, "Raro", "", [(self.santiago.id, None), (999, None)])
        self.assertEqual(self.svc.list_packages(self.admin), [])

    def test_retired_destination_cannot_be_used_in_new_package(self):
        self.add_package_using(self.baires.id)
        self.service.retire_or_delete(self.admin, self.baires.id)
        with self.assertRaises(BusinessRuleError):
            self.svc.create_package(self.admin, "Nuevo", "", [(self.santiago.id, None), (self.baires.id, None)])

    def test_duplicate_package_name_rejected(self):
        self.make_package()
        with self.assertRaises(DuplicateError):
            self.make_package("cono sur")

    def test_schedule_departure_uses_package_cost_by_default(self):
        pkg = self.make_package()
        dep = self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 10)
        self.assertEqual(dep.price_per_person, 250000)
        loaded = self.svc.get_package(self.admin, pkg.id).departures[0]
        self.assertEqual((loaded.start_date, loaded.end_date, loaded.total_seats, loaded.available_seats()),
                         (date(2027, 1, 5), date(2027, 1, 12), 10, 10))

    def test_departures_of_same_package_have_independent_seats_and_prices(self):
        pkg = self.make_package()
        a = self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), 250000, 3)
        b = self.svc.schedule_departure(self.admin, pkg.id, date(2027, 2, 5), date(2027, 2, 12), 280000, 8)
        self.assertNotEqual(a.id, b.id)
        departures = self.svc.get_package(self.admin, pkg.id).departures
        self.assertEqual([(d.total_seats, d.price_per_person) for d in departures], [(3, 250000), (8, 280000)])

    def test_invalid_departure_is_rejected_and_not_saved(self):
        pkg = self.make_package()
        with self.assertRaises(ValidationError):
            self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 12), date(2027, 1, 5), None, 10)
        with self.assertRaises(ValidationError):
            self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 0)
        self.assertEqual(self.svc.get_package(self.admin, pkg.id).departures, [])

    def test_duplicate_departure_date_rejected_by_service_and_database(self):
        pkg = self.make_package()
        self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 10)
        with self.assertRaises(ValidationError):
            self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 20), None, 10)
        with self.assertRaises(DuplicateError):
            self.packages.insert_departure(Departure(date(2027, 1, 5), date(2027, 1, 20), 1000, 5, package_id=pkg.id))

    def test_departure_for_unknown_package(self):
        with self.assertRaises(NotFoundError):
            self.svc.schedule_departure(self.admin, 99, date(2027, 1, 5), date(2027, 1, 12), None, 10)

    def test_availability_counts_confirmed_bookings_only(self):
        pkg = self.make_package()
        dep = self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 10)
        auth = AuthService(UserRepository())
        ana = auth.register_customer("Ana Pérez", "ana@correo.cl", "1234")
        for count, status in ((4, "CONFIRMED"), (3, "CANCELLED")):
            self.sql("INSERT INTO bookings (customer_id, departure_id, booking_date, passenger_count, "
                     "price_per_person, total_cost, status) VALUES (?, ?, '2026-12-02', ?, 250000, ?, ?)",
                     (ana.id, dep.id, count, count * 250000, status))
        loaded = self.svc.get_package(self.admin, pkg.id).departures[0]
        self.assertEqual((loaded.seats_taken, loaded.available_seats()), (4, 6))

    def test_only_admin_manages_packages_but_customer_can_see_them(self):
        with self.assertRaises(PermissionDeniedError):
            self.svc.create_package(self.customer, "Hack", "", [(self.santiago.id, None), (self.mendoza.id, None)])
        pkg = self.make_package()
        with self.assertRaises(PermissionDeniedError):
            self.svc.schedule_departure(self.customer, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 10)
        with self.assertRaises(PermissionDeniedError):
            self.svc.list_available_destinations(self.customer)
        self.assertEqual(len(self.svc.list_packages(self.customer)), 1)

    def test_package_data_survives_restart(self):
        pkg = self.make_package()
        self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 10)
        fresh = PackageService(PackageRepository(), DestinationRepository())
        loaded = fresh.list_packages(self.customer)
        self.assertEqual((loaded[0].name, len(loaded[0].stops), len(loaded[0].departures)), ("Cono Sur", 2, 1))

    def test_package_keeps_retired_destination_in_its_route(self):
        pkg = self.make_package()
        self.service.retire_or_delete(self.admin, self.santiago.id)
        stops = self.svc.get_package(self.admin, pkg.id).stops
        self.assertEqual([s.destination.name for s in stops], ["Santiago", "Mendoza"])
        self.assertFalse(stops[0].destination.active)


class PackageMenuTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.svc = PackageService(PackageRepository(), DestinationRepository())
        self.service.create(self.admin, "Santiago", "Chile", "", 100000)
        self.service.create(self.admin, "Mendoza", "Argentina", "", 150000)

    def run_admin(self, answers):
        out, feed = [], iter(answers)
        PackageMenu(self.svc, input_fn=lambda _p: next(feed), print_fn=out.append).run_admin(self.admin)
        return "\n".join(out)

    def test_full_admin_flow(self):
        text = self.run_admin([
            "1", "Cono Sur", "Ruta andina", "1,2", "3", "",
            "2", "1", "05-01-2027", "12-01-2027", "", "10",
            "3", "0"])
        self.assertIn("Paquete creado con el identificador 1. Costo por persona: $250.000.", text)
        self.assertIn("Salida 1 programada del 05-01-2027 al 12-01-2027 con 10 cupos a $250.000 por persona.", text)
        self.assertIn("1. Santiago (Chile, 3 noches) → 2. Mendoza (Argentina)", text)
        self.assertIn("10 de 10 cupos disponibles", text)

    def test_menu_continues_after_invalid_input(self):
        text = self.run_admin([
            "1", "Cono Sur", "", "1", "1,1", "1,9", "1,2", "x", "0", "400", "cancelar",
            "2",
            "9", "0"])
        self.assertIn("al menos 2 destinos", text)
        self.assertIn("Hay un destino repetido", text)
        self.assertIn("no están en la lista de destinos disponibles: 9", text)
        self.assertIn("Las noches debe ser un número entero positivo.", text)
        self.assertIn("Las noches debe estar entre 1 y 365.", text)
        self.assertIn("Operación cancelada.", text)
        self.assertIn("Primero cree un paquete.", text)
        self.assertIn("Opción no válida", text)
        self.assertNotIn("Traceback", text)

    def test_invalid_dates_and_seats_show_messages(self):
        self.svc.create_package(self.admin, "Cono Sur", "", [(1, None), (2, None)])
        text = self.run_admin([
            "2", "9", "1", "31-02-2027", "12-01-2027", "05-01-2027", "12-01-2027",
            "abc", "", "0", "10",
            "2", "1", "12-01-2027", "cancelar",
            "0"])
        self.assertIn("No existe un paquete con ese identificador.", text)
        self.assertIn("La fecha de inicio no es válida.", text)
        self.assertIn("anterior a la de inicio", text)
        self.assertIn("El costo por persona debe ser un número", text)
        self.assertIn("El cupo debe ser un número entero positivo.", text)
        self.assertIn("Salida 1 programada", text)
        self.assertIn("ya tiene una salida con esa fecha de inicio", text)

    def test_customer_sees_offer_with_sold_out_label(self):
        pkg = self.svc.create_package(self.admin, "Cono Sur", "", [(1, None), (2, None)])
        self.svc.schedule_departure(self.admin, pkg.id, date(2027, 1, 5), date(2027, 1, 12), None, 2)
        out = []
        PackageMenu(self.svc, print_fn=out.append).show_offer(self.customer)
        self.assertIn("2 de 2 cupos disponibles", "\n".join(out))

    def test_empty_offer_message(self):
        out = []
        PackageMenu(self.svc, print_fn=out.append).show_offer(self.customer)
        self.assertIn("Todavía no hay paquetes registrados.", out)

    def test_not_logged_user_cannot_see_offer(self):
        out = []
        PackageMenu(self.svc, print_fn=out.append).show_offer(None)
        self.assertIn("Debe iniciar sesión", "\n".join(out))


class DateParsingTest(DatabaseTestCase):
    def test_accepted_formats(self):
        for text in ("05-01-2027", "05/01/2027", "2027-01-05", " 05-01-2027 "):
            self.assertEqual(parse_date(text), date(2027, 1, 5))

    def test_rejected(self):
        for text in ("", "mañana", "32-01-2027", "05-13-2027"):
            with self.assertRaises(ValidationError):
                parse_date(text)
