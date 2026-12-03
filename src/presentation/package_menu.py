from domain.errors import AppError, ValidationError
from presentation.common import format_cost, format_date, parse_date, parse_id, parse_positive_int, parse_cost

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
        """Offer visible to any logged user: packages, routes, departures and available seats."""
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

    def create_package(self):
        destinations = self.service.list_available_destinations(self.user)
        if len(destinations) < 2:
            raise ValidationError("Primero registre al menos 2 destinos activos.")
        self.show("Destinos disponibles:")
        for d in destinations:
            self.show(f"  {d.id}. {d.name} ({d.country}) — {format_cost(d.base_cost)}")
        name = self.ask("Nombre del paquete: ")
        description = self.ask("Descripción (opcional): ")
        raw = self.ask("Identificadores de los destinos en el orden de visita, separados por coma (mínimo 2): ")
        ids = [parse_id(part) for part in raw.split(",") if part.strip()]
        names = {d.id: d.name for d in destinations}
        stops = []
        for destination_id in ids:
            label = names.get(destination_id, f"destino {destination_id}")
            nights_text = self.ask(f"Noches en {label} (Enter para omitir): ").strip()
            stops.append((destination_id, parse_positive_int(nights_text, "Las noches") if nights_text else None))
        package = self.service.create_package(self.user, name, description, stops)
        self.show(f"Paquete creado con el identificador {package.id}. "
                  f"Costo por persona: {format_cost(package.calculate_cost_per_person())}.")

    def schedule_departure(self):
        packages = self.service.list_packages(self.user)
        if not packages:
            raise ValidationError("Primero cree un paquete.")
        for p in packages:
            self.show(f"  {p.id}. {p.name} — costo por persona {format_cost(p.calculate_cost_per_person())}")
        package = self.service.get_package(self.user, parse_id(self.ask("Identificador del paquete: ")))
        start = parse_date(self.ask("Fecha de inicio (dd-mm-aaaa): "), "La fecha de inicio")
        end = parse_date(self.ask("Fecha de término (dd-mm-aaaa): "), "La fecha de término")
        price_text = self.ask(
            f"Precio por persona (Enter = {format_cost(package.calculate_cost_per_person())}): ").strip()
        price = parse_cost(price_text) if price_text else None
        seats = parse_positive_int(self.ask("Cupo de personas: "), "El cupo")
        departure = self.service.schedule_departure(self.user, package.id, start, end, price, seats)
        self.show(f"Salida {departure.id} programada del {format_date(start)} al {format_date(end)} "
                  f"con {seats} cupos a {format_cost(departure.price_per_person)} por persona.")
