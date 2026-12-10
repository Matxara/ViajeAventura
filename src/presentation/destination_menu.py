from domain.destination import COUNTRY_MAX, DESCRIPTION_MAX, NAME_MAX, clean_text
from domain.errors import AppError, DuplicateError, ValidationError
from presentation.common import CANCEL_HINT, ask_valid, format_cost, parse_id, parse_money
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

def _yes_no(text):
    answer = text.strip().lower()
    if answer in ("s", "si", "sí"):
        return True
    if answer in ("n", "no"):
        return False
    raise ValidationError("Responda s (sí) o n (no).")


class DestinationMenu:

    def __init__(self, service: DestinationService, input_fn=input, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.show = print_fn
        self.user = None

    def run(self, user):
        self.user = user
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

    def _valid(self, prompt, parse, optional=False):
        return ask_valid(self.ask, self.show, prompt, parse, optional)

    def _name_and_country(self, ignore_id=None, current=None):
        while True:
            optional = current is not None
            name = self._valid(f"Nombre [{current[0]}]: " if optional else "Nombre: ",
                               lambda t: clean_text(t, "El nombre", NAME_MAX, True), optional)
            country = self._valid(f"País [{current[1]}]: " if optional else "País: ",
                                  lambda t: clean_text(t, "El país", COUNTRY_MAX, True), optional)
            final_name = name if name is not None else current[0]
            final_country = country if country is not None else current[1]
            try:
                self.service.ensure_free(self.user, final_name, final_country, ignore_id)
            except DuplicateError as error:
                self.show(f"  ✗ {error} Escriba otro nombre o país.")
                continue
            return name, country

    def create(self):
        self.show(CANCEL_HINT)
        name, country = self._name_and_country()
        description = self._valid("Descripción (opcional): ",
                                  lambda t: clean_text(t, "La descripción", DESCRIPTION_MAX, False), optional=True)
        cost = self._valid("Costo por persona: ", parse_money)
        destination = self.service.create(self.user, name, country, description or "", cost)
        self.show(f"Destino registrado con el identificador {destination.id}.")

    def list_all(self, include_retired):
        destinations = self.service.list_destinations(self.user, include_retired)
        if not destinations:
            self.show("No hay destinos registrados.")
            return
        self.show(f"{'ID':<5}{'Nombre':<28}{'País':<20}{'Costo por persona':>18}  Estado")
        for d in destinations:
            state = "Activo" if d.active else f"Retirado ({d.retired_at})"
            self.show(f"{d.id:<5}{d.name[:26]:<28}{d.country[:18]:<20}{format_cost(d.base_cost):>18}  {state}")

    def _ask_existing(self, prompt):
        return self._valid(prompt, lambda t: self.service.get(self.user, parse_id(t)))

    def update(self):
        self.show(CANCEL_HINT)
        destination = self._ask_existing("Identificador del destino a modificar: ")
        self.show("Deje vacío un dato (Enter) para mantener el valor actual.")
        name, country = self._name_and_country(destination.id, (destination.name, destination.country))
        description = self._valid(f"Descripción [{destination.description}]: ",
                                  lambda t: clean_text(t, "La descripción", DESCRIPTION_MAX, False), optional=True)
        cost = self._valid(f"Costo por persona [{format_cost(destination.base_cost)}]: ", parse_money, optional=True)
        self.service.update(self.user, destination.id, name, country, description, cost)
        self.show("Destino modificado correctamente.")

    def retire_or_delete(self):
        self.show(CANCEL_HINT)
        destination = self._ask_existing("Identificador del destino a retirar o eliminar: ")
        answer = self._valid(f"¿Confirma la operación sobre «{destination.name}, {destination.country}»? (s/n): ",
                             _yes_no)
        if not answer:
            self.show("Operación cancelada.")
            return
        result = self.service.retire_or_delete(self.user, destination.id)
        if result == DestinationService.RETIRED:
            self.show("El destino tiene paquetes asociados: se retiró y ya no se ofrecerá en nuevos viajes. "
                      "Los viajes anteriores conservan su información.")
        else:
            self.show("El destino no tenía paquetes asociados: se eliminó.")
