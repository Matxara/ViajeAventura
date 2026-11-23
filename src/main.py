from persistence.connection import DATABASE_ERRORS, check_connection, describe_database


def main():
    try:
        connected = check_connection()
        description = describe_database()
    except ValueError as error:
        print(f"Configuración no válida: {error}")
        return
    except (*DATABASE_ERRORS, TypeError):
        print("No fue posible conectar con la base de datos. Revise el archivo .env.")
        return
    if connected:
        print(f"Conexión exitosa: {description}")
    else:
        print("La base de datos respondió de forma inesperada.")


if __name__ == "__main__":
    main()
