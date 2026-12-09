from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..container import Container
from ..domain import errors
from ..domain.entities import User
from .routing import with_django_connection

bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    return request.app.state.container


@with_django_connection
def current_user(container: Annotated[Container, Depends(get_container)],
                 credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if credentials is None:
        raise errors.Unauthorized()
    return container.auth.authenticate(credentials.credentials)


AppContainer = Annotated[Container, Depends(get_container)]
CurrentUser = Annotated[User, Depends(current_user)]
Limit = Annotated[int, Query(ge=1, le=50)]
Cursor = Annotated[str | None, Query()]
