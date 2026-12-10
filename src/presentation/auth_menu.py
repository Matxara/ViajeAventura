import getpass

from domain.errors import AppError
from domain.security import validate_password
from domain.user import clean_email, clean_name
from presentation.common import CANCEL_HINT, ask_valid


def _check_password(text):
    validate_password(text)
    return text


class AuthMenu:

    def __init__(self, service, input_fn=input, secret_fn=getpass.getpass, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.ask_secret = secret_fn
        self.show = print_fn

    def _ask_valid(self, prompt, parse, secret=False):
        return ask_valid(self.ask_secret if secret else self.ask, self.show, prompt, parse)

    def _check_email(self, text):
        self.service.ensure_email_free(text)
        return clean_email(text)

    def _ask_new_password(self):
        while True:
            password = self._ask_valid("Contraseña (solo números, 1 a 4 dígitos): ", _check_password, secret=True)
            confirmation = self._ask_valid("Repita la contraseña: ", lambda text: text, secret=True)
            if password == confirmation:
                return password
            self.show("  ✗ Las contraseñas no coinciden. Vuelva a escribirlas.")

    def _ask_account_data(self, who):
        self.show(CANCEL_HINT)
        name = self._ask_valid(f"Nombre completo{who}: ", clean_name)
        email = self._ask_valid(f"Correo{who}: ", self._check_email)
        return name, email, self._ask_new_password()

    def register(self):
        try:
            name, email, password = self._ask_account_data("")
            user = self.service.register_customer(name, email, password)
        except AppError as error:
            self.show(f"No se pudo crear la cuenta: {error}")
            return None
        self.show(f"Cuenta creada. Ya puede iniciar sesión, {user.full_name}.")
        return user

    def login(self):
        email = self.ask("Correo: ")
        password = self.ask_secret("Contraseña: ")
        try:
            user = self.service.login(email, password)
        except AppError as error:
            self.show(str(error))
            return None
        self.show(f"Bienvenido(a), {user.full_name}.")
        return user

    def create_administrator(self):
        try:
            name, email, password = self._ask_account_data(" del administrador")
            user = self.service.register_administrator(name, email, password)
        except AppError as error:
            self.show(f"No se pudo crear el administrador: {error}")
            return None
        self.show(f"Administrador creado: {user.email}")
        return user
