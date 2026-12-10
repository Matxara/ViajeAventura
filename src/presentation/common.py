import re
from datetime import date, datetime

from domain.errors import CancelledError, DuplicateError, NotFoundError, ValidationError

_THOUSANDS = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")


def parse_cost(text):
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
    if not (text.isascii() and text.isdigit()) or int(text) <= 0:
        raise ValidationError("El identificador debe ser un número entero positivo.")
    if int(text) > ID_MAX:
        raise ValidationError("El identificador es demasiado grande.")
    return int(text)


def format_cost(value):
    if float(value).is_integer():
        return "$" + f"{int(value):,}".replace(",", ".")
    return "$" + f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d")


def parse_date(text, label="La fecha"):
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
    if not (text.isascii() and text.isdigit()) or int(text) <= 0:
        raise ValidationError(f"{label} debe ser un número entero positivo.")
    if int(text) > ID_MAX:
        raise ValidationError(f"{label} es demasiado grande.")
    return int(text)


ID_MAX = 2_147_483_647
CANCEL_WORD = "cancelar"
CANCEL_HINT = "(Escriba «cancelar» en cualquier momento para volver al menú.)"


def ask_valid(ask, show, prompt, parse, optional=False):
    while True:
        text = ask(prompt)
        if text.strip().lower() == CANCEL_WORD:
            raise CancelledError("Operación cancelada.")
        if optional and not text.strip():
            return None
        try:
            return parse(text)
        except (ValidationError, NotFoundError, DuplicateError) as error:
            show(f"  ✗ {error} Intente de nuevo.")


def parse_money(text, max_value=None):
    from domain.destination import clean_cost
    value = clean_cost(parse_cost(text))
    if max_value is not None and value > max_value:
        raise ValidationError(f"El monto no puede superar {format_cost(max_value)}.")
    return value
