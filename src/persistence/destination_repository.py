from domain.destination import Destination
from domain.errors import BusinessRuleError, DuplicateError, NotFoundError, PersistenceError
from persistence.connection import DATABASE_ERRORS, INTEGRITY_ERRORS, get_connection, get_placeholder

COLUMNS = "id, name, country, description, base_cost, active, retired_at"


def _to_destination(row):
    retired_at = row[6]
    return Destination(
        id=row[0], name=row[1], country=row[2], description=row[3],
        base_cost=float(row[4]), active=bool(row[5]),
        retired_at=str(retired_at) if retired_at is not None else None)


class DestinationRepository:
    """All SQL for destinations lives here. Every query uses parameters, never text concatenation."""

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

    def insert(self, destination):
        def work(cursor, ph):
            cursor.execute(
                f"INSERT INTO destinations (name, country, description, base_cost, active, retired_at) "
                f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                (destination.name, destination.country, destination.description,
                 destination.base_cost, int(destination.active), destination.retired_at))
            return cursor.lastrowid
        destination.id = self._safe(work, write=True, on_integrity=DuplicateError(
            "Ya existe un destino con ese nombre en ese país."))
        return destination

    def update(self, destination):
        def work(cursor, ph):
            cursor.execute(
                f"UPDATE destinations SET name = {ph}, country = {ph}, description = {ph}, "
                f"base_cost = {ph}, active = {ph}, retired_at = {ph} WHERE id = {ph}",
                (destination.name, destination.country, destination.description,
                 destination.base_cost, int(destination.active), destination.retired_at, destination.id))
        self._safe(work, write=True, on_integrity=DuplicateError(
            "Ya existe un destino con ese nombre en ese país."))
        return destination

    def delete(self, destination_id):
        def work(cursor, ph):
            cursor.execute(f"DELETE FROM destinations WHERE id = {ph}", (destination_id,))
            return cursor.rowcount
        deleted = self._safe(work, write=True, on_integrity=BusinessRuleError(
            "El destino tiene paquetes asociados y no se puede eliminar."))
        if not deleted:
            raise NotFoundError("No existe un destino con ese identificador.")

    def find_by_id(self, destination_id):
        def work(cursor, ph):
            cursor.execute(f"SELECT {COLUMNS} FROM destinations WHERE id = {ph}", (destination_id,))
            return cursor.fetchone()
        row = self._safe(work)
        return _to_destination(row) if row else None

    def find_all(self, include_retired=False):
        def work(cursor, ph):
            where = "" if include_retired else " WHERE active = 1"
            cursor.execute(f"SELECT {COLUMNS} FROM destinations{where} ORDER BY name, country")
            return cursor.fetchall()
        return [_to_destination(row) for row in self._safe(work)]

    def has_packages(self, destination_id):
        def work(cursor, ph):
            cursor.execute(
                f"SELECT COUNT(*) FROM package_destinations WHERE destination_id = {ph}", (destination_id,))
            return cursor.fetchone()[0]
        return self._safe(work) > 0
