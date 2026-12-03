from domain.errors import NotFoundError, ValidationError
from domain.progress import TripStatus
from services.permissions import require_admin


class ReportService:
    """Queries for the agency: which passengers travel in a package, in a period, in which trip status.
    Only the administrator may use them."""

    def __init__(self, progress_repository, package_repository):
        self.progress = progress_repository
        self.packages = package_repository

    def list_packages(self, user):
        require_admin(user)
        return self.packages.find_all()

    def search_passengers(self, user, package_id=None, date_from=None, date_to=None, trip_status=None):
        """Returns the passengers that match ALL the filters given (a filter left as None is not applied)."""
        require_admin(user)
        if date_from is not None and date_to is not None and date_from > date_to:
            raise ValidationError("La fecha «desde» no puede ser posterior a la fecha «hasta».")
        if trip_status is not None and trip_status not in TripStatus.LABELS:
            raise ValidationError("El estado del viaje no es válido.")
        if package_id is not None and self.packages.find_by_id(package_id) is None:
            raise NotFoundError("No existe un paquete con ese identificador.")
        passengers = self.progress.find_passengers(package_id, date_from, date_to)
        if trip_status is not None:
            passengers = [p for p in passengers if p.get_trip_status() == trip_status]
        return passengers

    @staticmethod
    def count_by_status(passengers):
        counts = {status: 0 for status in TripStatus.LABELS}
        for passenger in passengers:
            counts[passenger.get_trip_status()] += 1
        return counts
