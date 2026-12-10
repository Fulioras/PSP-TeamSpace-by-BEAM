"""Push devices and push notifications (spec 2.13)."""
import pytest

from teamspace.container import Container
from teamspace.infrastructure.adapters import ConsoleEmailSender, ConsolePushSender
from teamspace.infrastructure.realtime.broker import MemoryBroker


@pytest.fixture
def container() -> Container:
    return Container(email=ConsoleEmailSender(), broker=MemoryBroker(), push_sender=ConsolePushSender(),
                     background=lambda job: job())


def register(api, who, token="ExponentPushToken[abc]", platform="ANDROID"):
    return api.call("POST", "/devices", who, json={"platform": platform, "token": token})


def test_register_device_is_idempotent_and_moves_token(api):
    pijus, rokas = api.user("pijus"), api.user("rokas")
    first = register(api, pijus)
    assert first.status_code == 201
    assert first.json()["platform"] == "ANDROID"
    again = register(api, pijus)
    assert again.status_code == 200 and again.json()["id"] == first.json()["id"]
    moved = register(api, rokas, platform="IOS")
    assert moved.status_code == 200 and moved.json()["platform"] == "IOS"
    assert api.call("DELETE", f"/devices/{first.json()['id']}", pijus).status_code == 404
    assert api.call("DELETE", f"/devices/{first.json()['id']}", rokas).status_code == 204


def test_register_device_validates(api):
    pijus = api.user("pijus")
    assert register(api, pijus, platform="WINDOWS").status_code == 400
    assert register(api, pijus, token="  ").status_code == 400
    assert api.client.post("/devices", json={"platform": "IOS", "token": "x"}).status_code == 401


def test_logout_deletes_device(api):
    pijus = api.user("pijus")
    device = register(api, pijus).json()
    response = api.call("POST", "/auth/logout", pijus, json={"refreshToken": pijus["refresh"], "deviceId": device["id"]})
    assert response.status_code == 204
    other = api.user("rokas")
    assert register(api, other).status_code == 201  # the old row is gone, so this creates a new one


def test_mention_pushes_offline_user_with_team_and_channel_title(api, container):
    pijus, rokas = api.user("pijus"), api.user("rokas")
    team = api.team(pijus)
    api.join(team, pijus, rokas)
    register(api, rokas)
    general = api.call("GET", f"/teams/{team['id']}/channels", pijus).json()["items"][0]["id"]
    response = api.call("POST", f"/channels/{general}/messages", pijus,
                        json={"content": "hi @rokas please review", "clientMessageId": "m1"})
    assert response.status_code == 201, response.text
    outbox = container.push_sender.outbox
    assert len(outbox) == 1
    token, message = outbox[0]
    assert token == "ExponentPushToken[abc]"
    assert message.title == "Vilkai · #general"
    assert message.body == "hi @rokas please review"
    assert message.data["type"] == "MENTION" and message.data["channelId"] == general


def test_plain_message_and_own_actions_are_not_pushed(api, container):
    pijus, rokas = api.user("pijus"), api.user("rokas")
    team = api.team(pijus)
    api.join(team, pijus, rokas)
    register(api, rokas)
    general = api.call("GET", f"/teams/{team['id']}/channels", pijus).json()["items"][0]["id"]
    api.call("POST", f"/channels/{general}/messages", pijus, json={"content": "hello", "clientMessageId": "m1"})
    assert container.push_sender.outbox == []


def test_task_assignment_pushes_task_title_and_invalid_token_is_deleted(api, container):
    pijus, rokas = api.user("pijus"), api.user("rokas")
    team = api.team(pijus)
    api.join(team, pijus, rokas)
    register(api, rokas, token="dead-token")
    container.push_sender.invalid.add("dead-token")
    response = api.call("POST", f"/teams/{team['id']}/tasks", pijus,
                        json={"title": "Write report", "assigneeId": rokas["id"]})
    assert response.status_code == 201, response.text
    token, message = container.push_sender.outbox[-1]
    assert (message.title, message.body, message.data["type"]) == ("Vilkai", "Write report", "TASK_ASSIGNED")
    assert message.data["taskId"] == response.json()["id"]
    # The service reported the token invalid, so the row was deleted and registering it again creates a new one.
    assert register(api, rokas, token="dead-token").status_code == 201


def test_online_user_gets_no_push(api, container):
    pijus, rokas = api.user("pijus"), api.user("rokas")
    team = api.team(pijus)
    api.join(team, pijus, rokas)
    register(api, rokas)
    container.hub._by_user[rokas["id"]].add(object())  # an open WebSocket connection
    response = api.call("POST", f"/teams/{team['id']}/tasks", pijus,
                        json={"title": "Write report", "assigneeId": rokas["id"]})
    assert response.status_code == 201
    assert container.push_sender.outbox == []
