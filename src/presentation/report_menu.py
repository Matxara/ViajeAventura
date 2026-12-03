from domain.errors import AppError, ValidationError
from domain.progress import TripStatus
from presentation.common import format_date, parse_date, parse_id

STATUS_OPTIONS = {"1": TripStatus.PENDING, "2": TripStatus.TRAVELING, "3": TripStatus.FINISHED}


class ReportMenu:
    def __init__(self, service, input_fn=input, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.show = print_fn

    def search_passengers(self, user):
        """Administrator: passengers by package, period and trip status. Every filter is optional (Enter)."""
        try:
            packages = self.service.list_packages(user)
            if packages:
                self.show("Paquetes:")
                for package in packages:
                    self.show(f"  {package.id}. {package.name}")
            text = self.ask("Número del paquete (Enter = todos): ").strip()
            package_id = parse_id(text) if text else None
            text = self.ask("Viajes desde la fecha dd-mm-aaaa (Enter = sin límite): ").strip()
            date_from = parse_date(text, "La fecha «desde»") if text else None
            text = self.ask("Viajes hasta la fecha dd-mm-aaaa (Enter = sin límite): ").strip()
            date_to = parse_date(text, "La fecha «hasta»") if text else None
            self.show("  1. Pendiente   2. Viajando   3. Viaje finalizado")
            text = self.ask("Estado del viaje (Enter = todos): ").strip()
            if text and text not in STATUS_OPTIONS:
                raise ValidationError("Elija 1, 2 o 3 para el estado del viaje, o Enter para todos.")
            passengers = self.service.search_passengers(
                user, package_id, date_from, date_to, STATUS_OPTIONS.get(text))
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        if not passengers:
            self.show("No hay pasajeros que cumplan esos filtros.")
            return
        counts = self.service.count_by_status(passengers)
        self.show(f"\nPasajeros encontrados: {len(passengers)} (" + " · ".join(
            f"{TripStatus.LABELS[status]}: {counts[status]}" for status in TripStatus.LABELS) + ")")
        self.show(f"{'Reserva':<8}{'Pasajero':<24}{'Documento':<14}{'Paquete':<20}{'Viaje':<26}{'Estado':<18}Cliente")
        for p in passengers:
            period = f"{format_date(p.start_date)} al {format_date(p.end_date)}"
            self.show(f"{p.booking_id:<8}{p.full_name[:22]:<24}{p.document_id:<14}{p.package_name[:18]:<20}"
                      f"{period:<26}{TripStatus.LABELS[p.get_trip_status()]:<18}{p.customer_name}")
