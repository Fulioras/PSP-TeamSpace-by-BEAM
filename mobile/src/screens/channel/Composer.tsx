import { useQuery, useQueryClient } from "@tanstack/react-query";
import * as Crypto from "expo-crypto";
import { useEffect, useRef, useState, type ComponentRef } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { ApiError, api, errorMessage, unwrap, type Message, type UserRef } from "../../api/client";
import { colors } from "../../components/ui";
import { realtime } from "../../realtime/connection";
import { appendMessage, applyMessageChange, updateMessages } from "../../realtime/messages";

const MAX_LENGTH = 4000;

const TYPING_INTERVAL = 3000;

type Props = {
  channelId: number;
  placeholder: string;
  replyTo: Message | null;
  onCancelReply: () => void;
  editing: Message | null;
  onDoneEditing: () => void;
};

export default function Composer({ channelId, placeholder, replyTo, onCancelReply, editing, onDoneEditing }: Props) {
  const client = useQueryClient();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const lastTyping = useRef(0);
  const pending = useRef<{ key: string; clientMessageId: string } | null>(null);
  const failedReply = useRef<{ content: string; parentId: number } | null>(null);
  const input = useRef<ComponentRef<typeof TextInput>>(null);

  // Spec 2.11: the suggestion list opens after at least 3 characters, max 8 people.
  const mentionQuery = /(?:^|\s)@([A-Za-z0-9_.]{3,32})$/.exec(text)?.[1] ?? "";
  const { data: suggestions } = useQuery({
    queryKey: ["mention-suggestions", channelId, mentionQuery],
    enabled: mentionQuery.length >= 3,
    queryFn: () => unwrap(api.GET("/channels/{channelId}/mention-suggestions", { params: { path: { channelId }, query: { q: mentionQuery } } })),
  });

  useEffect(() => () => realtime.send("typing.stop", { channelId }), [channelId]);

  useEffect(() => {
    if (editing) {
      setText(editing.content ?? "");
      setError(null);
      input.current?.focus();
    }
  }, [editing]);

  useEffect(() => {
    if (replyTo) input.current?.focus();
  }, [replyTo]);

  const change = (value: string) => {
    setText(value);
    if (editing) return;
    if (value.trim() && Date.now() - lastTyping.current > TYPING_INTERVAL) {
      lastTyping.current = Date.now();
      realtime.send("typing.start", { channelId });
    }
    if (!value.trim() && lastTyping.current) {
      lastTyping.current = 0;
      realtime.send("typing.stop", { channelId });
    }
  };

  const pickMention = (user: UserRef | "channel") => {
    const tag = user === "channel" ? "channel" : user.tag;
    setText(text.replace(/@([A-Za-z0-9_.]*)$/, `@${tag} `));
  };

  const deliver = async (content: string, parentId: number | null, clientMessageId: string, attempt = 0): Promise<void> => {
    try {
      const message = await unwrap(
        api.POST("/channels/{channelId}/messages", { params: { path: { channelId } }, body: { content, clientMessageId, parentId } }),
      );
      updateMessages(client, channelId, (pages) => appendMessage(pages, message));
      if (pending.current?.clientMessageId === clientMessageId) pending.current = null;
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 429 && attempt < 3) {
        setError("Sending too fast, retrying…");
        await new Promise((resolve) => setTimeout(resolve, (err.retryAfter ?? 2) * 1000));
        return deliver(content, parentId, clientMessageId, attempt + 1);
      }
      // Give the text back; sending it again reuses the same clientMessageId, so a request that did reach the
      // server is not duplicated (spec 2.6).
      setText((current) => (current.trim() ? current : content));
      failedReply.current = parentId ? { content, parentId } : null;
      setError(`${errorMessage(err)} Not sent; tap send to try again.`);
    }
  };

  const saveEdit = async (message: Message, content: string) => {
    // Spec 2.6.2: the content has to change before the edit can be saved.
    if (content === (message.content ?? "").trim()) {
      setError("Change the text to save the edit.");
      return;
    }
    setSaving(true);
    try {
      const updated = await unwrap(api.PATCH("/messages/{messageId}", { params: { path: { messageId: message.id! } }, body: { content } }));
      updateMessages(client, channelId, (pages) => applyMessageChange(pages, updated));
      setText("");
      setError(null);
      onDoneEditing();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const send = () => {
    const content = text.trim();
    if (!content) return;
    if (editing) {
      void saveEdit(editing, content);
      return;
    }
    const retried = failedReply.current?.content === content ? failedReply.current.parentId : null;
    const parentId = replyTo?.id ?? retried;
    failedReply.current = null;
    const key = JSON.stringify([channelId, parentId, content]);
    if (pending.current?.key !== key) pending.current = { key, clientMessageId: Crypto.randomUUID() };
    const { clientMessageId } = pending.current;
    setText("");
    setError(null);
    // No typing.stop on send (spec 7.2): receivers clear the indicator on message.created from this author.
    lastTyping.current = 0;
    onCancelReply();
    void deliver(content, parentId, clientMessageId);
  };

  const cancelEdit = () => {
    setText("");
    setError(null);
    onDoneEditing();
  };

  const options = suggestions?.items ?? [];
  const showChannel = !!suggestions?.canMentionChannel && "channel".startsWith(mentionQuery.toLowerCase());
  return (
    <View style={styles.wrap}>
      {mentionQuery.length >= 3 && (options.length > 0 || showChannel) && (
        <View style={styles.suggestions}>
          {showChannel && (
            <Pressable style={styles.suggestion} onPress={() => pickMention("channel")}>
              <Text style={{ fontWeight: "600" }}>@channel</Text>
              <Text style={{ color: colors.muted }}> notify everyone</Text>
            </Pressable>
          )}
          {options.map((user) => (
            <Pressable key={user.id} style={styles.suggestion} onPress={() => pickMention(user)}>
              <Text style={{ fontWeight: "600" }}>{user.displayName}</Text>
              <Text style={{ color: colors.muted }}> @{user.tag}</Text>
            </Pressable>
          ))}
        </View>
      )}
      {(replyTo || editing) && (
        <View style={styles.context}>
          <Text numberOfLines={1} style={{ flex: 1, color: colors.muted, fontSize: 13 }}>
            {editing
              ? `Editing message (${5 - (editing.editCount ?? 0)} ${5 - (editing.editCount ?? 0) === 1 ? "edit" : "edits"} left)`
              : `Replying to ${replyTo?.author ? `${replyTo.author.displayName}: ` : ""}${replyTo?.content ?? ""}`}
          </Text>
          <Pressable onPress={editing ? cancelEdit : onCancelReply} hitSlop={10} accessibilityLabel={editing ? "Cancel edit" : "Cancel reply"}>
            <Text style={{ color: colors.muted, fontSize: 16 }}>✕</Text>
          </Pressable>
        </View>
      )}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      {text.length >= MAX_LENGTH - 200 && (
        <Text style={[styles.counter, text.length >= MAX_LENGTH && { color: colors.danger }]}>
          {text.length} / {MAX_LENGTH}
        </Text>
      )}
      <View style={styles.box}>
        <TextInput
          ref={input}
          style={styles.input}
          multiline
          placeholder={placeholder}
          placeholderTextColor={colors.muted}
          value={text}
          maxLength={MAX_LENGTH}
          onChangeText={change}
          accessibilityLabel="Write a message"
        />
        <Pressable onPress={send} disabled={!text.trim() || saving} style={[styles.send, (!text.trim() || saving) && { opacity: 0.4 }]} accessibilityLabel={editing ? "Save" : "Send"}>
          <Text style={{ color: "#fff", fontWeight: "700" }}>{editing ? "✓" : "➤"}</Text>
        </Pressable>
      </View>
    </View>
  );
}

export const styles = StyleSheet.create({
  counter: { color: colors.muted, fontSize: 12, textAlign: "right", marginBottom: 4 },
  wrap: { paddingHorizontal: 10, paddingTop: 6, paddingBottom: 6, backgroundColor: colors.surface, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.line },
  box: { flexDirection: "row", alignItems: "flex-end", gap: 8 },
  input: {
    flex: 1,
    maxHeight: 140,
    minHeight: 40,
    borderWidth: 1,
    borderColor: colors.lineStrong,
    borderRadius: 20,
    paddingHorizontal: 14,
    paddingTop: 10,
    paddingBottom: 10,
    fontSize: 15,
    color: colors.text,
  },
  send: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.accent, alignItems: "center", justifyContent: "center" },
  error: { color: colors.danger, fontSize: 13, marginBottom: 4 },
  context: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 6, paddingBottom: 6 },
  suggestions: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, marginBottom: 6, overflow: "hidden" },
  suggestion: { flexDirection: "row", paddingHorizontal: 12, paddingVertical: 10, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line },
});
