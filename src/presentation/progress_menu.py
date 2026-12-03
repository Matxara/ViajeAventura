from domain.errors import AppError, ValidationError
from domain.progress import StageStatus, TripStatus
from presentation.common import format_date, parse_id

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
        """For the customer (own trips) and for the administrator (any trip)."""
        try:
            booking, passengers = self.service.get_booking_progress(user, parse_id(self.ask("Número de la reserva: ")))
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        self.show(f"\nReserva {booking.id} · {booking.package_name} · "
                  f"{format_date(booking.start_date)} al {format_date(booking.end_date)}")
        for passenger in passengers:
            self._show_passenger(passenger)

    def record_progress(self, user):
        """Administrator: register the status of one stage for one passenger or for all of them."""
        try:
            booking, passengers = self.service.get_booking_progress(
                user, parse_id(self.ask("Número de la reserva: ")), for_registration=True)
            self.show(f"\nReserva {booking.id} · {booking.package_name}")
            for number, passenger in enumerate(passengers, 1):
                self.show(f"  Pasajero {number}:")
                self._show_passenger(passenger)
            choice = self.ask("Número de pasajero (o T para todos): ").strip().lower()
            if choice == "t":
                chosen = passengers
            elif choice.isdigit() and 1 <= int(choice) <= len(passengers):
                chosen = [passengers[int(choice) - 1]]
            else:
                raise ValidationError("Elija el número de uno de los pasajeros de la lista, o T para todos.")
            stops = passengers[0].stops
            for stop in stops:
                self.show(f"  {stop.visit_order}. {stop.destination.name} ({stop.destination.country})")
            order = parse_id(self.ask("Número de la etapa: "))
            stop = next((s for s in stops if s.visit_order == order), None)
            if stop is None:
                raise ValidationError("Esa etapa no existe en el recorrido.")
            self.show("  1. Pendiente   2. En curso   3. Completada")
            status = STATUS_OPTIONS.get(self.ask("Nuevo estado de la etapa: ").strip())
            if status is None:
                raise ValidationError("Elija 1, 2 o 3 para el estado de la etapa.")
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
