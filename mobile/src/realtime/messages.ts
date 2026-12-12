import type { QueryClient } from "@tanstack/react-query";
import type { Message } from "../api/client";
import type { MessagePages } from "../hooks/queries";
import { previewOf } from "../lib/format";

export function updateMessages(client: QueryClient, channelId: number, update: (pages: MessagePages) => MessagePages) {
  client.setQueriesData<MessagePages>({ queryKey: ["messages", channelId] }, (data) => (data ? update(data) : data));
}

export function patchMessage(pages: MessagePages, id: number, patch: (m: Message) => Message): MessagePages {
  return { ...pages, pages: pages.pages.map((page) => ({ ...page, items: page.items.map((m) => (m.id === id ? patch(m) : m)) })) };
}

/** Adds a new message at the end, unless the newest page is not loaded (the list then shows "Load newer"). */
export function appendMessage(pages: MessagePages, message: Message): MessagePages {
  const exists = pages.pages.some((page) => page.items.some((m) => m.id === message.id));
  if (exists) return patchMessage(pages, message.id!, () => message);
  const last = pages.pages[pages.pages.length - 1];
  if (!last || last.nextCursor) return pages;
  return { ...pages, pages: [...pages.pages.slice(0, -1), { ...last, items: [...last.items, message] }] };
}

/** Replaces a changed message and refreshes the quote in every reply to it (spec 2.9: the quote shows the current text). */
export function applyMessageChange(pages: MessagePages, message: Message): MessagePages {
  const quote = { preview: message.isDeleted ? null : previewOf(message.content), isDeleted: !!message.isDeleted };
  return {
    ...pages,
    pages: pages.pages.map((page) => ({
      ...page,
      items: page.items.map((m) => {
        if (m.id === message.id) return message;
        if (m.parentId === message.id && m.parent) return { ...m, parent: { ...m.parent, ...quote } };
        return m;
      }),
    })),
  };
}
