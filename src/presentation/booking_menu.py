from domain.errors import AppError
from presentation.common import format_cost, format_date, parse_id, parse_positive_int

STATUS = {"CONFIRMED": "Confirmada", "CANCELLED": "Cancelada"}


class BookingMenu:
    def __init__(self, service, offer_fn=None, input_fn=input, print_fn=print):
        self.service = service
        self.offer_fn = offer_fn
        self.ask = input_fn
        self.show = print_fn

    def _summary(self, b, show_customer):
        self.show(f"\nReserva {b.id} · {format_date(b.booking_date)} · {STATUS.get(b.status, b.status)}"
                  + (f" · Cliente: {b.customer_name}" if show_customer else ""))
        self.show(f"  Paquete: {b.package_name} — salida del {format_date(b.start_date)} al {format_date(b.end_date)}")
        self.show(f"  Pasajeros: {b.passenger_count} · {format_cost(b.price_per_person)} por persona · "
                  f"Total: {format_cost(b.total_cost)}")

    def book(self, user):
        try:
            if self.offer_fn:
                self.offer_fn(user)
            departure_id = parse_id(self.ask("Número de la salida que desea reservar: "))
            count = parse_positive_int(self.ask("Cantidad de pasajeros: "), "La cantidad de pasajeros")
            passengers = []
            for number in range(1, count + 1):
                name = self.ask(f"Pasajero {number} - nombre completo: ")
                document = self.ask(f"Pasajero {number} - RUT o pasaporte: ")
                passengers.append((name, document))
            booking = self.service.book(user, departure_id, passengers)
        except AppError as error:
            self.show(f"No se pudo completar la reserva: {error}")
            return None
        self._summary(booking, False)
        self.show(f"Reserva confirmada. Quedan {booking.seats_left} cupos en esa salida.")
        return booking

    def show_my_bookings(self, user):
        try:
            bookings = self.service.list_my_bookings(user)
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        if not bookings:
            self.show("Todavía no tiene reservas.")
            return
        for b in bookings:
            self._summary(b, False)

    def show_all(self, user):
        try:
            bookings = self.service.list_all_bookings(user)
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        if not bookings:
            self.show("Todavía no hay reservas.")
            return
        for b in bookings:
            self._summary(b, True)

    def show_detail(self, user):
        try:
            booking = self.service.get_booking(user, parse_id(self.ask("Número de la reserva: ")))
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        self._summary(booking, user.can_manage_catalog())
        for p in booking.passengers:
            self.show(f"    - {p.full_name} ({p.document_id})")
