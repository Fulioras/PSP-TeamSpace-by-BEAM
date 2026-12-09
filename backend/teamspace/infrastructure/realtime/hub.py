import asyncio
import json
import secrets
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from starlette.websockets import WebSocket


def occurred_at() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def frame(event: str, data: dict[str, Any]) -> str:
    return json.dumps({"event": event, "occurredAt": occurred_at(), "data": data}, ensure_ascii=False)


class Connection:
    def __init__(self, websocket: WebSocket, user_id: int) -> None:
        self.id = f"c_{secrets.token_hex(4)}"
        self.websocket = websocket
        self.user_id = user_id
        self.groups: set[str] = set()

    async def send(self, text: str) -> None:
        try:
            await self.websocket.send_text(text)
        except Exception:
            pass


class ConnectionHub:
    def __init__(self) -> None:
        self._groups: dict[str, set[Connection]] = defaultdict(set)
        self._by_user: dict[int, set[Connection]] = defaultdict(set)

    def register(self, connection: Connection, groups: list[str]) -> bool:
        first = not self._by_user[connection.user_id]
        self._by_user[connection.user_id].add(connection)
        self._add(connection, groups)
        return first

    def unregister(self, connection: Connection) -> bool:
        for group in connection.groups:
            self._groups[group].discard(connection)
        connections = self._by_user[connection.user_id]
        connections.discard(connection)
        if not connections:
            del self._by_user[connection.user_id]
            return True
        return False

    def online_ids(self, user_ids) -> set[int]:
        return {uid for uid in user_ids if self._by_user.get(uid)}

    async def dispatch(self, envelope: dict[str, Any]) -> None:
        kind = envelope["kind"]
        if kind == "event":
            text = frame(envelope["event"], envelope["data"])
            targets = [c for c in self._groups.get(envelope["group"], ()) if c.user_id != envelope.get("excludeUser")]
            await asyncio.gather(*(connection.send(text) for connection in targets))
        elif kind == "join":
            for connection in list(self._by_user.get(envelope["userId"], ())):
                self._add(connection, envelope["groups"])
        elif kind == "leave":
            for connection in list(self._by_user.get(envelope["userId"], ())):
                for group in envelope["groups"]:
                    self._groups[group].discard(connection)
                    connection.groups.discard(group)
        elif kind == "drop":
            for connection in self._groups.pop(envelope["group"], set()):
                connection.groups.discard(envelope["group"])

    def _add(self, connection: Connection, groups: list[str]) -> None:
        for group in groups:
            self._groups[group].add(connection)
            connection.groups.add(group)
