from domain.errors import ValidationError


class StageStatus:
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    ALL = (PENDING, IN_PROGRESS, COMPLETED)
    LABELS = {PENDING: "Pendiente", IN_PROGRESS: "En curso", COMPLETED: "Completada"}


class TripStatus:
    PENDING = "PENDING"
    TRAVELING = "TRAVELING"
    FINISHED = "FINISHED"
    LABELS = {PENDING: "Pendiente", TRAVELING: "Viajando", FINISHED: "Viaje finalizado"}


class StageProgress:
    """The last status registered for one passenger on one stage, with its date and responsible."""

    def __init__(self, destination_id, status, recorded_at, recorded_by_id, recorded_by_name=None, id=None):
        if status not in StageStatus.ALL:
            raise ValidationError("El estado de la etapa no es válido.")
        self.id = id
        self.destination_id = destination_id
        self.status = status
        self.recorded_at = recorded_at
        self.recorded_by_id = recorded_by_id
        self.recorded_by_name = recorded_by_name


def check_stage_order(statuses):
    """The route must read: completed stages, then at most one stage in progress, then pending stages."""
    phase = 0  # 0 = completed, 1 = in progress seen, 2 = pending seen
    for status in statuses:
        if status == StageStatus.COMPLETED:
            if phase != 0:
                raise ValidationError("Una etapa solo puede completarse si todas las anteriores ya están completadas.")
        elif status == StageStatus.IN_PROGRESS:
            if phase == 1:
                raise ValidationError("Solo puede haber una etapa en curso a la vez.")
            if phase == 2:
                raise ValidationError("Una etapa solo puede iniciarse si todas las anteriores ya están completadas.")
            phase = 1
        else:
            phase = 2
