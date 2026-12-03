from domain.errors import PersistenceError
from persistence.connection import DATABASE_ERRORS, INTEGRITY_ERRORS, get_connection, get_placeholder


class BaseRepository:
    """Opens one connection per operation, commits writes, and turns database errors
    into messages in Spanish. Every query is written with parameters, never by concatenating user text."""

    def _run(self, work, write=False):
        try:
            connection = get_connection()
        except DATABASE_ERRORS as error:
            raise PersistenceError("No fue posible conectar con la base de datos. Revise el archivo .env.") from error
        try:
            cursor = connection.cursor()
            result = work(cursor, get_placeholder())
            if write:
                connection.commit()
            return result
        except DATABASE_ERRORS:
            if write:
                connection.rollback()
            raise
        finally:
            connection.close()

    def _safe(self, work, write=False, on_integrity=None):
        try:
            return self._run(work, write)
        except INTEGRITY_ERRORS as error:
            if on_integrity:
                raise on_integrity from error
            raise PersistenceError("La base de datos rechazó los datos.") from error
        except PersistenceError:
            raise
        except DATABASE_ERRORS as error:
            raise PersistenceError("Ocurrió un error al usar la base de datos. Intente nuevamente.") from error
