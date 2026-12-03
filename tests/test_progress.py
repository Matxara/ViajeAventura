import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_bookings import BookingBase, TODAY, START

from domain.booking import Passenger
from domain.destination import Destination
from domain.errors import (AuthenticationError, NotFoundError, PermissionDeniedError, ValidationError)
from domain.package import PackageStop
from domain.progress import StageStatus as S, TripStatus as T
from persistence import connection
from persistence.progress_repository import ProgressRepository
from presentation.progress_menu import ProgressMenu
from services.progress_service import ProgressService

NOW = datetime(2027, 1, 6, 10, 30, 0)


def passenger_with_stops(n=3, status="CONFIRMED"):
    p = Passenger("Ana Pérez", "11111111-1")
    p.booking_status = status
    p.stops = [PackageStop(Destination(f"D{i}", "Chile", "", 1000, id=i), i) for i in range(1, n + 1)]
    return p


class PassengerProgressDomainTest(BookingBase):
    def setUp(self):
        super().setUp()
        self.p = passenger_with_stops()

    def rec(self, destination_id, status):
        return self.p.record_progress(destination_id, status, "2027-01-06 10:30:00", self.admin_with_id())

    def admin_with_id(self):
        self.admin.id = 1
        return self.admin

    def test_starts_pending(self):
        self.assertEqual(self.p.get_trip_status(), T.PENDING)
        self.assertEqual(self.p.completed_stops(), [])
        self.assertIsNone(self.p.current_stop())

    def test_normal_route_in_order(self):
        self.rec(1, S.IN_PROGRESS)
        self.assertEqual((self.p.get_trip_status(), self.p.current_stop().destination.id), (T.TRAVELING, 1))
        self.rec(1, S.COMPLETED)
        self.assertEqual(self.p.get_trip_status(), T.TRAVELING)  # one done, none in progress yet
        self.rec(2, S.IN_PROGRESS)
        self.rec(2, S.COMPLETED)
        self.rec(3, S.IN_PROGRESS)
        self.rec(3, S.COMPLETED)
        self.assertEqual((self.p.get_trip_status(), len(self.p.completed_stops())), (T.FINISHED, 3))

    def test_cannot_skip_stages(self):
        with self.assertRaises(ValidationError):
            self.rec(2, S.IN_PROGRESS)
        with self.assertRaises(ValidationError):
            self.rec(2, S.COMPLETED)
        self.rec(1, S.COMPLETED)
        with self.assertRaises(ValidationError):
            self.rec(3, S.COMPLETED)
        self.assertEqual(len(self.p.completed_stops()), 1)  # failed attempts changed nothing

    def test_only_one_stage_in_progress(self):
        self.rec(1, S.IN_PROGRESS)
        with self.assertRaises(ValidationError):
            self.rec(2, S.IN_PROGRESS)

    def test_cannot_reopen_an_earlier_stage_if_later_ones_advanced(self):
        self.rec(1, S.COMPLETED)
        self.rec(2, S.IN_PROGRESS)
        with self.assertRaises(ValidationError):
            self.rec(1, S.PENDING)
        self.rec(2, S.PENDING)  # the last advanced stage can be corrected
        self.rec(1, S.PENDING)
        self.assertEqual(self.p.get_trip_status(), T.PENDING)

    def test_invalid_status_unknown_stage_and_cancelled_booking(self):
        with self.assertRaises(ValidationError):
            self.rec(1, "DONE")
        with self.assertRaises(ValidationError):
            self.rec(99, S.COMPLETED)
        with self.assertRaises(ValidationError):
            passenger_with_stops(status="CANCELLED").record_progress(1, S.COMPLETED, "x", self.admin_with_id())

    def test_record_keeps_responsible_and_date(self):
        record = self.rec(1, S.COMPLETED)
        self.assertEqual((record.recorded_by_id, record.recorded_at), (1, "2027-01-06 10:30:00"))


