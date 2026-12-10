import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from a2wsgi import WSGIMiddleware  # noqa: E402
from asgiref.sync import sync_to_async  # noqa: E402
from django.conf import settings  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402
from fastapi import FastAPI  # noqa: E402

from .api.errors import install_error_handlers  # noqa: E402
from .api.log_redaction import install_token_redaction  # noqa: E402
from .api.routers import auth, channels, social, tasks, teams  # noqa: E402
from .api.websocket import api as websocket_api  # noqa: E402
from .container import Container  # noqa: E402

logger = logging.getLogger("teamspace")
CLEANUP_INTERVAL = 3600


async def _cleanup_forever(container: Container) -> None:
    while True:
        try:
            await sync_to_async(container.invites.delete_stale, thread_sensitive=False)()
            await sync_to_async(container.auth.delete_unverified, thread_sensitive=False)()
        except Exception:
            logger.exception("Cleanup job failed")
        await asyncio.sleep(CLEANUP_INTERVAL)


def create_app(container: Container | None = None, *, background_jobs: bool = True) -> FastAPI:
    install_token_redaction()
    container = container or Container.from_settings()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(container.broker.run(container.hub.dispatch))]
        if background_jobs:
            tasks.append(asyncio.create_task(_cleanup_forever(container)))
        yield
        for task in tasks:
            task.cancel()

    app = FastAPI(title="TeamSpace API", version="1.0", lifespan=lifespan, openapi_url="/api/v1/openapi.json",
                  docs_url="/api/v1/docs")
    app.state.container = container
    install_error_handlers(app)
    for module in (auth, teams, tasks, channels, social):
        app.include_router(module.api, prefix="/api/v1")
    app.include_router(websocket_api)
    if settings.DEBUG:
        app.mount("/admin", WSGIMiddleware(get_wsgi_application()))
    return app
