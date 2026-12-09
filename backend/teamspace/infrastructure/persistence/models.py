from django.db import models
from django.db.models import UniqueConstraint
from django.db.models.functions import Lower


class User(models.Model):
    email = models.CharField(max_length=254)
    tag = models.CharField(max_length=32, unique=True)
    display_name = models.CharField(max_length=32)
    password_hash = models.CharField(max_length=256)
    email_verified_at = models.DateTimeField(null=True)
    last_seen_at = models.DateTimeField(null=True)
    availability = models.CharField(max_length=16, null=True)
    date_format = models.CharField(max_length=8, default="AUTO")
    time_format = models.CharField(max_length=8, default="AUTO")
    time_zone = models.CharField(max_length=64, null=True)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "users"
        constraints = [UniqueConstraint(Lower("email"), name="users_email_lower_uniq")]

    def __str__(self) -> str:
        return f"@{self.tag}"


class EmailVerificationToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    token_hash = models.CharField(max_length=128, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "email_verification_tokens"


class RefreshToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    token_hash = models.CharField(max_length=128, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "refresh_tokens"
