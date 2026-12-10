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
        # Group changes that arrive while the connection's groups are still being read from the database.
        self.pending: list[dict[str, Any]] | None = []

    async def send(self, text: str) -> None:
        try:
            await self.websocket.send_text(text)
        except Exception:
            pass


class ConnectionHub:
    def __init__(self) -> None:
        self._groups: dict[str, set[Connection]] = defaultdict(set)
        self._by_user: dict[int, set[Connection]] = defaultdict(set)

    def register(self, connection: Connection) -> bool:
        """Registers a connection with no groups yet; call attach() once its groups are known."""
        first = not self._by_user[connection.user_id]
        self._by_user[connection.user_id].add(connection)
        return first

    def attach(self, connection: Connection, groups: list[str]) -> None:
        """Applies the group snapshot, then replays changes dispatched since register().

        The snapshot may have been read before a membership change committed; replaying its join, leave
        and drop instructions on top keeps a removed user from staying in a group (spec 7.3).
        """
        self._add(connection, groups)
        pending, connection.pending = connection.pending or [], None
        for envelope in pending:
            self._apply(connection, envelope)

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
        elif kind in ("join", "leave"):
            for connection in list(self._by_user.get(envelope["userId"], ())):
                self._apply(connection, envelope)
        elif kind == "drop":
            for connection in self._groups.pop(envelope["group"], set()):
                connection.groups.discard(envelope["group"])
            for connections in self._by_user.values():
                for connection in connections:
                    if connection.pending is not None:
                        connection.pending.append(envelope)

    def _apply(self, connection: Connection, envelope: dict[str, Any]) -> None:
        if connection.pending is not None:
            connection.pending.append(envelope)
        elif envelope["kind"] == "join":
            self._add(connection, envelope["groups"])
        elif envelope["kind"] == "leave":
            for group in envelope["groups"]:
                self._groups[group].discard(connection)
                connection.groups.discard(group)
        elif envelope["kind"] == "drop":
            self._groups.get(envelope["group"], set()).discard(connection)
            connection.groups.discard(envelope["group"])

    def _add(self, connection: Connection, groups: list[str]) -> None:
        for group in groups:
            self._groups[group].add(connection)
            connection.groups.add(group)
