from django.apps import AppConfig


class PersistenceConfig(AppConfig):
    name = "teamspace.infrastructure.persistence"
    label = "persistence"
    default_auto_field = "django.db.models.AutoField"
