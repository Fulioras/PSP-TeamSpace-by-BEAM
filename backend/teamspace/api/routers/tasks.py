from datetime import date
from typing import Annotated

from fastapi import Query, Response, status

from ...contracts.schemas import TaskOut
from ...domain.enums import TaskStatus
from .. import requests as rq
from ..deps import AppContainer, CurrentUser, Cursor, Limit
from ..params import TaskId, TeamId
from ..routing import router

api = router("Tasks")


@api.get("/teams/{teamId}/tasks")
def list_tasks(team_id: TeamId, user: CurrentUser, c: AppContainer, status_filter: Annotated[
        TaskStatus | None, Query(alias="status")] = None, assignee_id: Annotated[int | None, Query(alias="assigneeId")] = None,
        limit: Limit = 20, cursor: Cursor = None) -> dict:
    page = c.tasks.list(user.id, team_id, status_filter, assignee_id, cursor, limit)
    return {"items": [TaskOut.model_validate(t) for t in page.items], "nextCursor": page.next_cursor}


@api.post("/teams/{teamId}/tasks", status_code=status.HTTP_201_CREATED, response_model=TaskOut)
def create_task(team_id: TeamId, body: rq.TaskCreateIn, user: CurrentUser, response: Response,
                c: AppContainer) -> TaskOut:
    task = c.tasks.create(user.id, team_id, body.title, body.description, body.due_date, body.assignee_id)
    response.headers["Location"] = f"/api/v1/tasks/{task.id}"
    return TaskOut.model_validate(task)


@api.get("/tasks/{taskId}", response_model=TaskOut)
def get_task(task_id: TaskId, user: CurrentUser, c: AppContainer) -> TaskOut:
    return TaskOut.model_validate(c.tasks.get(user.id, task_id))


@api.patch("/tasks/{taskId}", response_model=TaskOut)
def edit_task(task_id: TaskId, body: rq.TaskEditIn, user: CurrentUser, c: AppContainer) -> TaskOut:
    changes = body.model_dump(exclude_unset=True)
    if changes.get("description") is None:
        changes.pop("description", None)
    if "title" in changes and changes["title"] is None:
        changes.pop("title")
    return TaskOut.model_validate(c.tasks.edit(user.id, task_id, changes))


@api.delete("/tasks/{taskId}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: TaskId, user: CurrentUser, c: AppContainer) -> None:
    c.tasks.delete(user.id, task_id)


@api.patch("/tasks/{taskId}/assignee", response_model=TaskOut)
def assign_task(task_id: TaskId, body: rq.AssigneeIn, user: CurrentUser, c: AppContainer) -> TaskOut:
    return TaskOut.model_validate(c.tasks.assign(user.id, task_id, body.assignee_id))


@api.post("/tasks/{taskId}/take", response_model=TaskOut)
def take_task(task_id: TaskId, user: CurrentUser, c: AppContainer) -> TaskOut:
    return TaskOut.model_validate(c.tasks.take(user.id, task_id))


@api.post("/tasks/{taskId}/status", response_model=TaskOut)
def change_status(task_id: TaskId, body: rq.StatusIn, user: CurrentUser, c: AppContainer) -> TaskOut:
    return TaskOut.model_validate(c.tasks.change_status(user.id, task_id, body.status, body.comment))


@api.get("/users/me/tasks")
def my_tasks(start: Annotated[date, Query(alias="from")], end: Annotated[date, Query(alias="to")],
             user: CurrentUser, c: AppContainer) -> dict[str, list[TaskOut]]:
    return {"items": [TaskOut.model_validate(t) for t in c.tasks.my_tasks(user.id, start, end)]}
