import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_bookings import BookingBase, START, END

from domain.errors import AuthenticationError, NotFoundError, PermissionDeniedError, ValidationError
from domain.progress import StageStatus as S, TripStatus as T
from persistence import connection
from persistence.package_repository import PackageRepository
from persistence.progress_repository import ProgressRepository
from persistence.user_repository import UserRepository
from presentation.report_menu import ReportMenu
from services.auth_service import AuthService
from services.progress_service import ProgressService
from services.report_service import ReportService

START2, END2 = START + timedelta(days=60), END + timedelta(days=60)


class ReportBase(BookingBase):
    """Package 1 (Cono Sur): Ana (finished) and Luis (traveling). Package 2 (Norte): Pedro (pending)."""

    def setUp(self):
        super().setUp()
        self.real_admin = AuthService(UserRepository()).register_administrator("Admin Viajes", "admin@viajes.cl", "clave1234")
        self.progress = ProgressRepository()
        self.tracking = ProgressService(self.progress, self.svc, now=lambda: datetime(2027, 1, 2, 9, 0, 0))
        self.reports = ReportService(self.progress, PackageRepository())
        self.departure1 = self.package_service.schedule_departure(
            self.admin, self.package.id, START.replace(year=2030), END.replace(year=2030), None, 5)  # unused extra date
        lima = self.service.create(self.admin, "Lima", "Perú", "", 50000)
        cusco = self.service.create(self.admin, "Cusco", "Perú", "", 70000)
        self.north = self.package_service.create_package(self.admin, "Norte", "", [(lima.id, None), (cusco.id, None)])
        self.departure2 = self.package_service.schedule_departure(self.admin, self.north.id, START2, END2, None, 5)
        self.b1 = self.svc.book(self.ana, self.departure.id, [("Ana Pérez", "11111111-1"), ("Luis Soto", "22222222-2")])
        self.b2 = self.svc.book(self.pedro, self.departure2.id, [("Pedro Soto", "33333333-3")])
        ana, luis = self.progress.find_by_booking(self.b1.id)
        for stop in ana.stops:
            for status in (S.IN_PROGRESS, S.COMPLETED):
                self.tracking.record_progress(self.real_admin, ana.id, stop.destination.id, status)
        self.tracking.record_progress(self.real_admin, luis.id, luis.stops[0].destination.id, S.IN_PROGRESS)

    def names(self, passengers):
        return [p.full_name for p in passengers]

    def search(self, **filters):
        return self.reports.search_passengers(self.real_admin, **filters)


