from datetime import date

from domain.booking import Booking, Passenger
from domain.errors import BusinessRuleError, NotFoundError
from services.permissions import require_admin, require_customer, require_login


class BookingService:

    def __init__(self, booking_repository, package_repository, today=date.today):
        self.bookings = booking_repository
        self.packages = package_repository
        self.today = today

    def get_open_departure(self, user, departure_id):
        require_customer(user)
        departure = self.packages.find_departure(departure_id)
        if departure is None:
            raise NotFoundError("No existe una salida con ese identificador.")
        if departure.start_date < self.today():
            raise BusinessRuleError("Esa salida ya comenzó y no admite nuevas reservas.")
        if departure.is_sold_out():
            raise BusinessRuleError("Esa salida está agotada.")
        return departure

    def book(self, user, departure_id, passengers):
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
        self.bookings.insert(booking)
        booking.package_name = departure.package_name
        booking.start_date, booking.end_date = departure.start_date, departure.end_date
        booking.seats_left = departure.available_seats() - booking.passenger_count
        return booking

    def list_my_bookings(self, user):
        require_customer(user)
        return self.bookings.find_by_customer(user.id)

    def list_all_bookings(self, user, package_id=None):
        require_admin(user)
        return self.bookings.find_all(package_id)

    def get_booking(self, user, booking_id):
        require_login(user)
        booking = self.bookings.find_by_id(booking_id)
        if booking is None or (not user.can_manage_catalog() and booking.customer_id != user.id):
            raise NotFoundError("No existe una reserva tuya con ese identificador.")
        return booking
