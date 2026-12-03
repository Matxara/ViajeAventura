from datetime import datetime

from domain.errors import NotFoundError
from services.permissions import require_admin


class ProgressService:
    """Trip tracking. Only the administrator registers progress; a customer sees only their own trips."""

    def __init__(self, progress_repository, booking_service, now=datetime.now):
        self.progress = progress_repository
        self.booking_service = booking_service
        self.now = now

    def record_progress(self, user, passenger_id, destination_id, status):
        require_admin(user)
        passenger = self.progress.find_passenger(passenger_id)
        if passenger is None:
            raise NotFoundError("No existe un pasajero con ese identificador.")
        recorded_at = self.now().strftime("%Y-%m-%d %H:%M:%S")
        record = passenger.record_progress(destination_id, status, recorded_at, user)  # validates the order
        self.progress.save(passenger, record)
        return passenger

    def get_booking_progress(self, user, booking_id, for_registration=False):
        """Returns (booking, passengers with their stages). The booking service checks who owns the booking.
        With for_registration=True only the administrator may continue."""
        if for_registration:
            require_admin(user)
        booking = self.booking_service.get_booking(user, booking_id)
        return booking, self.progress.find_by_booking(booking.id)
