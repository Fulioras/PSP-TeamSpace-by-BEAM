from dataclasses import dataclass, field

from django.conf import settings

from .infrastructure import repositories as repos
from .infrastructure.adapters import (
    Argon2PasswordHasher,
    ConsoleEmailSender,
    JwtAccessTokenIssuer,
    MemoryRateLimiter,
    ProfanityNameFilter,
    SmtpEmailSender,
    SystemClock,
)
from .infrastructure.realtime.broker import MemoryBroker
from .services.auth import AuthService
from .services.users import ProfileService


@dataclass
class Container:
    email: object
    broker: MemoryBroker
    limiter: MemoryRateLimiter = field(default_factory=MemoryRateLimiter)
    clock: SystemClock = field(default_factory=SystemClock)

    def __post_init__(self) -> None:
        config = settings.TEAMSPACE
        uow, clock, names = repos.DjangoUnitOfWork(), self.clock, ProfanityNameFilter()
        users, tokens = repos.DjangoUserRepository(), repos.DjangoAuthTokenRepository()

        self.auth = AuthService(users, tokens, Argon2PasswordHasher(), JwtAccessTokenIssuer(config["JWT_SECRET"], clock),
                                self.email, self.limiter, uow, clock, names, config["APP_URL"])
        self.profile = ProfileService(users, uow, names)

    @classmethod
    def from_settings(cls) -> "Container":
        config = settings.TEAMSPACE
        if config["EMAIL_BACKEND"] == "smtp":
            email = SmtpEmailSender(config["SMTP_HOST"], config["SMTP_PORT"], config["SMTP_USER"],
                                    config["SMTP_PASSWORD"], config["EMAIL_FROM"])
        else:
            email = ConsoleEmailSender()
        return cls(email=email, broker=MemoryBroker())
