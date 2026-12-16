from datetime import timedelta

from teamspace.infrastructure.persistence import models as m


def general_texts(api, user, team):
    history = api.call("GET", f"/channels/{team['generalChannelId']}/messages", user).json()["items"]
    return [msg["content"] for msg in history if msg["type"] == "SYSTEM"]


def test_create_team_and_join_with_invite(api):
    owner, rokas = api.user("pijus"), api.user("rokas")
    team = api.team(owner)
    assert team["myRole"] == "OWNER" and team["generalChannelId"]

    invite = api.call("POST", f"/teams/{team['id']}/invites", owner)
    assert invite.status_code == 201 and invite.headers["Location"].endswith(f"/invites/{invite.json()['id']}")
    code = invite.json()["code"]
    lowered = f"{code[:4].lower()}-{code[4:].lower()}"
    joined = api.call("POST", "/invites/join", rokas, json={"code": lowered})
    assert joined.json()["team"]["myRole"] == "MEMBER"
    again = api.call("POST", "/invites/join", rokas, json={"code": code})
    assert again.status_code == 409 and again.json()["error"]["teamId"] == team["id"]

    members = api.call("GET", f"/teams/{team['id']}/members", owner).json()["items"]
    assert [m["role"] for m in members] == ["OWNER", "MEMBER"]
    assert "@rokas joined the team" in general_texts(api, owner, team)
    assert api.call("GET", "/teams", rokas).json()["items"][0]["memberCount"] == 2


def test_invite_errors_and_rate_limit(api):
    owner, rokas = api.user("pijus"), api.user("rokas")
    team = api.team(owner)
    api.join(team, owner, rokas)
    assert api.call("POST", f"/teams/{team['id']}/invites", rokas).status_code == 403
    invite = api.call("POST", f"/teams/{team['id']}/invites", owner).json()
    m.Invite.objects.filter(pk=invite["id"]).update(expires_at=m.Invite.objects.get(pk=invite["id"]).created_at)
    outsider = api.user("lina")
    assert api.call("POST", "/invites/join", outsider, json={"code": invite["code"]}).status_code == 410
    for _ in range(9):
        assert api.call("POST", "/invites/join", outsider, json={"code": "ZZZZZZZZ"}).status_code == 404
    assert api.call("POST", "/invites/join", outsider, json={"code": "ZZZZZZZZ"}).status_code == 429
    revoke_me = api.call("POST", f"/teams/{team['id']}/invites", owner).json()
    assert api.call("DELETE", f"/teams/{team['id']}/invites/{revoke_me['id']}", owner).status_code == 204
    ids = [i["id"] for i in api.call("GET", f"/teams/{team['id']}/invites", owner).json()["items"]]
    assert revoke_me["id"] not in ids and invite["id"] not in ids


def test_role_management_matrix(api):
    owner, admin, member = api.user("pijus"), api.user("rokas"), api.user("lina")
    team = api.team(owner)
    api.join(team, owner, admin)
    api.join(team, owner, member)
    api.promote(team, owner, admin)
    tid = team["id"]
    assert api.call("PATCH", f"/teams/{tid}/members/{member['id']}", admin, json={"role": "ADMIN"}).status_code == 403
    assert api.call("PATCH", f"/teams/{tid}/members/{owner['id']}", owner, json={"role": "MEMBER"}).json()["error"]["code"] == "OWNER_CANNOT_LEAVE"
    assert api.call("DELETE", f"/teams/{tid}/members/{owner['id']}", owner).status_code == 409
    assert api.call("POST", f"/teams/{tid}/leave", owner).status_code == 409
    assert api.call("PATCH", f"/teams/{tid}", member, json={"name": "x"}).status_code == 403
    assert api.call("PATCH", f"/teams/{tid}", admin, json={"name": " Wolves "}).json()["name"] == "Wolves"
    assert api.call("DELETE", f"/teams/{tid}", admin).status_code == 403
    assert api.call("POST", f"/teams/{tid}/transfer-ownership", owner, json={"userId": member["id"]}).json()["error"]["code"] == "TARGET_NOT_ADMIN"
    assert api.call("PATCH", f"/teams/{tid}/members/999", owner, json={"role": "ADMIN"}).status_code == 404
    assert "@rokas was promoted to Admin" in general_texts(api, owner, team)


def test_transfer_and_claim_ownership(api):
    owner, admin, member = api.user("pijus"), api.user("rokas"), api.user("lina")
    team = api.team(owner)
    api.join(team, owner, admin)
    api.join(team, owner, member)
    api.promote(team, owner, admin)
    tid = team["id"]
    assert api.call("POST", f"/teams/{tid}/claim-ownership", admin).json()["error"]["code"] == "OWNER_ACTIVE"
    assert api.call("POST", f"/teams/{tid}/claim-ownership", member).status_code == 403
    m.User.objects.filter(pk=owner["id"]).update(last_seen_at=m.User.objects.get(pk=owner["id"]).created_at - timedelta(days=31))
    claimed = api.call("POST", f"/teams/{tid}/claim-ownership", admin)
    assert claimed.json() == {"teamId": tid, "ownerId": admin["id"]}
    roles = {m["id"]: m["role"] for m in api.call("GET", f"/teams/{tid}/members", admin).json()["items"]}
    assert roles[owner["id"]] == "ADMIN" and roles[admin["id"]] == "OWNER"
    moved = api.call("POST", f"/teams/{tid}/transfer-ownership", admin, json={"userId": owner["id"]})
    assert moved.json()["ownerId"] == owner["id"]
    assert general_texts(api, owner, team).count("@pijus is now the Owner of the team") == 1


def test_leaving_cleans_up_and_releases_tasks(api):
    owner, member = api.user("pijus"), api.user("rokas")
    team = api.team(owner)
    api.join(team, owner, member)
    tid = team["id"]
    task = api.call("POST", f"/teams/{tid}/tasks", owner, json={"title": "Write docs", "assigneeId": member["id"]}).json()
    api.call("POST", f"/tasks/{task['id']}/status", member, json={"status": "IN_PROGRESS"})
    assert api.call("POST", f"/teams/{tid}/leave", member).status_code == 204
    released = api.call("GET", f"/tasks/{task['id']}", owner).json()
    assert released["assignee"] is None and released["status"] == "OPEN"
    assert api.call("GET", f"/teams/{tid}", member).json()["error"]["code"] == "TEAM_NOT_FOUND"
    assert "@rokas left the team" in general_texts(api, owner, team)
    api.join(team, owner, member)
    assert api.call("DELETE", f"/teams/{tid}/members/{member['id']}", owner).status_code == 204
    assert "@rokas was removed from the team" in general_texts(api, owner, team)
    assert api.call("DELETE", f"/teams/{tid}", owner).status_code == 204
    assert api.call("GET", "/teams", owner).json()["items"] == []
