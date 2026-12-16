import os
import re
from collections.abc import Iterator

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DB_CONN_MAX_AGE"] = "0"
django.setup()

import pytest  # noqa: E402
from django.db import connection  # noqa: E402
from django.test.utils import setup_test_environment, teardown_test_environment  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from teamspace.container import Container  # noqa: E402
from teamspace.infrastructure.adapters import ConsoleEmailSender  # noqa: E402
from teamspace.infrastructure.realtime.broker import MemoryBroker  # noqa: E402
from teamspace.main import create_app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    setup_test_environment()
    old_name = connection.creation.create_test_db(verbosity=0, autoclobber=True)
    yield
    connection.creation.destroy_test_db(old_name, verbosity=0)
    teardown_test_environment()


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    tables = [t for t in connection.introspection.table_names() if not t.startswith(("django_", "auth_"))]
    with connection.cursor() as cursor:
        cursor.execute(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE")


@pytest.fixture
def container() -> Container:
    return Container(email=ConsoleEmailSender(), broker=MemoryBroker())


@pytest.fixture
def client(container: Container) -> Iterator[TestClient]:
    with TestClient(create_app(container, background_jobs=False), base_url="http://testserver/api/v1") as test_client:
        yield test_client


class Api:
    def __init__(self, client: TestClient, container: Container) -> None:
        self.client = client
        self.container = container

    def register(self, tag: str, email: str | None = None, password: str = "password123") -> dict:
        email = email or f"{tag}@example.com"
        response = self.client.post("/auth/register", json={"email": email, "tag": tag, "password": password})
        assert response.status_code == 201, response.text
        return response.json()["user"]

    def verification_token(self, email: str) -> str:
        body = next(body for to, _, body in reversed(self.container.email.outbox) if to == email)
        return re.search(r"token=(\S+)", body).group(1)

    def user(self, tag: str) -> dict:
        user = self.register(tag)
        response = self.client.post("/auth/verify-email", json={"token": self.verification_token(user["email"])})
        assert response.status_code == 200, response.text
        data = response.json()
        return {"id": data["user"]["id"], "tag": tag, "headers": {"Authorization": f"Bearer {data['accessToken']}"},
                "refresh": data["refreshToken"]}

    def call(self, method: str, url: str, who: dict, **kwargs):
        return self.client.request(method, url, headers=who["headers"], **kwargs)

    def team(self, owner: dict, name: str = "Vilkai") -> dict:
        response = self.call("POST", "/teams", owner, json={"name": name})
        assert response.status_code == 201, response.text
        return response.json()

    def join(self, team: dict, owner: dict, user: dict) -> None:
        code = self.call("POST", f"/teams/{team['id']}/invites", owner).json()["code"]
        response = self.call("POST", "/invites/join", user, json={"code": code})
        assert response.status_code == 200, response.text

    def promote(self, team: dict, owner: dict, user: dict) -> None:
        response = self.call("PATCH", f"/teams/{team['id']}/members/{user['id']}", owner, json={"role": "ADMIN"})
        assert response.status_code == 200, response.text


@pytest.fixture
def api(client: TestClient, container: Container) -> Api:
    return Api(client, container)
