from __future__ import annotations

from ..domain.entities import Task
from ..domain.enums import TaskChange, TaskStatus
from ..domain.groups import channel_group, team_group
from ..domain.ports import (
    ChannelRepository,
    Clock,
    EventPublisher,
    MessageRepository,
    NotificationRepository,
    ReadStateRepository,
    TaskRepository,
    TeamRepository,
)


class TeamAccessService:
    def __init__(self, teams: TeamRepository, channels: ChannelRepository, messages: MessageRepository,
                 read_states: ReadStateRepository, notifications: NotificationRepository, tasks: TaskRepository,
                 events: EventPublisher, clock: Clock) -> None:
        self._teams = teams
        self._channels = channels
        self._messages = messages
        self._read_states = read_states
        self._notifications = notifications
        self._tasks = tasks
        self._events = events
        self._clock = clock

    def grant(self, team_id: int, user_id: int) -> None:
        now = self._clock.now()
        channel_ids = self._channels.public_ids(team_id)
        for channel_id in channel_ids:
            self._read_states.ensure([user_id], channel_id, self._messages.newest(channel_id), now)
        self._events.join(user_id, [team_group(team_id), *map(channel_group, channel_ids)])

    def revoke(self, team_id: int, user_id: int) -> list[Task]:
        channel_ids = self._channels.all_ids(team_id)
        self._events.leave(user_id, [team_group(team_id), *map(channel_group, channel_ids)])
        self._channels.remove_user_from_team_channels(team_id, user_id)
        self._read_states.delete(user_id, channel_ids)
        self._notifications.delete_for_member(user_id, team_id)
        released = self._release_tasks(team_id, user_id)
        self._teams.remove_member(team_id, user_id)
        return released

    def _release_tasks(self, team_id: int, user_id: int) -> list[Task]:
        now = self._clock.now()
        released = self._tasks.unfinished_assigned_to(team_id, user_id)
        for task in released:
            previous = task.assignee
            task.assignee, task.status, task.updated_at = None, TaskStatus.OPEN, now
            self._tasks.save(task)
            self._events.event(team_group(team_id), "task.updated", {
                "task": task, "changeType": TaskChange.ASSIGNED, "changedBy": None, "previousAssignee": previous,
            })
        return released
