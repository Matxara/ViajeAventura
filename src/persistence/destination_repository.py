from domain.destination import Destination
from domain.errors import BusinessRuleError, DuplicateError, NotFoundError
from persistence.base_repository import BaseRepository

COLUMNS = "id, name, country, description, base_cost, active, retired_at"


def _to_destination(row):
    retired_at = row[6]
    return Destination(
        id=row[0], name=row[1], country=row[2], description=row[3],
        base_cost=float(row[4]), active=bool(row[5]),
        retired_at=str(retired_at) if retired_at is not None else None)


class DestinationRepository(BaseRepository):
    """All SQL for destinations lives here."""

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
