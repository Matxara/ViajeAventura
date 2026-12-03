import re
from datetime import date

from domain.errors import ValidationError
from domain.progress import StageProgress, StageStatus, TripStatus, check_stage_order

_DOCUMENT = re.compile(r"^[0-9A-Z-]{5,20}$")


def _clean_person_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("El nombre del pasajero es obligatorio.")
    value = value.strip()
    if not 2 <= len(value) <= 100:
        raise ValidationError("El nombre del pasajero debe tener entre 2 y 100 caracteres.")
    return value


def _clean_document(value):
    if not isinstance(value, str):
        raise ValidationError("El documento del pasajero es obligatorio.")
    value = re.sub(r"[.\s]", "", value).upper()
    if not _DOCUMENT.match(value):
        raise ValidationError("El documento del pasajero no es válido (5 a 20 letras o números, "
                              "por ejemplo 12.345.678-5).")
    return value


class Passenger:
    """A person who travels in a booking. When loaded for tracking it also knows the stages of its
    package route (stops, in visiting order) and the progress registered on each one."""

    def __init__(self, full_name, document_id, id=None):
        self.id = id
        self.full_name = _clean_person_name(full_name)
        self.document_id = _clean_document(document_id)
        self.booking_id = None
        self.package_id = None
        self.booking_status = None
        # read-only data filled when the passenger is loaded for tracking or reports
        self.package_name = None
        self.start_date = None
        self.end_date = None
        self.customer_name = None
        self.stops = []
        self.progress = {}  # destination_id -> StageProgress

    def stage_status(self, stop):
        record = self.progress.get(stop.destination.id)
        return record.status if record else StageStatus.PENDING

    def completed_stops(self):
        return [s for s in self.stops if self.stage_status(s) == StageStatus.COMPLETED]

    def current_stop(self):
        for stop in self.stops:
            if self.stage_status(stop) == StageStatus.IN_PROGRESS:
                return stop
        return None

    def get_trip_status(self):
        if not self.stops:
            return TripStatus.PENDING
        completed = len(self.completed_stops())
        if completed == len(self.stops):
            return TripStatus.FINISHED
        if completed > 0 or self.current_stop() is not None:
            return TripStatus.TRAVELING
        return TripStatus.PENDING

    def record_progress(self, destination_id, status, recorded_at, admin):
        """Registers a status on a stage. The whole route must stay in order, otherwise nothing changes."""
        if status not in StageStatus.ALL:
            raise ValidationError("El estado de la etapa no es válido.")
        if self.booking_status != Booking.CONFIRMED:
            raise ValidationError("Solo se puede registrar avance en reservas confirmadas.")
        if not any(s.destination.id == destination_id for s in self.stops):
            raise ValidationError("Esa etapa no pertenece al recorrido de este viaje.")
        proposed = [status if s.destination.id == destination_id else self.stage_status(s) for s in self.stops]
        check_stage_order(proposed)
        record = StageProgress(destination_id, status, recorded_at, admin.id, admin.full_name,
                               id=self.progress[destination_id].id if destination_id in self.progress else None)
        self.progress[destination_id] = record
        return record


class Booking:
    """Links a customer and their passengers with one specific departure.
    price_per_person and total_cost are a copy of the conditions at booking time."""

    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"

    def __init__(self, customer_id, departure_id, booking_date, price_per_person, passengers=None,
                 id=None, status=CONFIRMED):
        if not isinstance(booking_date, date):
            raise ValidationError("La fecha de la reserva no es válida.")
        self.id = id
        self.customer_id = customer_id
        self.departure_id = departure_id
        self.booking_date = booking_date
        self.price_per_person = price_per_person
        self.status = status
        self.passengers = []
        for passenger in passengers or []:
            self.add_passenger(passenger)
        self.total_cost = self.calculate_total()
        # read-only data filled when the booking is loaded for a listing
        self.package_name = None
        self.start_date = None
        self.end_date = None
        self.customer_name = None
        self.seats_left = None

    @property
    def passenger_count(self):
        return len(self.passengers)

    def add_passenger(self, passenger):
        if any(p.document_id == passenger.document_id for p in self.passengers):
            raise ValidationError(f"El documento {passenger.document_id} está repetido en la reserva.")
        self.passengers.append(passenger)
        self.total_cost = self.calculate_total()

    def calculate_total(self):
        return round(self.price_per_person * len(self.passengers), 2)

    def validate(self):
        if not self.passengers:
            raise ValidationError("La reserva debe incluir al menos un pasajero.")
