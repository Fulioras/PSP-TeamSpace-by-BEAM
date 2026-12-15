import json
import logging
import smtplib
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any

import jwt
from better_profanity import Profanity
from django.db import close_old_connections
from pwdlib import PasswordHash

from ..domain import errors
from ..domain.entities import Device, PushMessage, User

logger = logging.getLogger("teamspace")
ACCESS_TTL = timedelta(minutes=15)


class SystemClock:
    def now(self) -> datetime:
        moment = datetime.now(UTC)
        return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


class Argon2PasswordHasher:
    def __init__(self) -> None:
        self._hash = PasswordHash.recommended()
        self._dummy = self._hash.hash("timing-equalizer")

    def hash(self, password: str) -> str:
        return self._hash.hash(password)

    def verify(self, password: str, password_hash: str | None) -> bool:
        return self._hash.verify(password, password_hash or self._dummy)


class JwtAccessTokenIssuer:
    def __init__(self, secret: str, clock: SystemClock) -> None:
        self._secret = secret
        self._clock = clock

    def issue(self, user: User, session_id: str) -> tuple[str, datetime]:
        now = self._clock.now()
        expires_at = now + ACCESS_TTL
        # sid ties the token to its login session, so a WebSocket opened with it closes when the session is revoked.
        claims = {"sub": str(user.id), "tag": user.tag, "sid": session_id, "iat": int(now.timestamp()),
                  "exp": int(expires_at.timestamp())}
        return jwt.encode(claims, self._secret, algorithm="HS256"), expires_at

    def decode(self, token: str) -> dict[str, Any]:
        try:
            return jwt.decode(token, self._secret, algorithms=["HS256"], options={"require": ["sub", "exp"]})
        except jwt.ExpiredSignatureError as exc:
            raise errors.TokenExpired() from exc
        except jwt.PyJWTError as exc:
            raise errors.Unauthorized() from exc


class ConsoleEmailSender:
    def __init__(self) -> None:
        self.outbox: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self.outbox.append((to, subject, body))
        logger.warning("Email to %s: %s\n%s", to, subject, body)


class SmtpEmailSender:
    def __init__(self, host: str, port: int, user: str, password: str, sender: str) -> None:
        self._host, self._port, self._user, self._password, self._sender = host, port, user, password, sender

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = self._sender, to, subject
        message.set_content(body)
        try:
            with smtplib.SMTP(self._host, self._port, timeout=15) as smtp:
                smtp.starttls()
                smtp.login(self._user, self._password)
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError):
            logger.exception("Sending email to %s failed", to)


def run_in_thread(job: Callable[[], None]) -> None:
    """Runs slow after-commit work (push delivery) without delaying the HTTP response."""
    def target() -> None:
        try:
            job()
        except Exception:
            logger.exception("Background job failed")
        finally:
            close_old_connections()

    threading.Thread(target=target, daemon=True).start()


class ConsolePushSender:
    """Development push sender: logs the push instead of delivering it."""

    def __init__(self) -> None:
        self.outbox: list[tuple[str, PushMessage]] = []
        self.invalid: set[str] = set()

    def send(self, devices: list[Device], message: PushMessage) -> list[str]:
        for device in devices:
            self.outbox.append((device.token, message))
            logger.warning("Push to device %s (%s): %s - %s", device.id, device.platform, message.title, message.body)
        return [device.token for device in devices if device.token in self.invalid]


class ExpoPushSender:
    """Sends pushes through the Expo push service, which delivers them with FCM (Android) and APNs (iOS).

    The mobile app registers Expo push tokens (ExponentPushToken[...]); a ticket with DeviceNotRegistered means
    the app was uninstalled or the token expired, so the caller deletes that DeviceToken row (spec 2.13).
    """

    URL = "https://exp.host/--/api/v2/push/send"

    def __init__(self, access_token: str = "", timeout: float = 10) -> None:
        self._access_token = access_token
        self._timeout = timeout

    def send(self, devices: list[Device], message: PushMessage) -> list[str]:
        if not devices:
            return []
        payload = [{"to": device.token, "title": message.title, "body": message.body, "data": message.data,
                    "sound": "default", "channelId": "default"} for device in devices]
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        request = urllib.request.Request(self.URL, data=json.dumps(payload).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                tickets = json.loads(response.read()).get("data", [])
        except (urllib.error.URLError, OSError, ValueError):
            logger.exception("Sending push notifications failed")
            return []
        return [device.token for device, ticket in zip(devices, tickets, strict=False)
                if ticket.get("status") == "error" and ticket.get("details", {}).get("error") == "DeviceNotRegistered"]


class MemoryRateLimiter:
    """Sliding-window limiter in process memory.

    Keys include user input (``login:<email>``), so a key is dropped as soon as its window is empty, and all keys
    are swept now and then; otherwise every email ever tried would stay in memory until a restart.
    """

    SWEEP_EVERY = 60.0

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._hits: dict[str, tuple[int, deque[float]]] = {}
        self._lock = threading.Lock()
        self._clock = clock
        self._last_sweep = clock()

    def retry_after(self, key: str, limit: int, window_seconds: int) -> int | None:
        with self._lock:
            hits = self._prune(key, window_seconds)
            if len(hits) < limit:
                return None
            return max(1, int(hits[0] + window_seconds - self._clock()) + 1)

    def hit(self, key: str, window_seconds: int) -> None:
        with self._lock:
            now = self._clock()
            hits = self._prune(key, window_seconds)
            hits.append(now)
            self._hits[key] = (window_seconds, hits)
            if now - self._last_sweep >= self.SWEEP_EVERY:
                self._sweep(now)

    def __len__(self) -> int:
        return len(self._hits)

    def _prune(self, key: str, window_seconds: int) -> deque[float]:
        _, hits = self._hits.get(key, (window_seconds, deque()))
        cutoff = self._clock() - window_seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if not hits:
            self._hits.pop(key, None)
        return hits

    def _sweep(self, now: float) -> None:
        self._last_sweep = now
        for key in [key for key, (window, hits) in self._hits.items() if not hits or hits[-1] <= now - window]:
            del self._hits[key]


LOOKALIKES = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s"})
# Spec 2.1 also checks inside a name. Doing that with the whole word list would block names like
# "michelle" (hell), "hello" or "scrap", so only words that almost never occur innocently are matched inside.
EMBEDDED_WORDS = ("fuck", "fuk", "shit", "cunt", "bitch", "nigg", "faggot", "whore", "slut", "twat", "pussy",
                  "porn", "dildo")


class ProfanityNameFilter:
    def __init__(self, words: Iterable[str] | None = None, embedded: Iterable[str] = EMBEDDED_WORDS) -> None:
        self._profanity = Profanity(list(words) if words is not None else None)
        self._embedded = tuple(embedded)

    def is_allowed(self, name: str) -> bool:
        if self._profanity.contains_profanity(name):
            return False
        letters = "".join(char for char in name.lower().translate(LOOKALIKES) if char.isalpha())
        return not any(word in letters for word in self._embedded)
