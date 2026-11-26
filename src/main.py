import sys

from persistence.connection import DATABASE_ERRORS, check_connection, describe_database
from persistence.destination_repository import DestinationRepository
from persistence.schema import initialize_schema
from presentation.destination_menu import DestinationMenu
from services.destination_service import DestinationService

MAIN_MENU = """
=== Viajes Aventura ===
1. Gestión de destinos
0. Salir
"""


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


def run_application():
    try:
        initialize_schema()
    except DATABASE_ERRORS:
        print("No fue posible preparar las tablas de la base de datos.")
        return
    destination_menu = DestinationMenu(DestinationService(DestinationRepository()))
    while True:
        print(MAIN_MENU)
        option = input("Elija una opción: ").strip()
        if option == "1":
            destination_menu.run()
        elif option == "0":
            print("Hasta pronto.")
            return
        else:
            print("Opción no válida. Elija un número del menú.")


def main():
    if not check_database():
        return
    if "--check" in sys.argv[1:]:
        return
    try:
        run_application()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma terminado.")


if __name__ == "__main__":
    main()
