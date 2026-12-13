import type { NotificationItem } from "../api/client";
import { STATUS_LABELS } from "./format";

/** One line describing a notification, e.g. "Rokas mentioned you in #backend". */
export function describeNotification(item: NotificationItem, channelName?: string): string {
  const actor = item.actor?.displayName ?? "Someone";
  const where = channelName ? ` in #${channelName}` : "";
  switch (item.type) {
    case "MENTION":
      return `${actor} mentioned you${where}`;
    case "CHANNEL_MENTION":
      return `${actor} notified the channel${where}`;
    case "REPLY":
      return `${actor} replied to your message${where}`;
    case "TASK_ASSIGNED":
      return `${actor} assigned you a task`;
    case "TASK_STATUS_CHANGED":
      return `${actor} moved a task to ${item.taskStatus ? STATUS_LABELS[item.taskStatus] : "a new status"}`;
    default:
      return "Notification";
  }
}

/** Where a notification leads: the channel around the message, or the task (spec 2.11 Badge and list). */
export type NotificationTarget =
  | { screen: "Channel"; params: { teamId: number; channelId: number; around?: number } }
  | { screen: "Task"; params: { teamId: number; taskId: number } }
  | null;

export function notificationTarget(teamId: number, data: { channelId?: number | null; messageId?: number | null; taskId?: number | null }): NotificationTarget {
  if (data.channelId) return { screen: "Channel", params: { teamId, channelId: data.channelId, around: data.messageId ?? undefined } };
  if (data.taskId) return { screen: "Task", params: { teamId, taskId: data.taskId } };
  return null;
}
