from collections.abc import Iterable
from datetime import datetime

from django.db import transaction
from django.db.models.functions import Lower

from ..domain.entities import (
    StoredToken,
    User,
    UserRef,
)
from ..domain.enums import (
    Availability,
    DateFormat,
    TimeFormat,
)
from .persistence import models as m


def _ref(user: m.User | None) -> UserRef | None:
    return UserRef(user.id, user.tag, user.display_name) if user else None


def _user(row: m.User) -> User:
    return User(
        id=row.id, email=row.email, tag=row.tag, display_name=row.display_name, password_hash=row.password_hash,
        created_at=row.created_at, email_verified_at=row.email_verified_at, last_seen_at=row.last_seen_at,
        availability=Availability(row.availability) if row.availability else None,
        date_format=DateFormat(row.date_format), time_format=TimeFormat(row.time_format), time_zone=row.time_zone,
    )


class DjangoUnitOfWork:
    def atomic(self):
        return transaction.atomic()

    def after_commit(self, callback) -> None:
        transaction.on_commit(callback)


class DjangoUserRepository:
    def get(self, user_id: int) -> User | None:
        row = m.User.objects.filter(pk=user_id).first()
        return _user(row) if row else None

    def get_by_email(self, email: str) -> User | None:
        row = m.User.objects.annotate(lower_email=Lower("email")).filter(lower_email=email.lower()).first()
        return _user(row) if row else None

    def email_exists(self, email: str) -> bool:
        return m.User.objects.annotate(lower_email=Lower("email")).filter(lower_email=email.lower()).exists()

    def tag_exists(self, tag: str) -> bool:
        return m.User.objects.filter(tag=tag).exists()

    def add(self, user: User) -> User:
        row = m.User.objects.create(
            email=user.email, tag=user.tag, display_name=user.display_name, password_hash=user.password_hash,
            created_at=user.created_at,
        )
        user.id = row.id
        return user

    def save(self, user: User) -> None:
        m.User.objects.filter(pk=user.id).update(
            display_name=user.display_name, password_hash=user.password_hash,
            email_verified_at=user.email_verified_at, last_seen_at=user.last_seen_at,
            availability=user.availability, date_format=user.date_format, time_format=user.time_format,
            time_zone=user.time_zone,
        )

    def refs(self, user_ids: Iterable[int]) -> dict[int, UserRef]:
        return {row.id: _ref(row) for row in m.User.objects.filter(pk__in=list(user_ids))}


class DjangoAuthTokenRepository:
    def add_verification(self, user_id: int, token_hash: str, expires_at: datetime, created_at: datetime) -> None:
        m.EmailVerificationToken.objects.create(user_id=user_id, token_hash=token_hash, expires_at=expires_at,
                                                created_at=created_at)

    def find_verification(self, token_hash: str) -> StoredToken | None:
        row = m.EmailVerificationToken.objects.select_for_update().filter(token_hash=token_hash).first()
        return StoredToken(row.id, row.user_id, row.expires_at, row.used_at) if row else None

    def use_verification(self, token_id: int, moment: datetime) -> None:
        m.EmailVerificationToken.objects.filter(pk=token_id).update(used_at=moment)

    def invalidate_verifications(self, user_id: int, moment: datetime) -> None:
        m.EmailVerificationToken.objects.filter(user_id=user_id, used_at__isnull=True).update(used_at=moment)

    def add_refresh(self, user_id: int, token_hash: str, expires_at: datetime, created_at: datetime) -> None:
        m.RefreshToken.objects.create(user_id=user_id, token_hash=token_hash, expires_at=expires_at,
                                      created_at=created_at)

    def find_refresh(self, token_hash: str) -> StoredToken | None:
        row = m.RefreshToken.objects.select_for_update().filter(token_hash=token_hash).first()
        return StoredToken(row.id, row.user_id, row.expires_at, row.revoked_at) if row else None

    def revoke_refresh(self, token_id: int, moment: datetime) -> None:
        m.RefreshToken.objects.filter(pk=token_id).update(revoked_at=moment)

    def revoke_all_refresh(self, user_id: int, moment: datetime) -> None:
        m.RefreshToken.objects.filter(user_id=user_id, revoked_at__isnull=True).update(revoked_at=moment)
