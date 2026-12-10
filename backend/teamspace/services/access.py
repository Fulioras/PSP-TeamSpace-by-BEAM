from __future__ import annotations

from dataclasses import dataclass

from ..domain.entities import NewNotification, Task
from ..domain.enums import NotificationType, TaskChange, TaskStatus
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
from .notifications import NotificationService
from .system_messages import SystemMessageService


@dataclass(frozen=True, slots=True)
class ReleasedTask:
    task: Task
    previous_status: TaskStatus


class TeamAccessService:
    def __init__(self, teams: TeamRepository, channels: ChannelRepository, messages: MessageRepository,
                 read_states: ReadStateRepository, notifications: NotificationRepository, tasks: TaskRepository,
                 system: SystemMessageService, notifier: NotificationService, events: EventPublisher,
                 clock: Clock) -> None:
        self._teams = teams
        self._channels = channels
        self._messages = messages
        self._read_states = read_states
        self._notifications = notifications
        self._tasks = tasks
        self._system = system
        self._notifier = notifier
        self._events = events
        self._clock = clock

    def grant(self, team_id: int, user_id: int) -> None:
        now = self._clock.now()
        channel_ids = self._channels.public_ids(team_id)
        for channel_id in channel_ids:
            self._read_states.ensure([user_id], channel_id, self._messages.newest(channel_id), now)
        self._events.join(user_id, [team_group(team_id), *map(channel_group, channel_ids)])

    def revoke(self, team_id: int, user_id: int, actor_id: int) -> list[ReleasedTask]:
        channel_ids = self._channels.all_ids(team_id)
        self._events.leave(user_id, [team_group(team_id), *map(channel_group, channel_ids)])
        self._channels.remove_user_from_team_channels(team_id, user_id)
        self._read_states.delete(user_id, channel_ids)
        self._notifications.delete_for_member(user_id, team_id)
        released = self._release_tasks(team_id, user_id, actor_id)
        self._teams.remove_member(team_id, user_id)
        return released

    def announce_released(self, team_id: int, released: list[ReleasedTask], actor_id: int, actor_tag: str) -> None:
        """Posts the unassign system messages after the leave/remove message and tells creators about reopened tasks."""
        now = self._clock.now()
        reopened = []
        for item in released:
            self._system.post(team_id, f"@{actor_tag} unassigned the task “{item.task.title}”")
            creator = item.task.created_by.id
            if (item.previous_status is not TaskStatus.OPEN and creator != actor_id
                    and self._teams.membership(team_id, creator)):
                reopened.append(NewNotification(
                    user_id=creator, team_id=team_id, type=NotificationType.TASK_STATUS_CHANGED, actor_id=actor_id,
                    created_at=now, task_id=item.task.id, task_status=TaskStatus.OPEN,
                ))
        self._notifier.notify(reopened)

    def _release_tasks(self, team_id: int, user_id: int, actor_id: int) -> list[ReleasedTask]:
        now = self._clock.now()
        released = []
        for task in self._tasks.unfinished_assigned_to(team_id, user_id):
            previous, previous_status = task.assignee, task.status
            task.assignee, task.status, task.updated_at = None, TaskStatus.OPEN, now
            self._tasks.save(task)
            self._events.event(team_group(team_id), "task.updated", {
                "task": task, "changeType": TaskChange.ASSIGNED, "changedBy": actor_id, "previousAssignee": previous,
            })
            released.append(ReleasedTask(task, previous_status))
        return released
