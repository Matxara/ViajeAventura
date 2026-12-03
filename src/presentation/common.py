import re
from datetime import date, datetime

from domain.errors import ValidationError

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


DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d")


def parse_date(text, label="La fecha"):
    """Accepts dd-mm-aaaa, dd/mm/aaaa or aaaa-mm-dd."""
    text = text.strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValidationError(f"{label} no es válida. Use el formato dd-mm-aaaa, por ejemplo 15-01-2027.")


def format_date(value: date):
    return value.strftime("%d-%m-%Y")


def parse_positive_int(text, label):
    text = text.strip()
    if not text.isdigit() or int(text) <= 0:
        raise ValidationError(f"{label} debe ser un número entero positivo.")
    return int(text)
