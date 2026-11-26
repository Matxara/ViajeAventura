import re

from domain.errors import AppError, ValidationError
from services.destination_service import DestinationService

MENU = """
=== Gestión de destinos ===
1. Registrar destino
2. Listar destinos activos
3. Listar todos (incluye retirados)
4. Modificar destino
5. Retirar o eliminar destino
0. Volver
"""

_THOUSANDS = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")


def parse_cost(text):
    """Accepts 150000, 150.000, 150000,50 or 150000.50 and returns a float."""
    cleaned = text.strip().replace("$", "").replace(" ", "")
    if not cleaned:
        raise ValidationError("El costo por persona es obligatorio.")
    if _THOUSANDS.match(cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        raise ValidationError("El costo por persona debe ser un número, por ejemplo 150000.") from None


def parse_id(text):
    text = text.strip()
    if not text.isdigit() or int(text) <= 0:
        raise ValidationError("El identificador debe ser un número entero positivo.")
    return int(text)


def format_cost(value):
    if float(value).is_integer():
        return "$" + f"{int(value):,}".replace(",", ".")
    return "$" + f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class DestinationMenu:
    """Console interface. It only reads input and shows results; the rules live in the service."""

    def __init__(self, service: DestinationService, input_fn=input, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.show = print_fn

    def run(self):
        actions = {
            "1": self.create, "2": lambda: self.list_all(False), "3": lambda: self.list_all(True),
            "4": self.update, "5": self.retire_or_delete,
        }
        while True:
            self.show(MENU)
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

    def create(self):
        name = self.ask("Nombre: ")
        country = self.ask("País: ")
        description = self.ask("Descripción (opcional): ")
        cost = parse_cost(self.ask("Costo por persona: "))
        destination = self.service.create(name, country, description, cost)
        self.show(f"Destino registrado con el identificador {destination.id}.")

    def list_all(self, include_retired):
        destinations = self.service.list_destinations(include_retired)
        if not destinations:
            self.show("No hay destinos registrados.")
            return
        self.show(f"{'ID':<5}{'Nombre':<28}{'País':<20}{'Costo por persona':>18}  Estado")
        for d in destinations:
            state = "Activo" if d.active else f"Retirado ({d.retired_at})"
            self.show(f"{d.id:<5}{d.name[:26]:<28}{d.country[:18]:<20}{format_cost(d.base_cost):>18}  {state}")

    def update(self):
        destination = self.service.get(parse_id(self.ask("Identificador del destino a modificar: ")))
        self.show("Deje vacío un dato para mantener el valor actual.")
        name = self.ask(f"Nombre [{destination.name}]: ").strip() or None
        country = self.ask(f"País [{destination.country}]: ").strip() or None
        description = self.ask(f"Descripción [{destination.description}]: ").strip() or None
        cost_text = self.ask(f"Costo por persona [{format_cost(destination.base_cost)}]: ").strip()
        cost = parse_cost(cost_text) if cost_text else None
        self.service.update(destination.id, name, country, description, cost)
        self.show("Destino modificado correctamente.")

    def retire_or_delete(self):
        destination = self.service.get(parse_id(self.ask("Identificador del destino a retirar o eliminar: ")))
        answer = self.ask(f"¿Confirma la operación sobre «{destination.name}, {destination.country}»? (s/n): ")
        if answer.strip().lower() not in ("s", "si", "sí"):
            self.show("Operación cancelada.")
            return
        result = self.service.retire_or_delete(destination.id)
        if result == DestinationService.RETIRED:
            self.show("El destino tiene paquetes asociados: se retiró y ya no se ofrecerá en nuevos viajes. "
                      "Los viajes anteriores conservan su información.")
        else:
            self.show("El destino no tenía paquetes asociados: se eliminó.")