class ProgressServiceTest(BookingBase):
    def setUp(self):
        super().setUp()
        self.progress = ProgressRepository()
        self.tracking = ProgressService(self.progress, self.svc, now=lambda: NOW)
        # the administrator must exist in the database to be registered as responsible
        from services.auth_service import AuthService
        from persistence.user_repository import UserRepository
        self.real_admin = AuthService(UserRepository()).register_administrator("Admin Viajes", "admin@viajes.cl", "clave1234")
        self.booking = self.svc.book(self.ana, self.departure.id, [("Ana Pérez", "11111111-1"), ("Luis Soto", "22222222-2")])
        self.ana_p, self.luis_p = self.progress.find_by_booking(self.booking.id)
        self.santiago, self.mendoza = self.ana_p.stops[0].destination.id, self.ana_p.stops[1].destination.id

    def test_admin_registers_progress_and_it_is_stored_with_date_and_responsible(self):
        updated = self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.COMPLETED)
        self.assertEqual(updated.get_trip_status(), T.TRAVELING)
        saved = self.progress.find_passenger(self.ana_p.id).progress[self.santiago]
        self.assertEqual((saved.status, saved.recorded_at, saved.recorded_by_name),
                         (S.COMPLETED, "2027-01-06 10:30:00", "Admin Viajes"))

    def test_progress_belongs_to_the_passenger_not_the_whole_booking(self):
        self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.COMPLETED)
        luis = self.progress.find_passenger(self.luis_p.id)
        self.assertEqual((luis.get_trip_status(), len(luis.completed_stops())), (T.PENDING, 0))

    def test_updating_a_stage_keeps_a_single_row(self):
        self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.IN_PROGRESS)
        self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.COMPLETED)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM stage_progress")[0][0], 1)

    def test_full_trip_to_finished_and_survives_restart(self):
        for destination in (self.santiago, self.mendoza):
            self.tracking.record_progress(self.real_admin, self.ana_p.id, destination, S.IN_PROGRESS)
            self.tracking.record_progress(self.real_admin, self.ana_p.id, destination, S.COMPLETED)
        fresh = ProgressService(ProgressRepository(), self.svc)
        _, passengers = fresh.get_booking_progress(self.ana, self.booking.id)
        by_name = {p.full_name: p.get_trip_status() for p in passengers}
        self.assertEqual(by_name, {"Ana Pérez": T.FINISHED, "Luis Soto": T.PENDING})

    def test_invalid_order_is_rejected_and_nothing_is_saved(self):
        with self.assertRaises(ValidationError):
            self.tracking.record_progress(self.real_admin, self.ana_p.id, self.mendoza, S.COMPLETED)
        self.assertEqual(self.progress.find_passenger(self.ana_p.id).progress, {})

    def test_stage_of_another_package_is_rejected(self):
        outsider = self.service.create(self.admin, "Lima", "Perú", "", 50000)
        with self.assertRaises(ValidationError):
            self.tracking.record_progress(self.real_admin, self.ana_p.id, outsider.id, S.IN_PROGRESS)

    def test_customer_cannot_register_progress(self):
        with self.assertRaises(PermissionDeniedError):
            self.tracking.record_progress(self.ana, self.ana_p.id, self.santiago, S.COMPLETED)
        with self.assertRaises(AuthenticationError):
            self.tracking.record_progress(None, self.ana_p.id, self.santiago, S.COMPLETED)
        self.assertEqual(self.progress.find_passenger(self.ana_p.id).progress, {})

    def test_unknown_passenger(self):
        with self.assertRaises(NotFoundError):
            self.tracking.record_progress(self.real_admin, 999, self.santiago, S.COMPLETED)

    def test_customer_sees_progress_of_own_trip_only(self):
        self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.COMPLETED)
        _, passengers = self.tracking.get_booking_progress(self.ana, self.booking.id)
        self.assertEqual(passengers[0].get_trip_status(), T.TRAVELING)
        with self.assertRaises(NotFoundError):
            self.tracking.get_booking_progress(self.pedro, self.booking.id)
        _, as_admin = self.tracking.get_booking_progress(self.real_admin, self.booking.id)
        self.assertEqual(len(as_admin), 2)

    def test_departure_progress_does_not_mix_between_trips(self):
        other = self.package_service.schedule_departure(
            self.admin, self.package.id, START.replace(year=START.year + 1), START.replace(year=START.year + 1), None, 5)
        other_booking = self.svc.book(self.pedro, other.id, [("Pedro Soto", "33333333-3")])
        self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.COMPLETED)
        _, passengers = self.tracking.get_booking_progress(self.pedro, other_booking.id)
        self.assertEqual(passengers[0].get_trip_status(), T.PENDING)

    def test_database_rejects_a_stage_that_is_not_in_the_route(self):
        outsider = self.service.create(self.admin, "Lima", "Perú", "", 50000)
        with self.assertRaises(connection.INTEGRITY_ERRORS):
            self.sql("INSERT INTO stage_progress (passenger_id, package_id, destination_id, status, "
                     "recorded_at, recorded_by) VALUES (?, ?, ?, 'COMPLETED', '2027-01-06 10:00:00', ?)",
                     (self.ana_p.id, self.package.id, outsider.id, self.real_admin.id))


