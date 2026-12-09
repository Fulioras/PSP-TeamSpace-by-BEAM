from django.contrib import admin

from . import models


@admin.register(models.User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "tag", "email", "display_name", "email_verified_at", "last_seen_at")
    search_fields = ("tag", "email", "display_name")
    exclude = ("password_hash",)
