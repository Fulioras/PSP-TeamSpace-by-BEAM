import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Alert } from "react-native";
import type { Member, Task } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { keys, type PresenceItem } from "../hooks/queries";
import { navigationRef } from "../navigation/ref";
import { realtime, type ServerEvent } from "./connection";
import { appendMessage, applyMessageChange, patchMessage, updateMessages } from "./messages";
import { typingStore } from "./typing";

function currentParams(): Record<string, unknown> {
  return (navigationRef.isReady() ? navigationRef.getCurrentRoute()?.params : undefined) ?? {};
}

/** Keeps the cached data current from WebSocket events (spec 7). The REST API stays the source of truth. */
export function useRealtime() {
  const client = useQueryClient();
  const userId = useAuth().user?.id;

  useEffect(() => {
    if (userId === undefined) return;
    const closeTeam = (teamId: number, notice: string) => {
      client.invalidateQueries({ queryKey: keys.teams });
      client.removeQueries({ queryKey: keys.team(teamId) });
      if (currentParams().teamId === teamId && navigationRef.isReady()) {
        navigationRef.reset({ index: 0, routes: [{ name: "Teams", params: { notice } }] });
      } else {
        Alert.alert(notice);
      }
    };
    realtime.start();
    const unsubscribe = realtime.subscribe((event: ServerEvent) => {
      const data = event.data;
      const teamId = data.teamId as number | undefined;
      switch (event.event) {
        case "connection.ready":
          // Missed events are not replayed (spec 7.1): reload what the screens show.
          ["unread", "notifications", "presence", "messages", "tasks", "channels", "members", "pins"].forEach((key) =>
            client.invalidateQueries({ queryKey: [key] }),
          );
          break;
        case "message.created":
          updateMessages(client, data.channelId, (pages) => appendMessage(pages, data.message));
          if (data.message.author) typingStore.stop(data.channelId, data.message.author.id);
          client.invalidateQueries({ queryKey: ["unread"] });
          break;
        case "message.updated":
        case "message.deleted":
          updateMessages(client, data.channelId, (pages) => applyMessageChange(pages, data.message));
          break;
        case "reaction.added":
        case "reaction.removed":
          updateMessages(client, data.channelId, (pages) =>
            patchMessage(pages, data.messageId, (message) => {
              const mine = data.user.id === userId;
              const others = (message.reactions ?? []).filter((r) => r.emoji !== data.emoji);
              const current = (message.reactions ?? []).find((r) => r.emoji === data.emoji);
              if (data.count === 0) return { ...message, reactions: others };
              const reactedByMe = mine ? event.event === "reaction.added" : (current?.reactedByMe ?? false);
              const next = { emoji: data.emoji, count: data.count, reactedByMe };
              const reactions = current
                ? (message.reactions ?? []).map((r) => (r.emoji === data.emoji ? next : r))
                : [...(message.reactions ?? []), next];
              return { ...message, reactions };
            }),
          );
          break;
        case "message.pinned":
        case "message.unpinned":
          client.invalidateQueries({ queryKey: keys.pins(data.channelId) });
          updateMessages(client, data.channelId, (pages) =>
            patchMessage(pages, data.message?.id ?? data.messageId, (m) => ({ ...m, isPinned: event.event === "message.pinned" })),
          );
          break;
        case "typing.started":
          if (data.user.id !== userId) typingStore.start(data.channelId, data.user);
          break;
        case "typing.stopped":
          typingStore.stop(data.channelId, data.userId);
          break;
        case "presence.changed":
          client.setQueryData<PresenceItem[]>(keys.presence(data.teamId), (items) => {
            if (!items) return items;
            const others = items.filter((p) => p.id !== data.userId);
            if (data.status !== "ONLINE") return others;
            const known =
              items.find((p) => p.id === data.userId) ??
              client.getQueryData<Member[]>(keys.members(data.teamId))?.find((m) => m.id === data.userId);
            if (!known) {
              client.invalidateQueries({ queryKey: keys.presence(data.teamId) });
              return items;
            }
            return [...others, { id: data.userId, tag: known.tag, displayName: known.displayName, status: "ONLINE", availability: data.availability }];
          });
          break;
        case "channel.created":
        case "channel.updated":
        case "channel.deleted":
        case "channel.joined":
        case "channel.left": {
          client.invalidateQueries({ queryKey: ["channels"] });
          client.invalidateQueries({ queryKey: ["unread"] });
          const params = currentParams();
          const gone = event.event === "channel.deleted" || event.event === "channel.left";
          if (gone && params.channelId === data.channelId && navigationRef.isReady() && navigationRef.canGoBack()) {
            navigationRef.goBack();
            Alert.alert(event.event === "channel.deleted" ? "The channel was deleted" : "You no longer have access to this channel");
          }
          break;
        }
        case "member.joined":
        case "member.left":
        case "member.role_changed":
        case "user.updated":
          client.invalidateQueries({ queryKey: ["members"] });
          client.invalidateQueries({ queryKey: ["team"] });
          client.invalidateQueries({ queryKey: keys.teams });
          break;
        case "member.removed":
          if (data.teamName) closeTeam(data.teamId, `You were removed from ${data.teamName}`);
          else client.invalidateQueries({ queryKey: ["members"] });
          break;
        case "team.updated":
          client.invalidateQueries({ queryKey: ["team"] });
          client.invalidateQueries({ queryKey: keys.teams });
          break;
        case "team.deleted":
          closeTeam(data.teamId, "The team was deleted");
          break;
        case "task.created":
        case "task.updated":
          client.setQueryData<Task[]>(keys.tasks(data.task.teamId), (tasks) =>
            tasks ? [data.task, ...tasks.filter((t) => t.id !== data.task.id)] : tasks,
          );
          client.invalidateQueries({ queryKey: ["calendar"] });
          break;
        case "task.deleted":
          client.setQueryData<Task[]>(keys.tasks(data.teamId), (tasks) => tasks?.filter((t) => t.id !== data.taskId));
          client.invalidateQueries({ queryKey: ["calendar"] });
          break;
        case "notification.created":
        case "notification.read":
          if (teamId) client.invalidateQueries({ queryKey: keys.notifications(teamId) });
          break;
        case "readstate.updated":
          client.invalidateQueries({ queryKey: ["unread"] });
          break;
      }
    });
    return () => {
      unsubscribe();
      realtime.stop();
    };
  }, [client, userId]);
}
