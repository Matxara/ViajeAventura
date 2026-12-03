from datetime import date

from domain.booking import Booking, Passenger
from domain.errors import BusinessRuleError, ValidationError
from persistence.base_repository import BaseRepository

LIST_SQL = (
    "SELECT b.id, b.customer_id, b.departure_id, b.booking_date, b.price_per_person, b.total_cost, b.status, "
    "p.name, dep.start_date, dep.end_date, u.full_name "
    "FROM bookings b JOIN departures dep ON dep.id = b.departure_id "
    "JOIN packages p ON p.id = dep.package_id JOIN users u ON u.id = b.customer_id ")


def _to_date(value):
    return date.fromisoformat(str(value)[:10])


class BookingRepository(BaseRepository):
    def insert(self, booking):
        """Saves the booking and its passengers in ONE transaction.
        The seat check is part of the INSERT itself, so two simultaneous bookings cannot both take the last seats."""
        def work(cursor, ph):
            for passenger in booking.passengers:
                cursor.execute(
                    f"SELECT p.full_name FROM passengers p JOIN bookings b ON b.id = p.booking_id "
                    f"WHERE b.departure_id = {ph} AND b.status = 'CONFIRMED' AND p.document_id = {ph}",
                    (booking.departure_id, passenger.document_id))
                if cursor.fetchone():
                    raise ValidationError(
                        f"El pasajero con documento {passenger.document_id} ya está reservado en esta salida.")
            cursor.execute(
                f"INSERT INTO bookings (customer_id, departure_id, booking_date, passenger_count, "
                f"price_per_person, total_cost, status) "
                f"SELECT {ph}, d.id, {ph}, {ph}, {ph}, {ph}, 'CONFIRMED' FROM departures d WHERE d.id = {ph} "
                f"AND d.total_seats - COALESCE((SELECT SUM(b.passenger_count) FROM bookings b "
                f"WHERE b.departure_id = d.id AND b.status = 'CONFIRMED'), 0) >= {ph}",
                (booking.customer_id, booking.booking_date.isoformat(), booking.passenger_count,
                 booking.price_per_person, booking.total_cost, booking.departure_id, booking.passenger_count))
            if cursor.rowcount != 1:
                raise BusinessRuleError("Ya no hay cupos suficientes para esta salida.")
            booking_id = cursor.lastrowid
            for passenger in booking.passengers:
                cursor.execute(
                    f"INSERT INTO passengers (booking_id, full_name, document_id) VALUES ({ph}, {ph}, {ph})",
                    (booking_id, passenger.full_name, passenger.document_id))
            return booking_id
        booking.id = self._safe(work, write=True)
        return booking

    def find_by_id(self, booking_id):
        found = self._load("WHERE b.id = {ph}", (booking_id,))
        return found[0] if found else None

    def find_by_customer(self, customer_id):
        return self._load("WHERE b.customer_id = {ph}", (customer_id,))

    def find_all(self, package_id=None):
        if package_id is None:
            return self._load("", ())
        return self._load("WHERE dep.package_id = {ph}", (package_id,))

    def _load(self, where, params):
        def work(cursor, ph):
            cursor.execute(LIST_SQL + where.format(ph=ph) + " ORDER BY b.id DESC", params)
            bookings = []
            for row in cursor.fetchall():
                booking = Booking(row[1], row[2], _to_date(row[3]), float(row[4]), id=row[0], status=row[6])
                booking.package_name, booking.customer_name = row[7], row[10]
                booking.start_date, booking.end_date = _to_date(row[8]), _to_date(row[9])
                cursor.execute(
                    f"SELECT id, full_name, document_id FROM passengers WHERE booking_id = {ph} ORDER BY id",
                    (booking.id,))
                for pid, name, document in cursor.fetchall():
                    booking.add_passenger(Passenger(name, document, id=pid))
                booking.total_cost = float(row[5])
                bookings.append(booking)
            return bookings
        return self._safe(work)
