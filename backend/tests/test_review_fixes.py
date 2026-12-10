import asyncio
import logging
import uuid
from datetime import UTC, datetime

import pytest

from teamspace.api.log_redaction import TokenRedactingFilter
from teamspace.domain import errors
from teamspace.domain.entities import Channel, Message, User
from teamspace.domain.enums import ChannelType, MessageType
from teamspace.infrastructure import repositories as repos
from teamspace.infrastructure.adapters import ProfanityNameFilter
from teamspace.infrastructure.realtime.hub import Connection, ConnectionHub


@pytest.fixture
def trio(api):
    owner, admin, member = api.user("pijus"), api.user("rokas"), api.user("lina")
    team = api.team(owner)
    api.join(team, owner, admin)
    api.join(team, owner, member)
    api.promote(team, owner, admin)
    return {"owner": owner, "admin": admin, "member": member, "team": team, "general": team["generalChannelId"]}


def send(api, who, channel_id, content, client_id=None):
    body = {"content": content, "clientMessageId": client_id or str(uuid.uuid4())}
    return api.call("POST", f"/channels/{channel_id}/messages", who, json=body)


def general_texts(api, who, team):
    items = api.call("GET", f"/channels/{team['generalChannelId']}/messages?limit=50", who).json()["items"]
    return [m["content"] for m in items]


