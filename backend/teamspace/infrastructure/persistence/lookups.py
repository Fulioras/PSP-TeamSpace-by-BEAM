from django.db import models
from django.db.models import Lookup


@models.TextField.register_lookup
class ILikeContains(Lookup):
    """Case-insensitive substring match as `content ILIKE '%…%'`.

    Django's icontains compiles to `UPPER(content) LIKE UPPER(…)`, which the pg_trgm GIN index on the raw
    column cannot serve; ILIKE can. `%`, `_` and `\\` in the query are escaped, so they match literally.
    """

    lookup_name = "ilike_contains"

    def as_sql(self, compiler, connection):
        lhs, lhs_params = self.process_lhs(compiler, connection)
        rhs, rhs_params = self.process_rhs(compiler, connection)
        params = [*lhs_params, *(f"%{connection.ops.prep_for_like_query(value)}%" for value in rhs_params)]
        return f"{lhs} ILIKE {rhs}", params
