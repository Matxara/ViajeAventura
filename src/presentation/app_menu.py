from domain.errors import AppError

START_MENU = """
=== Viajes Aventura ===
1. Iniciar sesión
2. Registrarse como cliente
0. Salir
"""

ADMIN_MENU = """
=== Menú del administrador ===
1. Gestión de destinos
2. Gestión de paquetes y salidas
3. Consultar todas las reservas
4. Ver detalle de una reserva
5. Seguimiento del viaje (registrar avance)
6. Ver avance de una reserva
7. Consultar pasajeros (por paquete, período y estado)
0. Cerrar sesión
"""

CUSTOMER_MENU = """
=== Menú del cliente ===
1. Ver paquetes, salidas y disponibilidad
2. Reservar un paquete
3. Mis reservas e historial
4. Ver detalle de una reserva
5. Ver avance de mi viaje
0. Cerrar sesión
"""


class AppMenu:
    """Chooses what each role sees. The services check the permissions again on every action."""

    def __init__(self, auth_menu, destination_menu, package_menu, booking_menu, progress_menu, report_menu, input_fn=input, print_fn=print):
        self.auth_menu = auth_menu
        self.destination_menu = destination_menu
        self.package_menu = package_menu
        self.booking_menu = booking_menu
        self.progress_menu = progress_menu
        self.report_menu = report_menu
        self.ask = input_fn
        self.show = print_fn

    def run(self):
        while True:
            self.show(START_MENU)
            option = self.ask("Elija una opción: ").strip()
            if option == "1":
                user = self.auth_menu.login()
                if user is not None:
                    self.run_session(user)
            elif option == "2":
                self.auth_menu.register()
            elif option == "0":
                self.show("Hasta pronto.")
                return
            else:
                self.show("Opción no válida. Elija un número del menú.")

    def run_session(self, user):
        is_admin = user.can_manage_catalog()
        while True:
            self.show(ADMIN_MENU if is_admin else CUSTOMER_MENU)
            option = self.ask("Elija una opción: ").strip()
            if option == "0":
                self.show("Sesión cerrada.")
                return
            try:
                if is_admin and option == "1":
                    self.destination_menu.run(user)
                elif is_admin and option == "2":
                    self.package_menu.run_admin(user)
                elif is_admin and option == "3":
                    self.booking_menu.show_all(user)
                elif option == "4":
                    self.booking_menu.show_detail(user)
                elif is_admin and option == "5":
                    self.progress_menu.record_progress(user)
                elif is_admin and option == "6":
                    self.progress_menu.show_booking_progress(user)
                elif is_admin and option == "7":
                    self.report_menu.search_passengers(user)
                elif not is_admin and option == "5":
                    self.progress_menu.show_booking_progress(user)
                elif not is_admin and option == "1":
                    self.package_menu.show_offer(user)
                elif not is_admin and option == "2":
                    self.booking_menu.book(user)
                elif not is_admin and option == "3":
                    self.booking_menu.show_my_bookings(user)
                else:
                    self.show("Opción no válida. Elija un número del menú.")
            except AppError as error:
                self.show(f"No se pudo completar la operación: {error}")
