import { useQueryClient } from "@tanstack/react-query";
import * as Crypto from "expo-crypto";
import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { ApiError, api, errorMessage, unwrap } from "../../api/client";
import { colors } from "../../components/ui";
import { realtime } from "../../realtime/connection";
import { appendMessage, updateMessages } from "../../realtime/messages";

const TYPING_INTERVAL = 3000;

export default function Composer({ channelId, placeholder }: { channelId: number; placeholder: string }) {
  const client = useQueryClient();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const lastTyping = useRef(0);
  const pending = useRef<{ key: string; clientMessageId: string } | null>(null);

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

  const deliver = async (content: string, clientMessageId: string, attempt = 0): Promise<void> => {
    try {
      const message = await unwrap(api.POST("/channels/{channelId}/messages", { params: { path: { channelId } }, body: { content, clientMessageId } }));
      updateMessages(client, channelId, (pages) => appendMessage(pages, message));
      if (pending.current?.clientMessageId === clientMessageId) pending.current = null;
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 429 && attempt < 3) {
        setError("Sending too fast, retrying…");
        await new Promise((resolve) => setTimeout(resolve, (err.retryAfter ?? 2) * 1000));
        return deliver(content, clientMessageId, attempt + 1);
      }
      // Give the text back; sending it again reuses the same clientMessageId, so a request that did reach the
      // server is not duplicated (spec 2.6).
      setText((current) => (current.trim() ? current : content));
      setError(`${errorMessage(err)} Not sent; tap send to try again.`);
    }
  };

  const send = () => {
    const content = text.trim();
    if (!content) return;
    const key = JSON.stringify([channelId, content]);
    if (pending.current?.key !== key) pending.current = { key, clientMessageId: Crypto.randomUUID() };
    const { clientMessageId } = pending.current;
    setText("");
    setError(null);
    lastTyping.current = 0;
    void deliver(content, clientMessageId);
  };

  return (
    <View style={styles.wrap}>
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <View style={styles.box}>
        <TextInput
          style={styles.input}
          multiline
          placeholder={placeholder}
          placeholderTextColor={colors.muted}
          value={text}
          maxLength={4000}
          onChangeText={change}
          accessibilityLabel="Write a message"
        />
        <Pressable onPress={send} disabled={!text.trim()} style={[styles.send, !text.trim() && { opacity: 0.4 }]} accessibilityLabel="Send">
          <Text style={{ color: "#fff", fontWeight: "700" }}>➤</Text>
        </Pressable>
      </View>
    </View>
  );
}

export const styles = StyleSheet.create({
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
});
