from domain.destination import Destination
from domain.errors import DuplicateError, NotFoundError
from services.permissions import require_admin


class DestinationService:

    RETIRED = "retired"
    DELETED = "deleted"

    def __init__(self, repository):
        self.repository = repository

    def create(self, user, name, country, description, base_cost):
        require_admin(user)
        return self.repository.insert(Destination(name, country, description, base_cost))

    def ensure_free(self, user, name, country, ignore_id=None):
        require_admin(user)
        same = (name.strip().lower(), country.strip().lower())
        for other in self.repository.find_all(include_retired=True):
            if other.id != ignore_id and (other.name.lower(), other.country.lower()) == same:
                raise DuplicateError("Ya existe un destino con ese nombre y ese país.")

    def get(self, user, destination_id):
        require_admin(user)
        destination = self.repository.find_by_id(destination_id)
        if destination is None:
            raise NotFoundError("No existe un destino con ese identificador.")
        return destination

    def update(self, user, destination_id, name=None, country=None, description=None, base_cost=None):
        destination = self.get(user, destination_id)
        destination.update(
            destination.name if name is None else name,
            destination.country if country is None else country,
            destination.description if description is None else description,
            destination.base_cost if base_cost is None else base_cost)
        return self.repository.update(destination)

    def retire_or_delete(self, user, destination_id):
        destination = self.get(user, destination_id)
        if self.repository.has_packages(destination_id):
            destination.retire()
            self.repository.update(destination)
            return self.RETIRED
        self.repository.delete(destination_id)
        return self.DELETED

    def list_destinations(self, user, include_retired=False):
        require_admin(user)
        return self.repository.find_all(include_retired)
