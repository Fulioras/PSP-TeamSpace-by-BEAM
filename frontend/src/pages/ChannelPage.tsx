import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { ApiError, api, errorMessage, unwrap } from "../api/client";
import MessageItem from "../components/MessageItem";
import { useMe } from "../hooks/auth";
import { keys, useChannels, useMessages, type MessagePages } from "../hooks/queries";
import { useNumberParam, useTeamContext } from "../hooks/team";
import { realtime } from "../realtime/connection";
import { useTyping } from "../realtime/typing";

const TYPING_INTERVAL = 3000;

function Composer({ channelId }: { channelId: number }) {
  const client = useQueryClient();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const lastTyping = useRef(0);
  const input = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    input.current?.focus();
  }, [channelId]);

  useEffect(() => () => realtime.send("typing.stop", { channelId }), [channelId]);

  const change = (value: string) => {
    setText(value);
    if (value.trim() && Date.now() - lastTyping.current > TYPING_INTERVAL) {
      lastTyping.current = Date.now();
      realtime.send("typing.start", { channelId });
    }
    if (!value.trim() && lastTyping.current) {
      lastTyping.current = 0;
      realtime.send("typing.stop", { channelId });
    }
  };

  const send = async (clientMessageId = crypto.randomUUID(), attempt = 0): Promise<void> => {
    const content = text.trim();
    if (!content) return;
    try {
      const message = await unwrap(
        api.POST("/channels/{channelId}/messages", { params: { path: { channelId } }, body: { content, clientMessageId } }),
      );
      client.setQueriesData<MessagePages>({ queryKey: ["messages", channelId] }, (data) => {
        if (!data || data.pages.some((p) => p.items.some((m) => m.id === message.id))) return data;
        const last = data.pages[data.pages.length - 1];
        if (last.nextCursor) return data;
        return { ...data, pages: [...data.pages.slice(0, -1), { ...last, items: [...last.items, message] }] };
      });
      setText("");
      setError(null);
      lastTyping.current = 0;
    } catch (err) {
      if (err instanceof ApiError && err.status === 429 && attempt < 3) {
        setError("Sending too fast, retrying…");
        await new Promise((resolve) => setTimeout(resolve, 2000));
        return send(clientMessageId, attempt + 1);
      }
      setError(errorMessage(err));
    }
  };

  const keyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send();
    }
  };

  return (
    <div className="relative border-t border-slate-200 bg-white p-3">
      <div className="flex gap-2">
        <textarea
          ref={input}
          className="input resize-none"
          rows={2}
          placeholder="Write a message. Enter sends, Shift+Enter adds a line."
          value={text}
          maxLength={4000}
          onChange={(e) => change(e.target.value)}
          onKeyDown={keyDown}
        />
        <button className="btn-primary" onClick={() => void send()} disabled={!text.trim()}>
          Send
        </button>
      </div>
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export default function ChannelPage() {
  const channelId = useNumberParam("channelId");
  const { team, isManager } = useTeamContext();
  const teamId = team.id!;
  const me = useMe();
  const client = useQueryClient();
  const { data: channels = [] } = useChannels(teamId);
  const channel = channels.find((c) => c.id === channelId);

  const messages = useMessages(channelId);
  const items = useMemo(() => messages.data?.pages.flatMap((page) => page.items) ?? [], [messages.data]);
  const typing = useTyping(channelId);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView();
  }, [messages.isSuccess]);

  const newest = items[items.length - 1];
  useEffect(() => {
    if (!newest || messages.hasNextPage) return;
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [newest, messages.hasNextPage]);

  const leave = async () => {
    await api.POST("/channels/{channelId}/leave", { params: { path: { channelId } } });
    client.invalidateQueries({ queryKey: keys.channels(teamId) });
  };

  if (messages.error) return <p className="p-6 text-red-600">{errorMessage(messages.error)}</p>;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-2">
        <h1 className="font-semibold">
          {channel?.type === "PRIVATE" ? "🔒 " : "# "}
          {channel?.name}
        </h1>
        {channel?.type === "PRIVATE" && (
          <button className="btn-ghost ml-auto text-xs" onClick={leave}>
            Leave channel
          </button>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto py-2">
        {messages.hasPreviousPage && (
          <div className="text-center">
            <button className="btn-ghost text-xs" onClick={() => messages.fetchPreviousPage()} disabled={messages.isFetchingPreviousPage}>
              Load older messages
            </button>
          </div>
        )}
        {messages.isLoading && <p className="px-4 text-slate-500">Loading…</p>}
        {items.map((message) => (
          <div key={message.id}>
            <MessageItem
              message={message}
              me={me}
              isManager={isManager}
            />
          </div>
        ))}
        {messages.hasNextPage && (
          <div className="text-center">
            <button className="btn-ghost text-xs" onClick={() => messages.fetchNextPage()} disabled={messages.isFetchingNextPage}>
              Load newer messages
            </button>
          </div>
        )}
        <div ref={bottom} />
      </div>
      <div className="h-5 px-4 text-xs text-slate-500">
        {typing.length > 0 && `${typing.map((t) => t.displayName).join(", ")} ${typing.length > 1 ? "are" : "is"} typing…`}
      </div>
      <Composer channelId={channelId} />
    </div>
  );
}
