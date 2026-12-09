import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import type { Message, Task } from "../api/client";
import { useAuth } from "../hooks/auth";
import { keys, type MessagePages } from "../hooks/queries";
import { realtime, type ServerEvent } from "./connection";
import { typingStore } from "./typing";

function updateMessages(client: QueryClient, channelId: number, update: (pages: MessagePages) => MessagePages) {
  client.setQueriesData<MessagePages>({ queryKey: ["messages", channelId] }, (data) => (data ? update(data) : data));
}

function upsertMessage(pages: MessagePages, message: Message): MessagePages {
  const exists = pages.pages.some((page) => page.items.some((m) => m.id === message.id));
  if (exists) {
    return { ...pages, pages: pages.pages.map((page) => ({ ...page, items: page.items.map((m) => (m.id === message.id ? message : m)) })) };
  }
  const last = pages.pages[pages.pages.length - 1];
  if (!last || last.nextCursor) return pages;
  return { ...pages, pages: [...pages.pages.slice(0, -1), { ...last, items: [...last.items, message] }] };
}

export function useRealtime() {
  const client = useQueryClient();
  const { user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (!user) return;
    realtime.start();
    const unsubscribe = realtime.subscribe((event: ServerEvent) => {
      const data = event.data;
      switch (event.event) {
        case "connection.ready":
          ["unread", "notifications", "presence", "messages", "tasks", "channels", "members"].forEach((key) =>
            client.invalidateQueries({ queryKey: [key] }),
          );
          break;
        case "message.created":
          updateMessages(client, data.channelId, (pages) => upsertMessage(pages, data.message));
          if (data.message.author) typingStore.stop(data.channelId, data.message.author.id);
          break;
        case "message.updated":
        case "message.deleted":
          updateMessages(client, data.channelId, (pages) => upsertMessage(pages, data.message));
          break;
        case "typing.started":
          if (data.user.id !== user.id) typingStore.start(data.channelId, data.user);
          break;
        case "typing.stopped":
          typingStore.stop(data.channelId, data.userId);
          break;
        case "presence.changed":
          client.invalidateQueries({ queryKey: keys.presence(data.teamId) });
          break;
        case "channel.created":
        case "channel.updated":
        case "channel.deleted":
        case "channel.joined":
        case "channel.left":
          client.invalidateQueries({ queryKey: ["channels"] });
          break;
        case "member.joined":
        case "member.left":
        case "member.role_changed":
        case "user.updated":
          client.invalidateQueries({ queryKey: ["members"] });
          client.invalidateQueries({ queryKey: ["team"] });
          client.invalidateQueries({ queryKey: keys.teams });
          break;
        case "member.removed":
          if (data.teamName) {
            client.invalidateQueries({ queryKey: keys.teams });
            navigate("/", { state: { notice: `You were removed from ${data.teamName}` } });
          } else {
            client.invalidateQueries({ queryKey: ["members"] });
          }
          break;
        case "team.updated":
          client.invalidateQueries({ queryKey: ["team"] });
          client.invalidateQueries({ queryKey: keys.teams });
          break;
        case "team.deleted":
          client.invalidateQueries({ queryKey: keys.teams });
          navigate("/", { state: { notice: "The team was deleted" } });
          break;
        case "task.created":
        case "task.updated":
          client.setQueryData<Task[]>(keys.tasks(data.task.teamId), (tasks) =>
            tasks ? [data.task, ...tasks.filter((t) => t.id !== data.task.id)] : tasks,
          );
          break;
        case "task.deleted":
          client.setQueryData<Task[]>(keys.tasks(data.teamId), (tasks) => tasks?.filter((t) => t.id !== data.taskId));
          break;
      }
    });
    return () => {
      unsubscribe();
      realtime.stop();
    };
  }, [client, user, navigate]);
}
