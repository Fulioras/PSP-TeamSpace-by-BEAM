from django.contrib import admin

from . import models


@admin.register(models.User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "tag", "email", "display_name", "email_verified_at", "last_seen_at")
    search_fields = ("tag", "email", "display_name")
    exclude = ("password_hash",)


@admin.register(models.Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "owner", "created_at")
    search_fields = ("name",)


@admin.register(models.TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "user", "role", "joined_at")
    list_filter = ("role",)


@admin.register(models.Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "title", "status", "assignee", "due_date")
    list_filter = ("status",)


@admin.register(models.Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "name", "type", "is_default")


@admin.register(models.Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "channel", "type", "author", "created_at", "deleted_at")
    list_filter = ("type",)


admin.site.register([models.Invite, models.Notification, models.ReadState, models.Reaction, models.Mention])


@admin.register(models.DeviceToken)
class DeviceTokenAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "platform", "created_at", "last_seen_at")
    exclude = ("token",)
