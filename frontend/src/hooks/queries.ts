import { useInfiniteQuery, useQuery, type InfiniteData } from "@tanstack/react-query";
import { api, unwrap, type Message } from "../api/client";

export const keys = {
  teams: ["teams"] as const,
  team: (teamId: number) => ["team", teamId] as const,
  members: (teamId: number) => ["members", teamId] as const,
  presence: (teamId: number) => ["presence", teamId] as const,
  channels: (teamId: number) => ["channels", teamId] as const,
  managedChannels: (teamId: number) => ["channels", teamId, "managed"] as const,
  invites: (teamId: number) => ["invites", teamId] as const,
  tasks: (teamId: number) => ["tasks", teamId] as const,
  messages: (channelId: number, around?: number) => ["messages", channelId, around ?? null] as const,
  channelMembers: (channelId: number) => ["channel-members", channelId] as const,
};

export type MessagePage = { items: Message[]; prevCursor: string | null; nextCursor: string | null };
export type MessagePages = InfiniteData<MessagePage, string | null>;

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

export function usePresence(teamId: number) {
  return useQuery({
    queryKey: keys.presence(teamId),
    queryFn: () => unwrap(api.GET("/teams/{teamId}/presence", { params: { path: { teamId } } })).then((r) => r.items ?? []),
  });
}

export function useChannels(teamId: number) {
  return useQuery({
    queryKey: keys.channels(teamId),
    queryFn: () => unwrap(api.GET("/teams/{teamId}/channels", { params: { path: { teamId } } })).then((r) => r.items ?? []),
  });
}

export function useTasks(teamId: number) {
  return useQuery({
    queryKey: keys.tasks(teamId),
    queryFn: async () => {
      const tasks = [];
      let cursor: string | undefined;
      do {
        const page = await unwrap(api.GET("/teams/{teamId}/tasks", { params: { path: { teamId }, query: { limit: 50, cursor } } }));
        tasks.push(...(page.items ?? []));
        cursor = page.nextCursor ?? undefined;
      } while (cursor);
      return tasks;
    },
  });
}

export function useMessages(channelId: number, around?: number) {
  return useInfiniteQuery({
    queryKey: keys.messages(channelId, around),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap(
        api.GET("/channels/{channelId}/messages", {
          params: { path: { channelId }, query: pageParam ? { cursor: pageParam } : { around } },
        }),
      ) as Promise<MessagePage>,
    getPreviousPageParam: (first) => first.prevCursor,
    getNextPageParam: (last) => last.nextCursor,
  });
}
