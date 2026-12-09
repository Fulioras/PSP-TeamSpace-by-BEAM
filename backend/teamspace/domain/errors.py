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
InvalidVerificationToken = _error("InvalidVerificationToken", 400, "INVALID_VERIFICATION_TOKEN", "Verification link is not valid.")
Unauthorized = _error("Unauthorized", 401, "UNAUTHORIZED", "Not authenticated.")
TokenExpired = _error("TokenExpired", 401, "TOKEN_EXPIRED", "Access token expired.")
InvalidCredentials = _error("InvalidCredentials", 401, "INVALID_CREDENTIALS", "Wrong email or password.")
InvalidRefreshToken = _error("InvalidRefreshToken", 401, "INVALID_REFRESH_TOKEN", "Refresh token is not valid.")
EmailNotVerified = _error("EmailNotVerified", 403, "EMAIL_NOT_VERIFIED", "Email is not verified yet.")
EmailTaken = _error("EmailTaken", 409, "EMAIL_TAKEN", "Email is already registered.")
TagTaken = _error("TagTaken", 409, "TAG_TAKEN", "Tag is already taken.")
VerificationTokenExpired = _error("VerificationTokenExpired", 410, "VERIFICATION_TOKEN_EXPIRED", "Verification link expired.")
TooManyRequests = _error("TooManyRequests", 429, "TOO_MANY_REQUESTS", "Too many attempts, try again later.")
