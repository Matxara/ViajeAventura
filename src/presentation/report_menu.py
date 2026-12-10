from domain.errors import AppError, ValidationError
from domain.progress import TripStatus
from presentation.common import CANCEL_HINT, ask_valid, format_date, parse_date, parse_id

STATUS_OPTIONS = {"1": TripStatus.PENDING, "2": TripStatus.TRAVELING, "3": TripStatus.FINISHED}


class ReportMenu:
    def __init__(self, service, input_fn=input, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.show = print_fn

    def search_passengers(self, user):
        try:
            packages = self.service.list_packages(user)
            if packages:
                self.show("Paquetes:")
                for package in packages:
                    self.show(f"  {package.id}. {package.name}")
            self.show(CANCEL_HINT)
            known = {package.id for package in packages}

            def check_package(text):
                number = parse_id(text)
                if number not in known:
                    raise ValidationError("Ese paquete no está en la lista.")
                return number

            def check_from(text):
                return parse_date(text, "La fecha «desde»")

            def check_to(text):
                found = parse_date(text, "La fecha «hasta»")
                if date_from is not None and found < date_from:
                    raise ValidationError("La fecha «hasta» no puede ser anterior a la fecha «desde».")
                return found

            def check_status(text):
                if text.strip() not in STATUS_OPTIONS:
                    raise ValidationError("Elija 1, 2 o 3 para el estado del viaje, o Enter para todos.")
                return STATUS_OPTIONS[text.strip()]

            package_id = ask_valid(self.ask, self.show, "Número del paquete (Enter = todos): ", check_package, True)
            date_from = ask_valid(self.ask, self.show,
                                  "Viajes desde la fecha dd-mm-aaaa (Enter = sin límite): ", check_from, True)
            date_to = ask_valid(self.ask, self.show,
                                "Viajes hasta la fecha dd-mm-aaaa (Enter = sin límite): ", check_to, True)
            self.show("  1. Pendiente   2. Viajando   3. Viaje finalizado")
            status = ask_valid(self.ask, self.show, "Estado del viaje (Enter = todos): ", check_status, True)
            passengers = self.service.search_passengers(
                user, package_id, date_from, date_to, status)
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