def test_role_change_accepts_only_admin_or_member(api, trio):
    response = api.call("PATCH", f"/teams/{trio['team']['id']}/members/{trio['member']['id']}", trio["owner"],
                        json={"role": "OWNER"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_content_length_is_checked_after_trimming(api, trio):
    assert send(api, trio["member"], trio["general"], "  " + "a" * 4000 + "  ").status_code == 201
    assert send(api, trio["member"], trio["general"], "a" * 4001).status_code == 400
    assert send(api, trio["member"], trio["general"], "   ").status_code == 400


def test_email_is_stored_as_entered(api):
    user = api.register("ema", email="Ema.Petraite@Example.COM")
    assert user["email"] == "Ema.Petraite@Example.COM"
    assert api.client.post("/auth/register", json={"email": "ema.petraite@example.com", "tag": "ema2",
                                                    "password": "password123"}).status_code == 409


def test_unique_races_map_to_conflicts(api, trio):
    now = datetime.now(UTC)
    users = repos.DjangoUserRepository()
    with pytest.raises(errors.EmailTaken):
        users.add(User(id=None, email="PIJUS@example.com", tag="other", display_name="x", password_hash="h",
                       created_at=now))
    with pytest.raises(errors.TagTaken):
        users.add(User(id=None, email="new@example.com", tag="pijus", display_name="x", password_hash="h",
                       created_at=now))
    with pytest.raises(errors.ChannelNameTaken):
        repos.DjangoChannelRepository().add(Channel(id=None, team_id=trio["team"]["id"], name="GENERAL",
                                                    type=ChannelType.PUBLIC, is_default=False, created_at=now,
                                                    created_by_id=trio["owner"]["id"]))


def test_concurrent_duplicate_send_returns_the_first_message(api, trio, container, monkeypatch):
    first = send(api, trio["member"], trio["general"], "hello", client_id="same-id")
    assert first.status_code == 201
    # Simulate losing the race: the pre-check misses the row that the other request just inserted.
    real_find = repos.DjangoMessageRepository.find_by_client_id
    calls = []

    def racing_find(self, author_id, client_message_id):
        calls.append(client_message_id)
        return None if len(calls) == 1 else real_find(self, author_id, client_message_id)

    monkeypatch.setattr(repos.DjangoMessageRepository, "find_by_client_id", racing_find)
    again = send(api, trio["member"], trio["general"], "hello", client_id="same-id")
    assert again.status_code == 200 and again.json()["id"] == first.json()["id"]
    author = repos.DjangoUserRepository().get(trio["member"]["id"]).ref
    with pytest.raises(errors.DuplicateClientMessage):
        repos.DjangoMessageRepository().add(Message(
            id=None, channel_id=trio["general"], type=MessageType.USER, author=author, content="x",
            created_at=datetime.now(UTC), client_message_id="same-id",
        ))


def test_reactions_of_deleted_message_are_hidden(api, trio):
    message = send(api, trio["member"], trio["general"], "react to me").json()
    api.call("POST", f"/messages/{message['id']}/reactions", trio["owner"], json={"emoji": "👍"})
    api.call("DELETE", f"/messages/{message['id']}", trio["member"])
    users = api.call("GET", f"/messages/{message['id']}/reactions/👍/users", trio["owner"])
    assert users.status_code == 200 and users.json()["items"] == []


def test_search_treats_wildcards_literally(api, trio):
    send(api, trio["member"], trio["general"], "progress 50% done")
    send(api, trio["member"], trio["general"], "progress 500 done")
    send(api, trio["member"], trio["general"], r"path C:\temp")
    team_id = trio["team"]["id"]

    def search(query):
        response = api.call("GET", f"/teams/{team_id}/messages/search", trio["owner"], params={"q": query})
        return [item["message"]["content"] if "message" in item else item["content"]
                for item in response.json()["items"]]

    assert search("50%") == ["progress 50% done"]
    assert search("PROGRESS") == ["progress 500 done", "progress 50% done"]
    assert search(r"c:\t") == [r"path C:\temp"]


def test_name_filter_checks_inside_names():
    names = ProfanityNameFilter()
    assert not names.is_allowed("xfuckx")
    assert not names.is_allowed("bitchy")
    assert not names.is_allowed("sh1t.lord")
    assert names.is_allowed("michelle") and names.is_allowed("hello") and names.is_allowed("pijus_c")


def test_leaving_announces_released_tasks_and_notifies_creator(api, trio):
    owner, admin, member, team = trio["owner"], trio["admin"], trio["member"], trio["team"]
    task = api.call("POST", f"/teams/{team['id']}/tasks", admin,
                    json={"title": "Slides", "assigneeId": member["id"]}).json()
    api.call("POST", f"/tasks/{task['id']}/status", member, json={"status": "IN_PROGRESS"})
    assert api.call("POST", f"/teams/{team['id']}/leave", member).status_code == 204
    texts = general_texts(api, owner, team)
    assert texts.index("@lina left the team") < texts.index("@lina unassigned the task “Slides”")
    notifications = api.call("GET", f"/teams/{team['id']}/notifications", admin).json()["items"]
    assert any(n["type"] == "TASK_STATUS_CHANGED" and n.get("taskStatus") == "OPEN" for n in notifications)


def test_unassigning_a_started_task_notifies_the_creator(api, trio):
    owner, admin, member, team = trio["owner"], trio["admin"], trio["member"], trio["team"]
    task = api.call("POST", f"/teams/{team['id']}/tasks", admin,
                    json={"title": "Report", "assigneeId": member["id"]}).json()
    api.call("POST", f"/tasks/{task['id']}/status", member, json={"status": "IN_PROGRESS"})
    response = api.call("PATCH", f"/tasks/{task['id']}/assignee", owner, json={"assigneeId": None})
    assert response.json()["status"] == "OPEN"
    for who in (admin, member):
        kinds = [n["type"] for n in api.call("GET", f"/teams/{team['id']}/notifications", who).json()["items"]]
        assert "TASK_STATUS_CHANGED" in kinds


class FakeSocket:
    async def send_text(self, text):
        pass


def test_hub_replays_group_changes_that_arrive_while_connecting():
    hub = ConnectionHub()
    connection = Connection(FakeSocket(), user_id=7)
    assert hub.register(connection) is True
    # The group snapshot was read before the removal committed, and the leave instruction arrived meanwhile.
    asyncio.run(hub.dispatch({"kind": "leave", "userId": 7, "groups": ["channel-3"]}))
    asyncio.run(hub.dispatch({"kind": "drop", "group": "channel-4"}))
    asyncio.run(hub.dispatch({"kind": "join", "userId": 7, "groups": ["channel-5"]}))
    hub.attach(connection, ["user-7", "team-1", "channel-3", "channel-4"])
    assert connection.groups == {"user-7", "team-1", "channel-5"}


def test_websocket_token_is_redacted_from_server_logs():
    record = logging.LogRecord("uvicorn.error", logging.INFO, __file__, 1, '%s - "WebSocket %s" [accepted]',
                               ("127.0.0.1:5000", "/api/v1/ws?access_token=eyJ.secret.sig&x=1"), None)
    TokenRedactingFilter().filter(record)
    assert "secret" not in record.getMessage() and "access_token=[REDACTED]&x=1" in record.getMessage()


def test_private_channel_deletion_is_not_broadcast_to_the_team(api, client, trio):
    owner, member, team = trio["owner"], trio["member"], trio["team"]
    secret = api.call("POST", f"/teams/{team['id']}/channels", owner,
                      json={"name": "secret", "type": "PRIVATE", "memberIds": []}).json()
    token = member["headers"]["Authorization"].split()[1]
    with client.websocket_connect(f"/api/v1/ws?access_token={token}") as ws:
        assert ws.receive_json()["event"] == "connection.ready"
        assert api.call("DELETE", f"/channels/{secret['id']}", owner).status_code == 204
        send(api, owner, trio["general"], "after the delete")
        while (event := ws.receive_json())["event"] != "message.created":
            assert event["event"] != "channel.deleted"
