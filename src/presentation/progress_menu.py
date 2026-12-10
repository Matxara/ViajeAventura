from domain.errors import AppError, ValidationError
from domain.progress import StageStatus, TripStatus
from presentation.common import CANCEL_HINT, ask_valid, format_date, parse_id

STATUS_OPTIONS = {"1": StageStatus.PENDING, "2": StageStatus.IN_PROGRESS, "3": StageStatus.COMPLETED}


class ProgressMenu:
    def __init__(self, service, input_fn=input, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.show = print_fn

    def _show_passenger(self, passenger):
        self.show(f"  {passenger.full_name} ({passenger.document_id}) — "
                  f"{TripStatus.LABELS[passenger.get_trip_status()]}")
        for stop in passenger.stops:
            status = passenger.stage_status(stop)
            line = f"     {stop.visit_order}. {stop.destination.name} ({stop.destination.country}): " \
                   f"{StageStatus.LABELS[status]}"
            record = passenger.progress.get(stop.destination.id)
            if record and status != StageStatus.PENDING:
                line += f" — {record.recorded_at[:16]} (registró: {record.recorded_by_name})"
            self.show(line)

    def show_booking_progress(self, user):
        try:
            booking_id = ask_valid(self.ask, self.show, "Número de la reserva: ", parse_id)
            booking, passengers = self.service.get_booking_progress(user, booking_id)
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        self.show(f"\nReserva {booking.id} · {booking.package_name} · "
                  f"{format_date(booking.start_date)} al {format_date(booking.end_date)}")
        for passenger in passengers:
            self._show_passenger(passenger)

    def record_progress(self, user):
        try:
            self.show(CANCEL_HINT)
            booking_id = ask_valid(self.ask, self.show, "Número de la reserva: ", parse_id)
            booking, passengers = self.service.get_booking_progress(user, booking_id, for_registration=True)
            self.show(f"\nReserva {booking.id} · {booking.package_name}")
            for number, passenger in enumerate(passengers, 1):
                self.show(f"  Pasajero {number}:")
                self._show_passenger(passenger)

            def check_passenger(text):
                choice = text.strip().lower()
                if choice == "t":
                    return passengers
                if choice.isdigit() and 1 <= int(choice) <= len(passengers):
                    return [passengers[int(choice) - 1]]
                raise ValidationError("Elija el número de uno de los pasajeros de la lista, o T para todos.")

            chosen = ask_valid(self.ask, self.show, "Número de pasajero (o T para todos): ", check_passenger)
            stops = passengers[0].stops
            for stop in stops:
                self.show(f"  {stop.visit_order}. {stop.destination.name} ({stop.destination.country})")

            def check_stage(text):
                order = parse_id(text)
                found = next((s for s in stops if s.visit_order == order), None)
                if found is None:
                    raise ValidationError("Esa etapa no existe en el recorrido.")
                return found

            stop = ask_valid(self.ask, self.show, "Número de la etapa: ", check_stage)
            self.show("  1. Pendiente   2. En curso   3. Completada")

            def check_status(text):
                found = STATUS_OPTIONS.get(text.strip())
                if found is None:
                    raise ValidationError("Elija 1, 2 o 3 para el estado de la etapa.")
                return found

            status = ask_valid(self.ask, self.show, "Nuevo estado de la etapa: ", check_status)
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        for passenger in chosen:
            try:
                updated = self.service.record_progress(user, passenger.id, stop.destination.id, status)
                self.show(f"Avance registrado para {passenger.full_name}: {stop.destination.name} → "
                          f"{StageStatus.LABELS[status]}. Estado del viaje: "
                          f"{TripStatus.LABELS[updated.get_trip_status()]}.")
            except AppError as error:
                self.show(f"No se pudo registrar el avance de {passenger.full_name}: {error}")
