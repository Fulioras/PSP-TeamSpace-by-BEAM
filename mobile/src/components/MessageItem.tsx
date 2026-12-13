import { useQuery } from "@tanstack/react-query";
import { memo, useState, type ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { api, unwrap, type Me, type Message, type ReactionSummary } from "../api/client";
import { formatTime } from "../lib/format";
import { Avatar, colors, Sheet } from "./ui";

type Props = {
  message: Message;
  me: Me;
  highlighted: boolean;
  /** Follows another message of the same author: no avatar or name. */
  compact: boolean;
  onLongPress: (message: Message) => void;
  onToggleReaction: (message: Message, emoji: string, mine: boolean) => void;
  onOpenOriginal: (messageId: number) => void;
};

/**
 * Spec 2.11 Rendering: the client does not search the text; it highlights the ranges the server sent and shows
 * the mentioned user's current @tag there. Mentions of the current user and @channel are stronger.
 */
export function MessageText({ message, me }: { message: Message; me: Me }) {
  const text = message.content ?? "";
  const ranges = (message.mentions ?? [])
    .flatMap((mention) =>
      (mention.ranges ?? []).map((range) => ({
        start: range.start ?? 0,
        length: range.length ?? 0,
        label: mention.type === "CHANNEL" ? "@channel" : `@${mention.tag}`,
        strong: mention.type === "CHANNEL" || mention.userId === me.id,
      })),
    )
    .sort((a, b) => a.start - b.start);
  const parts: ReactNode[] = [];
  let cursor = 0;
  ranges.forEach((range, index) => {
    if (range.start < cursor) return;
    parts.push(text.slice(cursor, range.start));
    parts.push(
      <Text key={index} style={[styles.mention, range.strong && styles.mentionMe]}>
        {range.label}
      </Text>,
    );
    cursor = range.start + range.length;
  });
  parts.push(text.slice(cursor));
  return <>{parts}</>;
}

function ReactionChip({ messageId, reaction, onToggle }: { messageId: number; reaction: ReactionSummary; onToggle: () => void }) {
  const [open, setOpen] = useState(false);
  const emoji = reaction.emoji!;
  const { data } = useQuery({
    queryKey: ["reaction-users", messageId, emoji, reaction.count],
    enabled: open,
    queryFn: () => unwrap(api.GET("/messages/{messageId}/reactions/{emoji}/users", { params: { path: { messageId, emoji } } })),
  });
  const users = data?.items ?? [];
  const more = (reaction.count ?? 0) - users.length;
  return (
    <>
      {/* Spec 2.10: a long press on the chip shows who reacted. */}
      <Pressable onPress={onToggle} onLongPress={() => setOpen(true)} style={[styles.chip, reaction.reactedByMe && styles.chipMine]}>
        <Text style={{ fontSize: 14 }}>
          {emoji} {reaction.count}
        </Text>
      </Pressable>
      <Sheet visible={open} title={`Reacted with ${emoji}`} onClose={() => setOpen(false)}>
        {data ? (
          <Text style={{ fontSize: 16, marginBottom: 16 }}>
            {users.map((u) => u.displayName).join(", ")}
            {more > 0 ? ` and ${more} more` : ""}
          </Text>
        ) : (
          <Text style={{ color: colors.muted }}>Loading…</Text>
        )}
      </Sheet>
    </>
  );
}

function MessageItem({ message, me, highlighted, compact, onLongPress, onToggleReaction, onOpenOriginal }: Props) {
  const mentionsMe = (message.mentions ?? []).some((m) => m.type === "CHANNEL" || m.userId === me.id);
  const parent = message.parent;
  const quote = parent ? (
    <Pressable onPress={() => onOpenOriginal(parent.id!)} style={styles.quote} accessibilityLabel="Open the original message">
      <Text numberOfLines={2} style={styles.quoteText}>
        <Text style={{ fontWeight: "700" }}>↪ {parent.author ? parent.author.displayName : "System"}: </Text>
        {parent.isDeleted ? <Text style={{ fontStyle: "italic" }}>Message deleted</Text> : parent.preview}
      </Text>
    </Pressable>
  ) : null;

  if (message.type === "SYSTEM") {
    return (
      <Pressable onLongPress={() => onLongPress(message)} style={[styles.system, highlighted && styles.highlighted]}>
        {quote}
        <Text style={styles.systemText}>
          {message.content} · {formatTime(message.createdAt!, me)}
        </Text>
        {message.isPinned ? <Text style={styles.pinned}>📌 Pinned</Text> : null}
      </Pressable>
    );
  }

  const author = message.author?.displayName ?? "Unknown";
  return (
    <Pressable
      onLongPress={() => onLongPress(message)}
      delayLongPress={300}
      style={[styles.row, compact && { paddingTop: 2 }, mentionsMe && styles.mentioned, highlighted && styles.highlighted]}
    >
      <View style={{ width: 36 }}>{!compact && <Avatar name={author} />}</View>
      <View style={{ flex: 1 }}>
        {!compact && (
          <Text style={styles.header}>
            <Text style={styles.author}>{author}</Text>
            <Text style={styles.time}>  {formatTime(message.createdAt!, me)}</Text>
            {message.isPinned ? <Text style={styles.pinned}>  📌 Pinned</Text> : null}
          </Text>
        )}
        {quote}
        {message.isDeleted ? (
          <Text style={styles.deleted}>Message deleted</Text>
        ) : (
          <Text style={styles.content}>
            <MessageText message={message} me={me} />
            {message.editedAt ? <Text style={styles.time}> (edited)</Text> : null}
          </Text>
        )}
        {!message.isDeleted && (message.reactions ?? []).length > 0 && (
          <View style={styles.reactions}>
            {(message.reactions ?? []).map((reaction) => (
              <ReactionChip
                key={reaction.emoji}
                messageId={message.id!}
                reaction={reaction}
                onToggle={() => onToggleReaction(message, reaction.emoji!, !!reaction.reactedByMe)}
              />
            ))}
          </View>
        )}
      </View>
    </Pressable>
  );
}

export default memo(MessageItem);

export const styles = StyleSheet.create({
  row: { flexDirection: "row", gap: 10, paddingHorizontal: 12, paddingTop: 10, paddingBottom: 2, borderLeftWidth: 3, borderLeftColor: "transparent" },
  header: { marginBottom: 2 },
  author: { fontWeight: "700", color: colors.text, fontSize: 15 },
  time: { color: colors.muted, fontSize: 12 },
  pinned: { color: colors.warning, fontSize: 12 },
  content: { fontSize: 15, color: colors.text, lineHeight: 21 },
  deleted: { fontSize: 15, color: colors.muted, fontStyle: "italic" },
  system: { paddingHorizontal: 12, paddingVertical: 6, alignItems: "center" },
  systemText: { color: colors.muted, fontSize: 13, textAlign: "center" },
  highlighted: { backgroundColor: colors.highlight },
  mentioned: { borderLeftColor: colors.warning, backgroundColor: "#fffbeb" },
  mention: { backgroundColor: colors.accentSoft, color: colors.accent, fontWeight: "600" },
  mentionMe: { backgroundColor: colors.mentionMe, color: colors.text },
  quote: { borderLeftWidth: 3, borderLeftColor: colors.lineStrong, paddingLeft: 8, marginVertical: 3 },
  quoteText: { color: colors.muted, fontSize: 13 },
  reactions: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 4 },
  chip: { borderWidth: 1, borderColor: colors.line, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, backgroundColor: colors.surface },
  chipMine: { borderColor: colors.accent, backgroundColor: colors.accentSoft },
});
