from __future__ import annotations

from ..domain.groups import channel_group, team_group
from ..domain.ports import (
    ChannelRepository,
    Clock,
    EventPublisher,
    TeamRepository,
)


class TeamAccessService:
    def __init__(self, teams: TeamRepository, channels: ChannelRepository, events: EventPublisher, clock: Clock) -> None:
        self._teams = teams
        self._channels = channels
        self._events = events
        self._clock = clock

    def grant(self, team_id: int, user_id: int) -> None:
        channel_ids = self._channels.public_ids(team_id)
        self._events.join(user_id, [team_group(team_id), *map(channel_group, channel_ids)])

    def revoke(self, team_id: int, user_id: int) -> None:
        channel_ids = self._channels.all_ids(team_id)
        self._events.leave(user_id, [team_group(team_id), *map(channel_group, channel_ids)])
        self._teams.remove_member(team_id, user_id)
