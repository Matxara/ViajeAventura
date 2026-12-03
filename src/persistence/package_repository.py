from datetime import date

from domain.destination import Destination
from domain.errors import DuplicateError, PersistenceError
from domain.package import Departure, Package, PackageStop
from persistence.base_repository import BaseRepository


def _to_date(value):
    return value if isinstance(value, date) and not hasattr(value, "hour") else date.fromisoformat(str(value)[:10])


class PackageRepository(BaseRepository):
    """SQL for packages, their route (package_destinations) and their departures."""

    def insert(self, package):
        """Saves the package and its route in a single transaction."""
        def work(cursor, ph):
            cursor.execute(f"INSERT INTO packages (name, description) VALUES ({ph}, {ph})",
                           (package.name, package.description))
            package_id = cursor.lastrowid
            for stop in package.stops:
                cursor.execute(
                    f"INSERT INTO package_destinations (package_id, destination_id, visit_order, nights) "
                    f"VALUES ({ph}, {ph}, {ph}, {ph})",
                    (package_id, stop.destination.id, stop.visit_order, stop.nights))
            return package_id
        package.id = self._safe(work, write=True)
        return package

    def name_exists(self, name):
        def work(cursor, ph):
            cursor.execute(f"SELECT COUNT(*) FROM packages WHERE LOWER(name) = LOWER({ph})", (name,))
            return cursor.fetchone()[0]
        return self._safe(work) > 0

    def insert_departure(self, departure):
        def work(cursor, ph):
            cursor.execute(
                f"INSERT INTO departures (package_id, start_date, end_date, price_per_person, total_seats) "
                f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
                (departure.package_id, departure.start_date.isoformat(), departure.end_date.isoformat(),
                 departure.price_per_person, departure.total_seats))
            return cursor.lastrowid
        departure.id = self._safe(work, write=True, on_integrity=DuplicateError(
            "Ese paquete ya tiene una salida en esa fecha de inicio."))
        return departure

    def find_by_id(self, package_id):
        packages = self._load("WHERE id = {ph}", (package_id,))
        return packages[0] if packages else None

    def find_all(self):
        return self._load("", ())

    def _load(self, where, params):
        def work(cursor, ph):
            cursor.execute(f"SELECT id, name, description FROM packages {where.format(ph=ph)} ORDER BY name, id", params)
            packages = []
            for pid, name, description in cursor.fetchall():
                package = Package(name, description or "", id=pid)
                cursor.execute(
                    f"SELECT pd.visit_order, pd.nights, d.id, d.name, d.country, d.description, d.base_cost, "
                    f"d.active, d.retired_at FROM package_destinations pd "
                    f"JOIN destinations d ON d.id = pd.destination_id WHERE pd.package_id = {ph} "
                    f"ORDER BY pd.visit_order", (pid,))
                for order, nights, did, dname, country, ddesc, cost, active, retired_at in cursor.fetchall():
                    destination = Destination(dname, country, ddesc, float(cost), id=did, active=bool(active),
                                              retired_at=str(retired_at) if retired_at is not None else None)
                    package.stops.append(PackageStop(destination, order, nights))
                cursor.execute(
                    f"SELECT dep.id, dep.start_date, dep.end_date, dep.price_per_person, dep.total_seats, "
                    f"COALESCE((SELECT SUM(b.passenger_count) FROM bookings b "
                    f"WHERE b.departure_id = dep.id AND b.status = 'CONFIRMED'), 0) "
                    f"FROM departures dep WHERE dep.package_id = {ph} ORDER BY dep.start_date", (pid,))
                for did, start, end, price, seats, taken in cursor.fetchall():
                    package.departures.append(Departure(
                        _to_date(start), _to_date(end), float(price), int(seats),
                        id=did, package_id=pid, seats_taken=int(taken)))
                packages.append(package)
            return packages
        return self._safe(work)

    def find_departure(self, departure_id):
        """One departure with the seats already taken and the name of its package."""
        def work(cursor, ph):
            cursor.execute(
                f"SELECT dep.id, dep.package_id, dep.start_date, dep.end_date, dep.price_per_person, "
                f"dep.total_seats, COALESCE((SELECT SUM(b.passenger_count) FROM bookings b "
                f"WHERE b.departure_id = dep.id AND b.status = 'CONFIRMED'), 0), p.name "
                f"FROM departures dep JOIN packages p ON p.id = dep.package_id WHERE dep.id = {ph}",
                (departure_id,))
            return cursor.fetchone()
        row = self._safe(work)
        if row is None:
            return None
        return Departure(_to_date(row[2]), _to_date(row[3]), float(row[4]), int(row[5]), id=row[0],
                         package_id=row[1], seats_taken=int(row[6]), package_name=row[7])
