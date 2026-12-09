from dataclasses import dataclass

from ..entities import Task
from ..enums import Role, TaskStatus

STATUS_LABELS = {
    TaskStatus.OPEN: "Open",
    TaskStatus.IN_PROGRESS: "In progress",
    TaskStatus.PENDING_REVIEW: "Pending review",
    TaskStatus.DONE: "Done",
}


@dataclass(frozen=True, slots=True)
class Transition:
    assignee_allowed: bool
    needs_assignee: bool = False
    needs_comment: bool = False


TRANSITIONS: dict[tuple[TaskStatus, TaskStatus], Transition] = {
    (TaskStatus.OPEN, TaskStatus.IN_PROGRESS): Transition(assignee_allowed=True, needs_assignee=True),
    (TaskStatus.IN_PROGRESS, TaskStatus.PENDING_REVIEW): Transition(assignee_allowed=True),
    (TaskStatus.PENDING_REVIEW, TaskStatus.DONE): Transition(assignee_allowed=False),
    (TaskStatus.PENDING_REVIEW, TaskStatus.IN_PROGRESS): Transition(assignee_allowed=False, needs_comment=True),
}


def can_manage_task(role: Role, user_id: int, task: Task) -> bool:
    return role is Role.OWNER or (role is Role.ADMIN and task.created_by.id == user_id)


def can_assign_to(role: Role, user_id: int, task: Task, target_role: Role) -> bool:
    if role is Role.OWNER:
        return True
    return role is Role.ADMIN and task.created_by.id == user_id and target_role is Role.MEMBER