class PassengerReportTest(ReportBase):
    def test_without_filters_returns_all_confirmed_passengers_ordered_by_trip_date(self):
        self.assertEqual(self.names(self.search()), ["Ana Pérez", "Luis Soto", "Pedro Soto"])

    def test_result_carries_what_the_agency_needs(self):
        ana = self.search()[0]
        self.assertEqual((ana.package_name, ana.start_date, ana.end_date, ana.customer_name, ana.booking_id,
                          ana.document_id), ("Cono Sur", START, END, "Ana Pérez", self.b1.id, "11111111-1"))

    def test_by_package(self):
        self.assertEqual(self.names(self.search(package_id=self.package.id)), ["Ana Pérez", "Luis Soto"])
        self.assertEqual(self.names(self.search(package_id=self.north.id)), ["Pedro Soto"])

    def test_by_trip_status(self):
        self.assertEqual(self.names(self.search(trip_status=T.FINISHED)), ["Ana Pérez"])
        self.assertEqual(self.names(self.search(trip_status=T.TRAVELING)), ["Luis Soto"])
        self.assertEqual(self.names(self.search(trip_status=T.PENDING)), ["Pedro Soto"])

    def test_by_period_uses_overlap_with_the_trip_dates(self):
        self.assertEqual(self.names(self.search(date_from=START, date_to=END)), ["Ana Pérez", "Luis Soto"])
        self.assertEqual(self.names(self.search(date_from=START2, date_to=END2)), ["Pedro Soto"])
        self.assertEqual(self.search(date_from=END + timedelta(days=1), date_to=START2 - timedelta(days=1)), [])
        self.assertEqual(self.search(date_from=START - timedelta(days=30), date_to=START - timedelta(days=1)), [])

    def test_period_boundaries_are_inclusive(self):
        self.assertEqual(self.names(self.search(date_from=END, date_to=END)), ["Ana Pérez", "Luis Soto"])
        self.assertEqual(self.names(self.search(date_from=START - timedelta(days=5), date_to=START)),
                         ["Ana Pérez", "Luis Soto"])

    def test_open_ended_periods(self):
        self.assertEqual(self.names(self.search(date_from=START2)), ["Pedro Soto"])
        self.assertEqual(self.names(self.search(date_to=END)), ["Ana Pérez", "Luis Soto"])

    def test_filters_combine(self):
        self.assertEqual(self.names(self.search(package_id=self.package.id, trip_status=T.TRAVELING,
                                                date_from=START, date_to=END)), ["Luis Soto"])
        self.assertEqual(self.search(package_id=self.north.id, trip_status=T.FINISHED), [])
        self.assertEqual(self.search(package_id=self.package.id, date_from=START2), [])

    def test_cancelled_bookings_are_not_listed(self):
        self.sql("UPDATE bookings SET status = 'CANCELLED' WHERE id = ?", (self.b2.id,))
        self.assertEqual(self.names(self.search()), ["Ana Pérez", "Luis Soto"])

    def test_counts_by_status(self):
        counts = self.reports.count_by_status(self.search())
        self.assertEqual(counts, {T.PENDING: 1, T.TRAVELING: 1, T.FINISHED: 1})
        self.assertEqual(self.reports.count_by_status([]), {T.PENDING: 0, T.TRAVELING: 0, T.FINISHED: 0})

    def test_status_follows_new_progress(self):
        pedro = self.progress.find_by_booking(self.b2.id)[0]
        self.tracking.record_progress(self.real_admin, pedro.id, pedro.stops[0].destination.id, S.COMPLETED)
        self.assertEqual(self.names(self.search(trip_status=T.TRAVELING)), ["Luis Soto", "Pedro Soto"])

    def test_invalid_filters(self):
        with self.assertRaises(ValidationError):
            self.search(date_from=END, date_to=START)
        with self.assertRaises(ValidationError):
            self.search(trip_status="LOST")
        with self.assertRaises(NotFoundError):
            self.search(package_id=999)

    def test_only_the_administrator_can_query(self):
        for user, error in ((self.ana, PermissionDeniedError), (None, AuthenticationError)):
            with self.assertRaises(error):
                self.reports.search_passengers(user)
            with self.assertRaises(error):
                self.reports.list_packages(user)

    def test_results_survive_restart(self):
        fresh = ReportService(ProgressRepository(), PackageRepository())
        found = fresh.search_passengers(self.real_admin, trip_status=T.FINISHED)
        self.assertEqual(self.names(found), ["Ana Pérez"])


class ReportMenuTest(ReportBase):
    def run_menu(self, user, answers):
        out, feed = [], iter(answers)
        ReportMenu(self.reports, input_fn=lambda _p: next(feed), print_fn=out.append).search_passengers(user)
        return "\n".join(out)

    def test_no_filters_lists_everyone_with_summary(self):
        text = self.run_menu(self.real_admin, ["", "", "", ""])
        self.assertIn("Pasajeros encontrados: 3 (Pendiente: 1 · Viajando: 1 · Viaje finalizado: 1)", text)
        self.assertIn("Ana Pérez", text)
        self.assertIn("Viaje finalizado", text)

    def test_filtering_by_package_period_and_status(self):
        text = self.run_menu(self.real_admin, [str(self.package.id), START.strftime("%d-%m-%Y"),
                                               END.strftime("%d-%m-%Y"), "2"])
        self.assertIn("Pasajeros encontrados: 1", text)
        self.assertIn("Luis Soto", text)
        self.assertNotIn("11111111-1", text)  # Ana's document: she is the customer, not a passenger in this result
        self.assertNotIn("Pedro Soto", text)

    def test_no_results_message(self):
        self.assertIn("No hay pasajeros que cumplan esos filtros.",
                      self.run_menu(self.real_admin, [str(self.north.id), "", "", "3"]))

    def test_invalid_input_shows_messages(self):
        for answers, expected in (
                (["abc"], "El identificador debe ser un número entero positivo."),
                (["999", "", "", ""], "No existe un paquete"),
                (["", "31-02-2027"], "La fecha «desde» no es válida"),
                (["", "", "mañana"], "La fecha «hasta» no es válida"),
                (["", "10-01-2027", "05-01-2027", ""], "no puede ser posterior"),
                (["", "", "", "9"], "Elija 1, 2 o 3")):
            with self.subTest(answers=answers):
                text = self.run_menu(self.real_admin, answers)
                self.assertIn(expected, text)
                self.assertNotIn("Traceback", text)

    def test_customer_is_denied(self):
        text = self.run_menu(self.ana, [])
        self.assertIn("Acceso denegado", text)
        self.assertNotIn("Ana Pérez", text)
