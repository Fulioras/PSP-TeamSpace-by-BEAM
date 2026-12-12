import { memo } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import type { Me, Message } from "../api/client";
import { formatTime } from "../lib/format";
import { Avatar, colors } from "./ui";

type Props = {
  message: Message;
  me: Me;
  highlighted: boolean;
  /** Follows another message of the same author: no avatar or name. */
  compact: boolean;
  onLongPress: (message: Message) => void;
};

function MessageItem({ message, me, highlighted, compact, onLongPress }: Props) {
  if (message.type === "SYSTEM") {
    return (
      <View style={[styles.system, highlighted && styles.highlighted]}>
        <Text style={styles.systemText}>
          {message.content} · {formatTime(message.createdAt!, me)}
        </Text>
      </View>
    );
  }
  const author = message.author?.displayName ?? "Unknown";
  return (
    <Pressable onLongPress={() => onLongPress(message)} style={[styles.row, compact && { paddingTop: 2 }, highlighted && styles.highlighted]}>
      <View style={{ width: 36 }}>{!compact && <Avatar name={author} />}</View>
      <View style={{ flex: 1 }}>
        {!compact && (
          <Text style={styles.header}>
            <Text style={styles.author}>{author}</Text>
            <Text style={styles.time}>  {formatTime(message.createdAt!, me)}</Text>
          </Text>
        )}
        {message.isDeleted ? (
          <Text style={styles.deleted}>Message deleted</Text>
        ) : (
          <Text style={styles.content}>
            {message.content}
            {message.editedAt ? <Text style={styles.time}> (edited)</Text> : null}
          </Text>
        )}
      </View>
    </Pressable>
  );
}

export default memo(MessageItem);

export const styles = StyleSheet.create({
  row: { flexDirection: "row", gap: 10, paddingHorizontal: 12, paddingTop: 10, paddingBottom: 2 },
  header: { marginBottom: 2 },
  author: { fontWeight: "700", color: colors.text, fontSize: 15 },
  time: { color: colors.muted, fontSize: 12 },
  content: { fontSize: 15, color: colors.text, lineHeight: 21 },
  deleted: { fontSize: 15, color: colors.muted, fontStyle: "italic" },
  system: { paddingHorizontal: 12, paddingVertical: 6, alignItems: "center" },
  systemText: { color: colors.muted, fontSize: 13, textAlign: "center" },
  highlighted: { backgroundColor: colors.highlight },
});
