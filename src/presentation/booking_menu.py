from domain.booking import clean_document, clean_person_name
from domain.errors import AppError, ValidationError
from presentation.common import CANCEL_HINT, ask_valid, format_cost, format_date, parse_id, parse_positive_int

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

    def _valid(self, prompt, parse, optional=False):
        return ask_valid(self.ask, self.show, prompt, parse, optional)

    def book(self, user):
        try:
            if self.offer_fn:
                self.offer_fn(user)
            self.show(CANCEL_HINT)
            departure = self._valid("Número de la salida que desea reservar: ",
                                    lambda t: self.service.get_open_departure(user, parse_id(t)))
            seats = departure.available_seats()

            def check_count(text):
                number = parse_positive_int(text, "La cantidad de pasajeros")
                if number > seats:
                    raise ValidationError(f"Solo quedan {seats} cupos en esa salida.")
                return number

            count = self._valid("Cantidad de pasajeros: ", check_count)
            passengers, documents = [], set()
            for number in range(1, count + 1):
                name = self._valid(f"Pasajero {number} - nombre completo: ", clean_person_name)

                def check_document(text):
                    document = clean_document(text)
                    if document in documents:
                        raise ValidationError("Ese documento ya está en esta reserva.")
                    return document

                document = self._valid(f"Pasajero {number} - RUT o pasaporte: ", check_document)
                documents.add(document)
                passengers.append((name, document))
            booking = self.service.book(user, departure.id, passengers)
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
            booking_id = ask_valid(self.ask, self.show, "Número de la reserva: ", parse_id)
            booking = self.service.get_booking(user, booking_id)
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        self._summary(booking, user.can_manage_catalog())
        for p in booking.passengers:
            self.show(f"    - {p.full_name} ({p.document_id})")
