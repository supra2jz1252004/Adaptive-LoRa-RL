class FoundationError(Exception):
    """An actionable failure handled at the application boundary."""


class SettingsError(FoundationError):
    pass


class PacketParseError(FoundationError):
    pass


class TransportError(FoundationError):
    pass


class StorageError(FoundationError):
    pass


class AccountingError(FoundationError):
    pass
