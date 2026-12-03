from datetime import date

from domain.booking import Booking, Passenger
from domain.errors import BusinessRuleError, NotFoundError
from services.permissions import require_admin, require_customer, require_login


class BookingService:
    """Booking use cases. Customers book and see only THEIR bookings; the administrator sees all of them."""

    def __init__(self, booking_repository, package_repository, today=date.today):
        self.bookings = booking_repository
        self.packages = package_repository
        self.today = today

    def book(self, user, departure_id, passengers):
        """passengers: list of (full_name, document_id). Seats are checked for the chosen departure."""
        require_customer(user)
        departure = self.packages.find_departure(departure_id)
        if departure is None:
            raise NotFoundError("No existe una salida con ese identificador.")
        today = self.today()
        if departure.start_date < today:
            raise BusinessRuleError("Esa salida ya comenzó y no admite nuevas reservas.")
        booking = Booking(user.id, departure.id, today, departure.price_per_person,
                          [Passenger(name, document) for name, document in passengers])
        booking.validate()
        if departure.is_sold_out():
            raise BusinessRuleError("La salida está agotada.")
        if not departure.has_seats(booking.passenger_count):
            raise BusinessRuleError(
                f"No hay cupos suficientes: la reserva es para {booking.passenger_count} personas "
                f"y solo quedan {departure.available_seats()} cupos en esa salida.")
        self.bookings.insert(booking)  # the database re-checks the seats atomically
        booking.package_name = departure.package_name
        booking.start_date, booking.end_date = departure.start_date, departure.end_date
        booking.seats_left = departure.available_seats() - booking.passenger_count
        return booking

    def list_my_bookings(self, user):
        """The customer id comes from the authenticated user, never from a parameter."""
        require_customer(user)
        return self.bookings.find_by_customer(user.id)

    def list_all_bookings(self, user, package_id=None):
        require_admin(user)
        return self.bookings.find_all(package_id)

    def get_booking(self, user, booking_id):
        require_login(user)
        booking = self.bookings.find_by_id(booking_id)
        # a customer asking for someone else's booking gets the same answer as for a missing one
        if booking is None or (not user.can_manage_catalog() and booking.customer_id != user.id):
            raise NotFoundError("No existe una reserva tuya con ese identificador.")
        return booking
