from domain.errors import AppError, ValidationError
from domain.package import (MIN_STOPS, NIGHTS_MAX, PRICE_MAX, SEATS_MAX, clean_int, clean_package_description,
                            clean_package_name)
from presentation.common import (CANCEL_HINT, ask_valid, format_cost, format_date, parse_date, parse_id,
                                 parse_money, parse_positive_int)

ADMIN_MENU = """
=== Gestión de paquetes y salidas ===
1. Crear paquete con destinos
2. Programar salida de un paquete
3. Ver paquetes, salidas y disponibilidad
0. Volver
"""


class PackageMenu:
    def __init__(self, service, input_fn=input, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.show = print_fn
        self.user = None

    def run_admin(self, user):
        self.user = user
        actions = {"1": self.create_package, "2": self.schedule_departure, "3": self.show_offer}
        while True:
            self.show(ADMIN_MENU)
            option = self.ask("Elija una opción: ").strip()
            if option == "0":
                return
            action = actions.get(option)
            if action is None:
                self.show("Opción no válida. Elija un número del menú.")
                continue
            try:
                action()
            except AppError as error:
                self.show(f"No se pudo completar la operación: {error}")

    def show_offer(self, user=None):
        if user is not None:
            self.user = user
        try:
            packages = self.service.list_packages(self.user)
        except AppError as error:
            self.show(f"No se pudo completar la operación: {error}")
            return
        if not packages:
            self.show("Todavía no hay paquetes registrados.")
            return
        for package in packages:
            self.show(f"\nPaquete {package.id} · {package.name} — {format_cost(package.calculate_cost_per_person())} por persona")
            if package.description:
                self.show(f"  {package.description}")
            route = " → ".join(
                f"{stop.visit_order}. {stop.destination.name} ({stop.destination.country}"
                + (f", {stop.nights} noches" if stop.nights else "") + ")"
                for stop in package.stops)
            self.show(f"  Recorrido: {route}")
            if not package.departures:
                self.show("  Sin salidas programadas.")
            for dep in package.departures:
                seats = "AGOTADA" if dep.is_sold_out() else f"{dep.available_seats()} de {dep.total_seats} cupos disponibles"
                self.show(f"  Salida {dep.id}: {format_date(dep.start_date)} al {format_date(dep.end_date)} · "
                          f"{format_cost(dep.price_per_person)} por persona · {seats}")

    def _valid(self, prompt, parse, optional=False):
        return ask_valid(self.ask, self.show, prompt, parse, optional)

    @staticmethod
    def _destination_ids(raw, available_ids):
        ids = []
        for part in raw.split(","):
            if part.strip():
                ids.append(parse_id(part))
        if len(ids) < MIN_STOPS:
            raise ValidationError(f"Indique al menos {MIN_STOPS} destinos, separados por coma.")
        if len(set(ids)) != len(ids):
            raise ValidationError("Hay un destino repetido en la lista.")
        unknown = [i for i in ids if i not in available_ids]
        if unknown:
            raise ValidationError("Estos identificadores no están en la lista de destinos disponibles: "
                                  + ", ".join(str(i) for i in unknown) + ".")
        return ids

    def create_package(self):
        destinations = self.service.list_available_destinations(self.user)
        if len(destinations) < 2:
            raise ValidationError("Primero registre al menos 2 destinos activos.")
        self.show("Destinos disponibles:")
        for d in destinations:
            self.show(f"  {d.id}. {d.name} ({d.country}) — {format_cost(d.base_cost)}")
        self.show(CANCEL_HINT)

        def check_name(text):
            name = clean_package_name(text)
            self.service.ensure_name_free(self.user, name)
            return name

        name = self._valid("Nombre del paquete: ", check_name)
        description = self._valid("Descripción (opcional): ", clean_package_description, optional=True)
        available = {d.id: d.name for d in destinations}
        ids = self._valid("Identificadores de los destinos en el orden de visita, separados por coma (mínimo 2): ",
                          lambda t: self._destination_ids(t, available))
        stops = []
        for destination_id in ids:
            nights = self._valid(f"Noches en {available[destination_id]} (Enter para omitir): ",
                                 lambda t: clean_int(parse_positive_int(t, "Las noches"), "Las noches", 1, NIGHTS_MAX),
                                 optional=True)
            stops.append((destination_id, nights))
        package = self.service.create_package(self.user, name, description or "", stops)
        self.show(f"Paquete creado con el identificador {package.id}. "
                  f"Costo por persona: {format_cost(package.calculate_cost_per_person())}.")

    def schedule_departure(self):
        packages = self.service.list_packages(self.user)
        if not packages:
            raise ValidationError("Primero cree un paquete.")
        for p in packages:
            self.show(f"  {p.id}. {p.name} — costo por persona {format_cost(p.calculate_cost_per_person())}")
        self.show(CANCEL_HINT)
        package = self._valid("Identificador del paquete: ",
                              lambda t: self.service.get_package(self.user, parse_id(t)))

        def check_start(text):
            start = parse_date(text, "La fecha de inicio")
            if any(d.start_date == start for d in package.departures):
                raise ValidationError("Ese paquete ya tiene una salida con esa fecha de inicio.")
            return start

        def check_end(text):
            end = parse_date(text, "La fecha de término")
            if end < start:
                raise ValidationError("La fecha de término no puede ser anterior a la de inicio.")
            return end

        start = self._valid("Fecha de inicio (dd-mm-aaaa): ", check_start)
        end = self._valid("Fecha de término (dd-mm-aaaa): ", check_end)
        price = self._valid(f"Precio por persona (Enter = {format_cost(package.calculate_cost_per_person())}): ",
                            lambda t: parse_money(t, PRICE_MAX), optional=True)
        seats = self._valid("Cupo de personas: ",
                            lambda t: clean_int(parse_positive_int(t, "El cupo"), "El cupo", 1, SEATS_MAX))
        departure = self.service.schedule_departure(self.user, package.id, start, end, price, seats)
        self.show(f"Salida {departure.id} programada del {format_date(start)} al {format_date(end)} "
                  f"con {seats} cupos a {format_cost(departure.price_per_person)} por persona.")
