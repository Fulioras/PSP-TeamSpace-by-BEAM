from fastapi import Response, status

from ...contracts.schemas import (
    CreatedTeamOut,
    InviteOut,
    JoinedOut,
    JoinedTeam,
    MemberOut,
    OwnershipOut,
    PresenceOut,
    TeamListItemOut,
    TeamOut,
    member_out,
    presence_out,
    team_out,
)
from ...domain.enums import Role
from .. import requests as rq
from ..deps import AppContainer, CurrentUser
from ..params import InviteId, TeamId, UserId
from ..routing import router

api = router("Teams, members and invites")


@api.get("/teams")
def list_teams(user: CurrentUser, c: AppContainer) -> dict[str, list[TeamListItemOut]]:
    return {"items": [TeamListItemOut(**team_out(s).model_dump(exclude={"created_at"})) for s in c.teams.list(user.id)]}


@api.post("/teams", status_code=status.HTTP_201_CREATED, response_model=CreatedTeamOut)
def create_team(body: rq.TeamIn, user: CurrentUser, c: AppContainer) -> CreatedTeamOut:
    summary = c.teams.create(user.id, body.name)
    return CreatedTeamOut(id=summary.team.id, name=summary.team.name, my_role=summary.my_role,
                          general_channel_id=summary.general_channel_id, created_at=summary.team.created_at)


@api.get("/teams/{teamId}", response_model=TeamOut)
def get_team(team_id: TeamId, user: CurrentUser, c: AppContainer) -> TeamOut:
    return team_out(c.teams.get(user.id, team_id))


@api.patch("/teams/{teamId}", response_model=TeamOut)
def rename_team(team_id: TeamId, body: rq.TeamIn, user: CurrentUser,
                c: AppContainer) -> TeamOut:
    return team_out(c.teams.rename(user.id, team_id, body.name))


@api.delete("/teams/{teamId}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(team_id: TeamId, user: CurrentUser, c: AppContainer) -> None:
    c.teams.delete(user.id, team_id)


@api.get("/teams/{teamId}/members")
def list_members(team_id: TeamId, user: CurrentUser,
                 c: AppContainer) -> dict[str, list[MemberOut]]:
    return {"items": [member_out(m) for m in c.members.list(user.id, team_id)]}


@api.get("/teams/{teamId}/presence")
def team_presence(team_id: TeamId, user: CurrentUser,
                  c: AppContainer) -> dict[str, list[PresenceOut]]:
    return {"items": [presence_out(entry) for entry in c.presence.team(user.id, team_id)]}


@api.patch("/teams/{teamId}/members/{userId}", response_model=MemberOut)
def change_role(team_id: TeamId,
                member_id: UserId, body: rq.RoleIn, user: CurrentUser,
                c: AppContainer) -> MemberOut:
    return member_out(c.members.change_role(user.id, team_id, member_id, Role(body.role)))


@api.delete("/teams/{teamId}/members/{userId}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(team_id: TeamId,
                  member_id: UserId, user: CurrentUser, c: AppContainer) -> None:
    c.members.remove(user.id, team_id, member_id)


@api.post("/teams/{teamId}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_team(team_id: TeamId, user: CurrentUser, c: AppContainer) -> None:
    c.members.leave(user.id, team_id)


@api.post("/teams/{teamId}/transfer-ownership", response_model=OwnershipOut)
def transfer(team_id: TeamId, body: rq.UserIdIn, user: CurrentUser,
             c: AppContainer) -> OwnershipOut:
    team = c.members.transfer(user.id, team_id, body.user_id)
    return OwnershipOut(team_id=team.id, owner_id=team.owner_id)


@api.post("/teams/{teamId}/claim-ownership", response_model=OwnershipOut)
def claim(team_id: TeamId, user: CurrentUser, c: AppContainer) -> OwnershipOut:
    team = c.members.claim(user.id, team_id)
    return OwnershipOut(team_id=team.id, owner_id=team.owner_id)


@api.get("/teams/{teamId}/invites")
def list_invites(team_id: TeamId, user: CurrentUser,
                 c: AppContainer) -> dict[str, list[InviteOut]]:
    return {"items": [InviteOut.model_validate(i) for i in c.invites.list(user.id, team_id)]}


@api.post("/teams/{teamId}/invites", status_code=status.HTTP_201_CREATED, response_model=InviteOut)
def create_invite(team_id: TeamId, user: CurrentUser, response: Response,
                  c: AppContainer) -> InviteOut:
    invite = c.invites.create(user.id, team_id)
    response.headers["Location"] = f"/api/v1/teams/{team_id}/invites/{invite.id}"
    return InviteOut.model_validate(invite)


@api.delete("/teams/{teamId}/invites/{inviteId}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invite(team_id: TeamId,
                  invite_id: InviteId, user: CurrentUser, c: AppContainer) -> None:
    c.invites.revoke(user.id, team_id, invite_id)


@api.post("/invites/join", response_model=JoinedOut)
def join(body: rq.JoinIn, user: CurrentUser, c: AppContainer) -> JoinedOut:
    summary = c.invites.join(user.id, body.code)
    return JoinedOut(team=JoinedTeam(id=summary.team.id, name=summary.team.name, my_role=summary.my_role,
                                     general_channel_id=summary.general_channel_id))
