import uuid


def receive_until(ws, event_name, limit=20, **match):
    for _ in range(limit):
        event = ws.receive_json()
        if event["event"] == event_name and all(event["data"].get(k) == v for k, v in match.items()):
            return event
    raise AssertionError(f"{event_name} not received")


def test_websocket_rejects_bad_token(client):
    import pytest
    from starlette.testclient import WebSocketDenialResponse

    with pytest.raises(WebSocketDenialResponse) as denied:
        with client.websocket_connect("/api/v1/ws?access_token=bad"):
            pass
    assert denied.value.status_code == 401


def test_live_messages_typing_and_presence(api, client):
    owner, member = api.user("pijus"), api.user("rokas")
    team = api.team(owner)
    api.join(team, owner, member)
    general = team["generalChannelId"]
    owner_token = owner["headers"]["Authorization"].split()[1]
    member_token = member["headers"]["Authorization"].split()[1]

    with client.websocket_connect(f"/api/v1/ws?access_token={owner_token}") as owner_ws:
        ready = owner_ws.receive_json()
        assert ready["event"] == "connection.ready" and ready["data"]["userId"] == owner["id"]
        with client.websocket_connect(f"/api/v1/ws?access_token={member_token}") as member_ws:
            assert member_ws.receive_json()["event"] == "connection.ready"
            presence = receive_until(owner_ws, "presence.changed", userId=member["id"])
            assert presence["data"] == {"teamId": team["id"], "userId": member["id"], "status": "ONLINE", "availability": None}
            online = api.call("GET", f"/teams/{team['id']}/presence", owner).json()["items"]
            assert {p["id"] for p in online} == {owner["id"], member["id"]}

            member_ws.send_json({"action": "typing.start", "data": {"channelId": general}})
            typing = receive_until(owner_ws, "typing.started")
            assert typing["data"]["user"]["tag"] == "rokas"

            client_id = str(uuid.uuid4())
            api.call("POST", f"/channels/{general}/messages", member, json={"content": "hi @pijus", "clientMessageId": client_id})
            created = receive_until(owner_ws, "message.created")
            assert created["data"]["clientMessageId"] == client_id
            assert created["data"]["message"]["content"] == "hi @pijus"
            notified = receive_until(owner_ws, "notification.created")
            assert notified["data"]["notification"]["type"] == "MENTION" and notified["data"]["unreadCount"] == 1

            member_ws.send_json({"action": "typing.start", "data": {"channelId": 99999}})
            error = receive_until(member_ws, "connection.error")
            assert error["data"]["code"] == "CHANNEL_NOT_FOUND"
            member_ws.send_text("not json")
            assert receive_until(member_ws, "connection.error")["data"]["code"] == "VALIDATION_ERROR"

            api.call("DELETE", f"/teams/{team['id']}/members/{member['id']}", owner)
            removed = receive_until(member_ws, "member.removed")
            assert removed["data"] == {"teamId": team["id"], "teamName": "Vilkai"}
            system = receive_until(owner_ws, "message.created")
            assert system["data"]["message"]["content"] == "@rokas was removed from the team"
