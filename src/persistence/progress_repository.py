from datetime import date

from domain.booking import Booking, Passenger
from domain.destination import Destination
from domain.errors import NotFoundError
from domain.package import PackageStop
from domain.progress import StageProgress
from persistence.base_repository import BaseRepository

PASSENGER_SQL = (
    "SELECT p.id, p.full_name, p.document_id, p.booking_id, b.status, dep.package_id, "
    "pk.name, dep.start_date, dep.end_date, u.full_name "
    "FROM passengers p JOIN bookings b ON b.id = p.booking_id "
    "JOIN departures dep ON dep.id = b.departure_id "
    "JOIN packages pk ON pk.id = dep.package_id JOIN users u ON u.id = b.customer_id ")


def _to_date(value):
    return date.fromisoformat(str(value)[:10])


class ProgressRepository(BaseRepository):
    """Loads a passenger together with the stages of the trip and saves the progress registered on them."""

    def find_passenger(self, passenger_id):
        found = self._load("WHERE p.id = {ph}", (passenger_id,))
        return found[0] if found else None

    def find_by_booking(self, booking_id):
        return self._load("WHERE p.booking_id = {ph}", (booking_id,))

    def find_passengers(self, package_id=None, date_from=None, date_to=None):
        """Passengers of confirmed bookings. The period is compared with the dates of the trip:
        a trip matches when it overlaps [date_from, date_to]; either end may be left open."""
        conditions, params = [f"b.status = '{Booking.CONFIRMED}'"], []
        if package_id is not None:
            conditions.append("dep.package_id = {ph}")
            params.append(package_id)
        if date_to is not None:
            conditions.append("dep.start_date <= {ph}")
            params.append(date_to.isoformat())
        if date_from is not None:
            conditions.append("dep.end_date >= {ph}")
            params.append(date_from.isoformat())
        return self._load("WHERE " + " AND ".join(conditions), tuple(params),
                          order_by="dep.start_date, pk.name, p.booking_id, p.id")

    def _load(self, where, params, order_by="p.id"):
        def work(cursor, ph):
            cursor.execute(PASSENGER_SQL + where.format(ph=ph) + " ORDER BY " + order_by, params)
            passengers = []
            for (pid, name, document, booking_id, booking_status, package_id,
                 package_name, start, end, customer_name) in cursor.fetchall():
                passenger = Passenger(name, document, id=pid)
                passenger.booking_id, passenger.package_id, passenger.booking_status = booking_id, package_id, booking_status
                passenger.package_name, passenger.customer_name = package_name, customer_name
                passenger.start_date, passenger.end_date = _to_date(start), _to_date(end)
                cursor.execute(
                    f"SELECT pd.visit_order, pd.nights, d.id, d.name, d.country, d.description, d.base_cost, "
                    f"d.active, d.retired_at FROM package_destinations pd "
                    f"JOIN destinations d ON d.id = pd.destination_id WHERE pd.package_id = {ph} "
                    f"ORDER BY pd.visit_order", (package_id,))
                for order, nights, did, dname, country, ddesc, cost, active, retired_at in cursor.fetchall():
                    destination = Destination(dname, country, ddesc, float(cost), id=did, active=bool(active),
                                              retired_at=str(retired_at) if retired_at is not None else None)
                    passenger.stops.append(PackageStop(destination, order, nights))
                cursor.execute(
                    f"SELECT sp.id, sp.destination_id, sp.status, sp.recorded_at, sp.recorded_by, u.full_name "
                    f"FROM stage_progress sp JOIN users u ON u.id = sp.recorded_by "
                    f"WHERE sp.passenger_id = {ph}", (pid,))
                for sid, did, status, recorded_at, by_id, by_name in cursor.fetchall():
                    passenger.progress[did] = StageProgress(did, status, str(recorded_at), by_id, by_name, id=sid)
                passengers.append(passenger)
            return passengers
        return self._safe(work)

    def save(self, passenger, record):
        """Inserts the progress of a stage or updates the one already registered."""
        def work(cursor, ph):
            cursor.execute(
                f"SELECT id FROM stage_progress WHERE passenger_id = {ph} AND destination_id = {ph}",
                (passenger.id, record.destination_id))
            existing = cursor.fetchone()
            if existing:
                cursor.execute(
                    f"UPDATE stage_progress SET status = {ph}, recorded_at = {ph}, recorded_by = {ph} WHERE id = {ph}",
                    (record.status, record.recorded_at, record.recorded_by_id, existing[0]))
                return existing[0]
            cursor.execute(
                f"INSERT INTO stage_progress (passenger_id, package_id, destination_id, status, recorded_at, "
                f"recorded_by) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                (passenger.id, passenger.package_id, record.destination_id, record.status,
                 record.recorded_at, record.recorded_by_id))
            return cursor.lastrowid
        record.id = self._safe(work, write=True)
        return record
