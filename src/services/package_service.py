from domain.errors import DuplicateError, NotFoundError
from domain.package import Package
from services.permissions import require_admin, require_login


class PackageService:
    """Use cases of packages and departures. Managing them is for the administrator; any logged user may see the offer."""

    def __init__(self, package_repository, destination_repository):
        self.packages = package_repository
        self.destinations = destination_repository

    def list_available_destinations(self, user):
        require_admin(user)
        return self.destinations.find_all(include_retired=False)

    def create_package(self, user, name, description, stops):
        """stops: list of (destination_id, nights) already in visiting order."""
        require_admin(user)
        package = Package(name, description)
        if not stops:
            package.validate()
        for destination_id, nights in stops:
            destination = self.destinations.find_by_id(destination_id)
            if destination is None:
                raise NotFoundError(f"No existe un destino con el identificador {destination_id}.")
            package.add_stop(destination, nights)
        package.validate()
        if self.packages.name_exists(package.name):
            raise DuplicateError("Ya existe un paquete con ese nombre.")
        return self.packages.insert(package)

    def schedule_departure(self, user, package_id, start_date, end_date, price_per_person, total_seats):
        """price_per_person=None uses the package cost (sum of its destinations)."""
        require_admin(user)
        package = self.get_package(user, package_id)
        if price_per_person is None:
            price_per_person = package.calculate_cost_per_person()
        departure = package.schedule_departure(start_date, end_date, price_per_person, total_seats)
        return self.packages.insert_departure(departure)

    def get_package(self, user, package_id):
        require_login(user)
        package = self.packages.find_by_id(package_id)
        if package is None:
            raise NotFoundError("No existe un paquete con ese identificador.")
        return package

    def list_packages(self, user):
        require_login(user)
        return self.packages.find_all()
