from __future__ import annotations

from ..domain import errors
from ..domain.entities import Membership
from ..domain.enums import Role
from ..domain.ports import TeamRepository


class PermissionService:
    def __init__(self, teams: TeamRepository) -> None:
        self._teams = teams

    def membership(self, team_id: int, user_id: int) -> Membership:
        membership = self._teams.membership(team_id, user_id)
        if membership is None:
            raise errors.TeamNotFound()
        return membership

    def manager(self, team_id: int, user_id: int) -> Membership:
        membership = self.membership(team_id, user_id)
        if not membership.role.is_manager:
            raise errors.Forbidden()
        return membership

    def owner(self, team_id: int, user_id: int) -> Membership:
        membership = self.membership(team_id, user_id)
        if membership.role is not Role.OWNER:
            raise errors.Forbidden()
        return membership
