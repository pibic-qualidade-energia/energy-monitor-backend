class DomainError(Exception):
    """Erro esperado de regra de negócio."""


class DeviceAlreadyExistsError(DomainError):
    pass


class DeviceNotFoundError(DomainError):
    pass


class DeviceInactiveError(DomainError):
    pass


class InvalidApiKeyError(DomainError):
    pass


class DuplicateMeasurementError(DomainError):
    pass


class MeasurementNotFoundError(DomainError):
    pass
