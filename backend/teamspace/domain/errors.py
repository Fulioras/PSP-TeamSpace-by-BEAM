from typing import Any


class DomainError(Exception):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Request is not valid."

    def __init__(self, message: str | None = None, *, details: list[dict[str, str]] | None = None,
                 extra: dict[str, Any] | None = None, retry_after: int | None = None) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        self.details = details
        self.extra = extra or {}
        self.retry_after = retry_after


def _error(name: str, status: int, code: str, message: str) -> type[DomainError]:
    return type(name, (DomainError,), {"status": status, "code": code, "message": message})


class ValidationFailed(DomainError):
    def __init__(self, field: str, issue: str) -> None:
        super().__init__(details=[{"field": field, "issue": issue}])


InvalidCursor = _error("InvalidCursor", 400, "INVALID_CURSOR", "Cursor is not valid.")
