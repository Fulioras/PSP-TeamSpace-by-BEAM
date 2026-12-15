from teamspace.infrastructure.adapters import MemoryRateLimiter


def test_lookup_inputs_have_upper_bounds(api, client):
    user = api.user("pijus")
    huge = "x" * 10_000
    assert client.post("/auth/login", json={"email": "pijus@example.com", "password": huge}).status_code == 400
    assert client.post("/auth/login", json={"email": huge, "password": "password123"}).status_code == 400
    assert client.post("/auth/verify-email", json={"token": huge}).status_code == 400
    assert client.post("/auth/resend-verification", json={"email": huge}).status_code == 400
    assert client.get("/users/tag-available", params={"tag": huge}).status_code == 400
    assert api.call("POST", "/invites/join", user, json={"code": huge}).status_code == 400
    team = api.team(user)
    body = {"name": "big", "type": "PRIVATE", "memberIds": list(range(1, 1002))}
    assert api.call("POST", f"/teams/{team['id']}/channels", user, json=body).status_code == 400


def test_message_content_is_capped_before_trimming(api):
    user = api.user("pijus")
    team = api.team(user)
    url = f"/channels/{team['generalChannelId']}/messages"
    padded = " " * 3000 + "hello" + " " * 3000
    assert api.call("POST", url, user, json={"content": padded, "clientMessageId": "a"}).status_code == 201
    too_big = api.call("POST", url, user, json={"content": "x" * 8001, "clientMessageId": "b"})
    assert too_big.status_code == 400 and too_big.json()["error"]["code"] == "VALIDATION_ERROR"


def test_rate_limiter_forgets_finished_windows():
    now = [0.0]
    limiter = MemoryRateLimiter(clock=lambda: now[0])
    for index in range(100):
        limiter.hit(f"login:user{index}@example.com", 600)
    limiter.hit("send:1", 10)
    assert len(limiter) == 101
    assert limiter.retry_after("send:1", 1, 10) == 11

    now[0] = 20.0
    assert limiter.retry_after("send:1", 1, 10) is None
    assert len(limiter) == 100

    now[0] = 700.0
    limiter.hit("send:2", 10)
    assert len(limiter) == 1
