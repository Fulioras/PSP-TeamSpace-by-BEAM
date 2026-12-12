import { useTeam } from "./queries";

/** The team and the current user's role in it; role checks follow member.role_changed through the team query. */
export function useTeamAccess(teamId: number) {
  const query = useTeam(teamId);
  const role = query.data?.myRole;
  return { ...query, team: query.data, isOwner: role === "OWNER", isManager: role === "OWNER" || role === "ADMIN" };
}
