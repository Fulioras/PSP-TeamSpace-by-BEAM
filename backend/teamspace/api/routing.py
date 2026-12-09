import functools
import inspect
from collections.abc import Callable
from typing import Any

from django.db import close_old_connections
from fastapi import APIRouter
from fastapi.routing import APIRoute


def with_django_connection(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(endpoint)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        close_old_connections()
        try:
            return endpoint(*args, **kwargs)
        finally:
            close_old_connections()

    return wrapper


class DjangoRoute(APIRoute):
    def __init__(self, path: str, endpoint: Callable[..., Any], **kwargs: Any) -> None:
        if not inspect.iscoroutinefunction(endpoint):
            endpoint = with_django_connection(endpoint)
        super().__init__(path, endpoint, **kwargs)


def router(tag: str) -> APIRouter:
    return APIRouter(tags=[tag], route_class=DjangoRoute)
