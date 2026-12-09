import { useQuery } from "@tanstack/react-query";
import { api, unwrap } from "../api/client";

export const keys = {
  teams: ["teams"] as const,
  team: (teamId: number) => ["team", teamId] as const,
  members: (teamId: number) => ["members", teamId] as const,
  invites: (teamId: number) => ["invites", teamId] as const,
};

export function useTeams() {
  return useQuery({ queryKey: keys.teams, queryFn: () => unwrap(api.GET("/teams")).then((r) => r.items ?? []) });
}

export function useTeam(teamId: number) {
  return useQuery({
    queryKey: keys.team(teamId),
    queryFn: () => unwrap(api.GET("/teams/{teamId}", { params: { path: { teamId } } })),
  });
}

export function useMembers(teamId: number) {
  return useQuery({
    queryKey: keys.members(teamId),
    queryFn: () => unwrap(api.GET("/teams/{teamId}/members", { params: { path: { teamId } } })).then((r) => r.items ?? []),
  });
}
