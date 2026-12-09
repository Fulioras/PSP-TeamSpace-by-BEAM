import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, errorMessage, unwrap, type Me, type Message } from "../api/client";
import type { MessagePages } from "../hooks/queries";
import { formatDateTime } from "../lib/format";
import { Avatar } from "./ui";

type Props = {
  message: Message;
  me: Me;
  isManager: boolean;
};

function replaceInCache(pages: MessagePages | undefined, message: Message): MessagePages | undefined {
  if (!pages) return pages;
  return { ...pages, pages: pages.pages.map((p) => ({ ...p, items: p.items.map((m) => (m.id === message.id ? message : m)) })) };
}

export default function MessageItem({ message, me, isManager }: Props) {
  const client = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(message.content ?? "");
  const [error, setError] = useState<string | null>(null);
  const messageId = message.id!;
  const channelId = message.channelId!;
  const isSystem = message.type === "SYSTEM";
  const isMine = message.author?.id === me.id;

  const store = (updated: Message) => client.setQueriesData<MessagePages>({ queryKey: ["messages", channelId] }, (d) => replaceInCache(d, updated));
  const fail = (err: unknown) => setError(errorMessage(err));

  const edit = useMutation({
    mutationFn: () => unwrap(api.PATCH("/messages/{messageId}", { params: { path: { messageId } }, body: { content: draft } })),
    onSuccess: (updated) => {
      store(updated);
      setEditing(false);
      setError(null);
    },
    onError: fail,
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE("/messages/{messageId}", { params: { path: { messageId } } })),
    onSuccess: store,
    onError: fail,
  });

  if (isSystem) {
    return (
      <div id={`message-${messageId}`} className="flex items-center gap-2 px-4 py-1 text-sm text-slate-500">
        <span className="italic">{message.content}</span>
        <span className="text-xs text-slate-400">{formatDateTime(message.createdAt!, me)}</span>
      </div>
    );
  }

  const canDelete = !message.isDeleted && (isMine || isManager);
  const canEdit = !message.isDeleted && isMine && (message.editCount ?? 0) < 5;

  return (
    <div
      id={`message-${messageId}`}
      className="group relative flex gap-3 px-4 py-2 hover:bg-slate-50"
    >
      <Avatar name={message.author?.displayName ?? "?"} />
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className="font-semibold">{message.author?.displayName}</span>
          <span className="text-xs text-slate-400">@{message.author?.tag}</span>
          <span className="text-xs text-slate-400">{formatDateTime(message.createdAt!, me)}</span>
          {message.editedAt && <span className="text-xs text-slate-400">(edited)</span>}
        </div>
        {message.isDeleted ? (
          <p className="text-sm italic text-slate-400">Message deleted</p>
        ) : editing ? (
          <div>
            <textarea className="input" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={4000} rows={3} />
            <div className="mt-1 flex gap-2">
              <button className="btn-primary" disabled={!draft.trim() || draft.trim() === message.content || edit.isPending} onClick={() => edit.mutate()}>
                Save
              </button>
              <button className="btn-secondary" onClick={() => setEditing(false)}>
                Cancel
              </button>
              <span className="self-center text-xs text-slate-400">{5 - (message.editCount ?? 0)} edits left</span>
            </div>
          </div>
        ) : (
          <p className="whitespace-pre-wrap break-words text-sm">
            {message.content}
          </p>
        )}
        {error && <p className="text-xs text-red-600">{error}</p>}
      </div>
      {!message.isDeleted && !editing && (
        <div className="absolute -top-3 right-4 hidden gap-1 rounded-md border border-slate-200 bg-white p-0.5 shadow-sm group-hover:flex">
          {canEdit && (
            <button className="btn-ghost px-2 py-0.5" onClick={() => { setDraft(message.content ?? ""); setEditing(true); }} title="Edit">
              ✏️
            </button>
          )}
          {canDelete && (
            <button className="btn-ghost px-2 py-0.5" onClick={() => remove.mutate()} title="Delete">
              🗑
            </button>
          )}
        </div>
      )}
    </div>
  );
}
