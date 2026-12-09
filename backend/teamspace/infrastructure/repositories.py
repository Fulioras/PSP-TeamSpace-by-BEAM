from django.db import transaction


class DjangoUnitOfWork:
    def atomic(self):
        return transaction.atomic()

    def after_commit(self, callback) -> None:
        transaction.on_commit(callback)
