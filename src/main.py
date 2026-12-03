import sys

from domain.errors import AppError
from persistence.connection import DATABASE_ERRORS, check_connection, describe_database
from persistence.booking_repository import BookingRepository
from persistence.destination_repository import DestinationRepository
from persistence.package_repository import PackageRepository
from persistence.progress_repository import ProgressRepository
from persistence.schema import initialize_schema
from persistence.user_repository import UserRepository
from presentation.app_menu import AppMenu
from presentation.auth_menu import AuthMenu
from presentation.booking_menu import BookingMenu
from presentation.destination_menu import DestinationMenu
from presentation.package_menu import PackageMenu
from presentation.progress_menu import ProgressMenu
from presentation.report_menu import ReportMenu
from services.auth_service import AuthService
from services.booking_service import BookingService
from services.destination_service import DestinationService
from services.package_service import PackageService
from services.progress_service import ProgressService
from services.report_service import ReportService


def check_database():
    """Return True when the database answers. Prints a clear message in Spanish otherwise."""
    try:
        connected = check_connection()
        description = describe_database()
    except ValueError as error:
        print(f"Configuración no válida: {error}")
        return False
    except (*DATABASE_ERRORS, TypeError):
        print("No fue posible conectar con la base de datos. Revise el archivo .env.")
        return False
    if connected:
        print(f"Conexión exitosa: {description}")
        return True
    print("La base de datos respondió de forma inesperada.")
    return False


def build_application():
    """The only place that connects the layers: presentation -> services -> persistence."""
    user_repository = UserRepository()
    destination_repository = DestinationRepository()
    package_repository = PackageRepository()
    auth_service = AuthService(user_repository)
    destination_service = DestinationService(destination_repository)
    package_service = PackageService(package_repository, destination_repository)
    auth_menu = AuthMenu(auth_service)
    package_menu = PackageMenu(package_service)
    booking_service = BookingService(BookingRepository(), package_repository)
    booking_menu = BookingMenu(booking_service, offer_fn=package_menu.show_offer)
    progress_repository = ProgressRepository()
    progress_menu = ProgressMenu(ProgressService(progress_repository, booking_service))
    report_menu = ReportMenu(ReportService(progress_repository, package_repository))
    app = AppMenu(auth_menu, DestinationMenu(destination_service), package_menu, booking_menu,
                  progress_menu, report_menu)
    return auth_service, auth_menu, app


def main():
    if not check_database():
        return
    if "--check" in sys.argv[1:]:
        return
    try:
        initialize_schema()
    except DATABASE_ERRORS:
        print("No fue posible preparar las tablas de la base de datos.")
        return
    auth_service, auth_menu, app = build_application()
    try:
        if "--create-admin" in sys.argv[1:]:
            auth_menu.create_administrator()
            return
        if not auth_service.has_administrator():
            print("Aún no hay un administrador. Créelo con: python src/main.py --create-admin")
        app.run()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma terminado.")
    except AppError as error:
        print(f"No se pudo completar la operación: {error}")
    except DATABASE_ERRORS:
        print("Ocurrió un error con la base de datos. Revise el archivo .env.")


if __name__ == "__main__":
    main()