class ProgressMenuTest(ProgressServiceTest):
    def run_menu(self, user, action, answers):
        out, feed = [], iter(answers)
        menu = ProgressMenu(self.tracking, input_fn=lambda _p: next(feed), print_fn=out.append)
        getattr(menu, action)(user)
        return "\n".join(out)

    def test_admin_registers_for_one_passenger_and_customer_sees_it(self):
        text = self.run_menu(self.real_admin, "record_progress", [str(self.booking.id), "1", "1", "3"])
        self.assertIn("Avance registrado para Ana Pérez: Santiago → Completada. Estado del viaje: Viajando.", text)
        shown = self.run_menu(self.ana, "show_booking_progress", [str(self.booking.id)])
        self.assertIn("Ana Pérez (11111111-1) — Viajando", shown)
        self.assertIn("1. Santiago (Chile): Completada — 2027-01-06 10:30 (registró: Admin Viajes)", shown)
        self.assertIn("2. Mendoza (Argentina): Pendiente", shown)
        self.assertIn("Luis Soto (22222222-2) — Pendiente", shown)

    def test_admin_registers_for_all_and_failures_are_reported_per_passenger(self):
        self.tracking.record_progress(self.real_admin, self.ana_p.id, self.santiago, S.COMPLETED)
        # stage 2 "in progress" works for Ana but not for Luis (stage 1 still pending)
        text = self.run_menu(self.real_admin, "record_progress", [str(self.booking.id), "t", "2", "2"])
        self.assertIn("Avance registrado para Ana Pérez", text)
        self.assertIn("No se pudo registrar el avance de Luis Soto", text)
        self.assertNotIn("Traceback", text)

    def test_invalid_menu_input_shows_messages(self):
        for answers, expected in (
                (["abc"], "El identificador debe ser un número entero positivo."),
                (["999"], "No existe una reserva"),
                ([str(self.booking.id), "9"], "Elija el número de uno de los pasajeros"),
                ([str(self.booking.id), "1", "7"], "Esa etapa no existe"),
                ([str(self.booking.id), "1", "1", "9"], "Elija 1, 2 o 3")):
            with self.subTest(answers=answers):
                self.assertIn(expected, self.run_menu(self.real_admin, "record_progress", answers))

    def test_customer_cannot_use_the_registering_menu(self):
        text = self.run_menu(self.ana, "record_progress", [str(self.booking.id)])
        self.assertIn("Acceso denegado", text)
        self.assertNotIn("Pasajero 1", text)  # the customer never even reaches the registering screens
        self.assertEqual(self.progress.find_passenger(self.ana_p.id).progress, {})

    def test_customer_cannot_see_someone_elses_trip(self):
        self.assertIn("No existe una reserva tuya", self.run_menu(self.pedro, "show_booking_progress", [str(self.booking.id)]))
