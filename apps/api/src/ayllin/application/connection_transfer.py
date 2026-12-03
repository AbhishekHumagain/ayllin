"""Owner-initiated restoration of existing read-only connections."""

from typing import Protocol

from ayllin.domain.errors import ApplicationError


class ConnectionImporter(Protocol):
    def restore(self, credentials: dict, profile: dict | None) -> dict: ...


class ConnectionTransferService:
    def __init__(self, importer: ConnectionImporter):
        self.importer = importer

    def restore(self, credentials: dict, profile: dict | None):
        if not credentials or not set(credentials).issubset({"gmail", "linkedin"}):
            raise ApplicationError(
                "Only existing Gmail and LinkedIn connections can be restored.", 422
            )
        return self.importer.restore(credentials, profile)
