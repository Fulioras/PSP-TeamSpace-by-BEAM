import logging
import re

TOKEN_IN_QUERY = re.compile(r"(access_token=)[^&\s\"]+")
SERVER_LOGGERS = ("uvicorn.error", "uvicorn.access")


def redact(value: object) -> object:
    return TOKEN_IN_QUERY.sub(r"\1[REDACTED]", value) if isinstance(value, str) else value


class TokenRedactingFilter(logging.Filter):
    """The WebSocket token travels in the query string (spec 7.1), and uvicorn logs the full path."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(redact(arg) for arg in record.args)
        return True


def install_token_redaction() -> None:
    for name in SERVER_LOGGERS:
        logger = logging.getLogger(name)
        if not any(isinstance(existing, TokenRedactingFilter) for existing in logger.filters):
            logger.addFilter(TokenRedactingFilter())
