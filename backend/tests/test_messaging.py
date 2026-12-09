import uuid

import pytest


@pytest.fixture
def chat(api):
    owner, admin, member, other = api.user("pijus"), api.user("rokas"), api.user("lina"), api.user("ema")
    team = api.team(owner)
    for user in (admin, member, other):
        api.join(team, owner, user)
    api.promote(team, owner, admin)
    return {"owner": owner, "admin": admin, "member": member, "other": other, "team": team,
            "general": team["generalChannelId"]}


def send(api, who, channel_id, content, **extra):
    body = {"content": content, "clientMessageId": str(uuid.uuid4()), **extra}
    return api.call("POST", f"/channels/{channel_id}/messages", who, json=body)


def test_channels_visibility_and_management(api, chat):
    owner, member, other, team = chat["owner"], chat["member"], chat["other"], chat["team"]
    tid = team["id"]
    assert api.call("POST", f"/teams/{tid}/channels", member, json={"name": "x", "type": "PUBLIC"}).status_code == 403
    public = api.call("POST", f"/teams/{tid}/channels", owner, json={"name": " Backend ", "type": "PUBLIC"}).json()
    assert public["name"] == "Backend"
    dup = api.call("POST", f"/teams/{tid}/channels", owner, json={"name": "backend", "type": "PRIVATE"})
    assert dup.json()["error"]["code"] == "CHANNEL_NAME_TAKEN"
    bad = api.call("POST", f"/teams/{tid}/channels", owner, json={"name": "a", "type": "PUBLIC", "memberIds": [member["id"]]})
    assert bad.status_code == 400
    private = api.call("POST", f"/teams/{tid}/channels", owner,
                       json={"name": "secret", "type": "PRIVATE", "memberIds": [member["id"]]}).json()
    names = [c["name"] for c in api.call("GET", f"/teams/{tid}/channels", other).json()["items"]]
    assert names == ["general", "Backend"]
    assert api.call("GET", f"/channels/{private['id']}", other).json()["error"]["code"] == "CHANNEL_NOT_FOUND"
    assert api.call("GET", f"/teams/{tid}/channels", member, params={"includePrivate": True}).status_code == 403
    managed = api.call("GET", f"/teams/{tid}/channels", chat["admin"], params={"includePrivate": True}).json()["items"]
    assert {c["name"]: c["isMember"] for c in managed}["secret"] is False
    assert api.call("PATCH", f"/channels/{chat['general']}", owner, json={"name": "x"}).json()["error"]["code"] == "CHANNEL_PROTECTED"
    assert api.call("POST", f"/channels/{private['id']}/members", chat["admin"], json={"userId": other["id"]}).status_code == 201
    assert api.call("POST", f"/channels/{private['id']}/members", owner, json={"userId": other["id"]}).json()["error"]["code"] == "ALREADY_CHANNEL_MEMBER"
    members = api.call("GET", f"/channels/{private['id']}/members", other).json()["items"]
    assert {m["tag"] for m in members} == {"pijus", "lina", "ema"}
    assert api.call("POST", f"/channels/{private['id']}/leave", other).status_code == 204
    assert api.call("GET", f"/channels/{private['id']}/messages", other).status_code == 404
    assert api.call("POST", f"/channels/{public['id']}/leave", other).json()["error"]["code"] == "CHANNEL_NOT_PRIVATE"
    assert api.call("PATCH", f"/channels/{private['id']}", chat["admin"], json={"name": "renamed"}).json()["name"] == "renamed"
    assert api.call("DELETE", f"/channels/{public['id']}", member).status_code == 403
    assert api.call("DELETE", f"/channels/{public['id']}", owner).status_code == 204


def test_send_edit_delete_and_idempotency(api, chat):
    owner, member, other, general = chat["owner"], chat["member"], chat["other"], chat["general"]
    body = {"content": "  hello team  ", "clientMessageId": "abc-1"}
    first = api.call("POST", f"/channels/{general}/messages", member, json=body)
    assert first.status_code == 201 and first.json()["content"] == "hello team"
    repeat = api.call("POST", f"/channels/{general}/messages", member, json=body)
    assert repeat.status_code == 200 and repeat.json()["id"] == first.json()["id"]
    message = first.json()
    assert api.call("PATCH", f"/messages/{message['id']}", other, json={"content": "hack"}).status_code == 403
    for index in range(5):
        edited = api.call("PATCH", f"/messages/{message['id']}", member, json={"content": f"edit {index}"})
        assert edited.json()["editCount"] == index + 1
    same = api.call("PATCH", f"/messages/{message['id']}", member, json={"content": "edit 4"})
    assert same.status_code == 200
    limit = api.call("PATCH", f"/messages/{message['id']}", member, json={"content": "edit 6"})
    assert limit.json()["error"]["code"] == "EDIT_LIMIT_REACHED"
    assert api.call("DELETE", f"/messages/{message['id']}", other).status_code == 403
    deleted = api.call("DELETE", f"/messages/{message['id']}", chat["admin"]).json()
    assert deleted["isDeleted"] and deleted["content"] is None
    assert api.call("DELETE", f"/messages/{message['id']}", member).json()["isDeleted"]
    system = api.call("GET", f"/channels/{general}/messages", owner).json()["items"][0]
    assert system["type"] == "SYSTEM"
    assert api.call("DELETE", f"/messages/{system['id']}", owner).status_code == 403
    assert api.call("PATCH", f"/messages/{system['id']}", owner, json={"content": "x"}).status_code == 403


def test_history_cursors_and_around(api, chat):
    owner, general = chat["owner"], chat["general"]
    channel = api.call("POST", f"/teams/{chat['team']['id']}/channels", owner, json={"name": "log", "type": "PUBLIC"}).json()
    ids = [send(api, (owner, chat["admin"])[i % 2], channel["id"], f"m{i}").json()["id"] for i in range(12)]
    page = api.call("GET", f"/channels/{channel['id']}/messages", owner, params={"limit": 5}).json()
    assert [m["content"] for m in page["items"]] == ["m7", "m8", "m9", "m10", "m11"]
    assert page["nextCursor"] is None and page["prevCursor"]
    older = api.call("GET", f"/channels/{channel['id']}/messages", owner,
                     params={"limit": 5, "cursor": page["prevCursor"]}).json()
    assert [m["content"] for m in older["items"]] == ["m2", "m3", "m4", "m5", "m6"] and older["nextCursor"]
    newer = api.call("GET", f"/channels/{channel['id']}/messages", owner,
                     params={"limit": 5, "cursor": older["nextCursor"]}).json()
    assert [m["content"] for m in newer["items"]] == ["m7", "m8", "m9", "m10", "m11"] and newer["nextCursor"] is None
    around = api.call("GET", f"/channels/{channel['id']}/messages", owner, params={"around": ids[5], "limit": 5}).json()
    assert [m["content"] for m in around["items"]] == ["m3", "m4", "m5", "m6", "m7"]
    edge = api.call("GET", f"/channels/{channel['id']}/messages", owner, params={"around": ids[0], "limit": 5}).json()
    assert [m["content"] for m in edge["items"]] == ["m0", "m1", "m2", "m3", "m4"] and edge["prevCursor"] is None
    mixed = api.call("GET", f"/channels/{channel['id']}/messages", owner, params={"around": ids[0], "cursor": "x"})
    assert mixed.status_code == 400
    other = api.call("GET", f"/channels/{general}/messages", owner, params={"around": ids[0]})
    assert other.json()["error"]["code"] == "MESSAGE_NOT_FOUND"
