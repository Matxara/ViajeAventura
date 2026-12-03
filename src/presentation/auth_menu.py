import getpass

from domain.errors import AppError, ValidationError


class AuthMenu:
    """Console screens for registration and login. Passwords are read without echo."""

    def __init__(self, service, input_fn=input, secret_fn=getpass.getpass, print_fn=print):
        self.service = service
        self.ask = input_fn
        self.ask_secret = secret_fn
        self.show = print_fn

    def _ask_new_password(self):
        password = self.ask_secret("Contraseña (mínimo 8 caracteres, con letras y números): ")
        if password != self.ask_secret("Repita la contraseña: "):
            raise ValidationError("Las contraseñas no coinciden.")
        return password

    def register(self):
        """Customer self-registration."""
        try:
            name = self.ask("Nombre completo: ")
            email = self.ask("Correo: ")
            user = self.service.register_customer(name, email, self._ask_new_password())
        except AppError as error:
            self.show(f"No se pudo crear la cuenta: {error}")
            return None
        self.show(f"Cuenta creada. Ya puede iniciar sesión, {user.full_name}.")
        return user

    def login(self):
        """Returns the logged user, or None when the login fails."""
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
        """Used only from the command line: python src/main.py --create-admin"""
        try:
            name = self.ask("Nombre completo del administrador: ")
            email = self.ask("Correo del administrador: ")
            user = self.service.register_administrator(name, email, self._ask_new_password())
        except AppError as error:
            self.show(f"No se pudo crear el administrador: {error}")
            return None
        self.show(f"Administrador creado: {user.email}")
        return user
