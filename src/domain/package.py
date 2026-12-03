from datetime import date

from domain.destination import Destination
from domain.errors import BusinessRuleError, ValidationError

NAME_MAX = 100
DESCRIPTION_MAX = 500
MIN_STOPS = 2
NIGHTS_MAX = 365
SEATS_MAX = 10_000
PRICE_MAX = 999_999_999


def _clean_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("El nombre del paquete es obligatorio.")
    value = value.strip()
    if len(value) > NAME_MAX:
        raise ValidationError(f"El nombre del paquete no puede superar los {NAME_MAX} caracteres.")
    return value


def _clean_description(value):
    value = (value or "").strip() if isinstance(value, str) or value is None else None
    if value is None:
        raise ValidationError("La descripción debe ser texto.")
    if len(value) > DESCRIPTION_MAX:
        raise ValidationError(f"La descripción no puede superar los {DESCRIPTION_MAX} caracteres.")
    return value


def _clean_int(value, label, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{label} debe ser un número entero.")
    if not minimum <= value <= maximum:
        raise ValidationError(f"{label} debe estar entre {minimum} y {maximum}.")
    return value


def _clean_date(value, label):
    if not isinstance(value, date):
        raise ValidationError(f"{label} no es una fecha válida.")
    return value


class PackageStop:
    """One destination of a package, with its place in the route."""

    def __init__(self, destination: Destination, visit_order, nights=None):
        self.destination = destination
        self.visit_order = visit_order
        self.nights = nights

    def get_destination_cost(self):
        return self.destination.base_cost


class Departure:
    """A scheduled trip of a package: its dates, price and seats are its own."""

    def __init__(self, start_date, end_date, price_per_person, total_seats, id=None, package_id=None,
                 seats_taken=0, package_name=None):
        self.id = id
        self.package_id = package_id
        self.package_name = package_name
        self.start_date = _clean_date(start_date, "La fecha de inicio")
        self.end_date = _clean_date(end_date, "La fecha de término")
        if self.end_date < self.start_date:
            raise ValidationError("La fecha de término no puede ser anterior a la fecha de inicio.")
        if isinstance(price_per_person, bool) or not isinstance(price_per_person, (int, float)) \
                or price_per_person != price_per_person:
            raise ValidationError("El precio por persona debe ser un número.")
        if price_per_person <= 0 or price_per_person > PRICE_MAX:
            raise ValidationError("El precio por persona debe ser mayor que cero.")
        self.price_per_person = round(float(price_per_person), 2)
        self.total_seats = _clean_int(total_seats, "El cupo", 1, SEATS_MAX)
        self.seats_taken = seats_taken

    def available_seats(self):
        return max(self.total_seats - self.seats_taken, 0)

    def has_seats(self, count):
        return 0 < count <= self.available_seats()

    def is_sold_out(self):
        return self.available_seats() == 0


class Package:
    """A route that combines at least two destinations in a visiting order."""

    def __init__(self, name, description="", id=None):
        self.id = id
        self.name = _clean_name(name)
        self.description = _clean_description(description)
        self.stops = []
        self.departures = []

    def add_stop(self, destination, nights=None):
        if not destination.is_available():
            raise BusinessRuleError(
                f"El destino «{destination.name}» está retirado y no puede usarse en paquetes nuevos.")
        if any(stop.destination.id == destination.id for stop in self.stops):
            raise ValidationError(f"El destino «{destination.name}» está repetido en el paquete.")
        if nights is not None:
            nights = _clean_int(nights, "Las noches", 1, NIGHTS_MAX)
        stop = PackageStop(destination, len(self.stops) + 1, nights)
        self.stops.append(stop)
        return stop

    def validate(self):
        if len(self.stops) < MIN_STOPS:
            raise ValidationError(f"Un paquete debe incluir al menos {MIN_STOPS} destinos.")

    def is_valid(self):
        return len(self.stops) >= MIN_STOPS

    def calculate_cost_per_person(self):
        return round(sum(stop.get_destination_cost() for stop in self.stops), 2)

    def schedule_departure(self, start_date, end_date, price_per_person, total_seats):
        if any(d.start_date == start_date for d in self.departures):
            raise ValidationError("El paquete ya tiene una salida en esa fecha de inicio.")
        departure = Departure(start_date, end_date, price_per_person, total_seats, package_id=self.id)
        self.departures.append(departure)
        return departure
