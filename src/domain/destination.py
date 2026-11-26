import math
from datetime import datetime

from domain.errors import BusinessRuleError, ValidationError

NAME_MAX = 100
COUNTRY_MAX = 60
DESCRIPTION_MAX = 500
COST_MAX = 999_999_999


def _clean_text(value, label, max_length, required):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{label} debe ser texto.")
    value = value.strip()
    if required and not value:
        raise ValidationError(f"{label} es obligatorio.")
    if len(value) > max_length:
        raise ValidationError(f"{label} no puede superar los {max_length} caracteres.")
    return value


def _clean_cost(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError("El costo por persona debe ser un número.")
    if math.isnan(value) or math.isinf(value):
        raise ValidationError("El costo por persona debe ser un número válido.")
    if value <= 0:
        raise ValidationError("El costo por persona debe ser mayor que cero.")
    if value > COST_MAX:
        raise ValidationError(f"El costo por persona no puede superar {COST_MAX:,}.".replace(",", "."))
    return round(float(value), 2)


class Destination:
    """A place the agency sells. It validates its own data and keeps its history when retired."""

    def __init__(self, name, country, description, base_cost, id=None, active=True, retired_at=None):
        self.id = id
        self.name = _clean_text(name, "El nombre", NAME_MAX, True)
        self.country = _clean_text(country, "El país", COUNTRY_MAX, True)
        self.description = _clean_text(description, "La descripción", DESCRIPTION_MAX, False)
        self.base_cost = _clean_cost(base_cost)
        self.active = bool(active)
        self.retired_at = retired_at

    def update(self, name, country, description, base_cost):
        # everything is validated before changing anything, so a failed update leaves the object intact
        new_values = Destination(name, country, description, base_cost)
        self.name = new_values.name
        self.country = new_values.country
        self.description = new_values.description
        self.base_cost = new_values.base_cost

    def retire(self):
        if not self.active:
            raise BusinessRuleError("El destino ya estaba retirado.")
        self.active = False
        self.retired_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def is_available(self):
        return self.active
