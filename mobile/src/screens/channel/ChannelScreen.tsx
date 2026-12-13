import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Alert, AppState, FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { api, errorMessage, unwrap, type Message } from "../../api/client";
import { useMe } from "../../auth/AuthProvider";
import MessageItem from "../../components/MessageItem";
import { Button, Caption, colors, ErrorText, Hint, Sheet, SheetAction } from "../../components/ui";
import { keys, useChannels, useMessages, usePins, useUnread } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import { dayOf, formatDateTime, formatDay } from "../../lib/format";
import type { ScreenProps } from "../../navigation/types";
import { applyMessageChange, patchMessage, updateMessages } from "../../realtime/messages";
import { useTyping } from "../../realtime/typing";
import { channelLabel } from "../team/ChannelsTab";
import Composer from "./Composer";

const HIGHLIGHT_MS = 2000;
const QUICK_EMOJI = ["👍", "❤️", "😂", "🎉", "😮", "👀"];
const GROUP_MS = 5 * 60_000;

/** Whether a message continues the previous one's block, so the author is not repeated. */
function continues(previous: Message | undefined, message: Message): boolean {
  return (
    !!previous &&
    previous.type !== "SYSTEM" &&
    message.type !== "SYSTEM" &&
    message.author?.id !== undefined &&
    previous.author?.id === message.author.id &&
    !message.parent &&
    !message.isPinned &&
    Date.parse(message.createdAt!) - Date.parse(previous.createdAt!) < GROUP_MS
  );
}

type Row = { message: Message; day: string | null; unreadDivider: boolean; compact: boolean };

export default function ChannelScreen({ navigation, route }: ScreenProps<"Channel">) {
  const { teamId, channelId, around: aroundParam } = route.params;
  const me = useMe();
  const client = useQueryClient();
  const { data: channels = [] } = useChannels(teamId);
  const channel = channels.find((c) => c.id === channelId);
  const unread = useUnread(teamId);
  const unreadLoaded = unread.isFetched && !unread.isFetching;

  // Spec 2.12: opening a channel with unread messages shows a NEW divider above the first unread one.
  const [divider, setDivider] = useState<number | null | undefined>(undefined);
  useEffect(() => {
    if (!unreadLoaded || divider !== undefined) return;
    const state = unread.data?.find((u) => u.channelId === channelId);
    setDivider(state?.unreadCount ? (state.firstUnreadMessageId ?? null) : null);
  }, [unreadLoaded, unread.data, channelId, divider]);

  const around = aroundParam ?? divider ?? undefined;
  const messages = useMessages(channelId, divider === undefined && !aroundParam ? undefined : around);
  const items = useMemo(() => messages.data?.pages.flatMap((page) => page.items) ?? [], [messages.data]);
  const typing = useTyping(channelId);
  const { isManager } = useTeamAccess(teamId);
  const { data: pins } = usePins(channelId);
  const [highlight, setHighlight] = useState<number | null>(null);
  const [replyTo, setReplyTo] = useState<Message | null>(null);
  const [editing, setEditing] = useState<Message | null>(null);
  const [actionsFor, setActionsFor] = useState<Message | null>(null);
  const [showPins, setShowPins] = useState(false);
  const list = useRef<FlatList<Row>>(null);
  // Scroll to the message the channel was opened around (notification, search, quote, NEW divider).
  const scrolledTo = useRef<number | null>(null);
  const lastRead = useRef(0);

  useLayoutEffect(() => {
    navigation.setOptions({
      title: channel ? channelLabel(channel) : "Channel",
      headerRight: () => (
        <View style={{ flexDirection: "row", gap: 14 }}>
          <Pressable onPress={() => setShowPins(true)} hitSlop={8} accessibilityLabel={`Pinned (${pins?.pinnedCount ?? 0})`}>
            <Text style={{ fontSize: 16 }}>📌 {pins?.pinnedCount ?? 0}</Text>
          </Pressable>
          <Pressable onPress={() => navigation.navigate("ChannelInfo", { teamId, channelId })} hitSlop={8} accessibilityLabel="Channel details">
            <Text style={{ fontSize: 18 }}>ⓘ</Text>
          </Pressable>
        </View>
      ),
    });
  }, [navigation, channel, pins?.pinnedCount, teamId, channelId]);

  // Spec 2.9: tapping a quote opens the timeline around the original and highlights it.
  const openOriginal = useCallback(
    (messageId: number) => {
      setShowPins(false);
      scrolledTo.current = null;
      navigation.setParams({ around: messageId });
    },
    [navigation],
  );

  const toggleReaction = useCallback(
    (message: Message, emoji: string, mine: boolean) => {
      const messageId = message.id!;
      // Spec 2.10: POST when reactedByMe is false, DELETE when true; the server never toggles.
      const request = mine
        ? unwrap(api.DELETE("/messages/{messageId}/reactions/{emoji}", { params: { path: { messageId, emoji } } }))
        : unwrap(api.POST("/messages/{messageId}/reactions", { params: { path: { messageId } }, body: { emoji } }));
      request
        .then((result) => updateMessages(client, channelId, (pages) => patchMessage(pages, messageId, (m) => ({ ...m, reactions: result.reactions ?? [] }))))
        .catch((error) => Alert.alert("Reaction failed", errorMessage(error)));
    },
    [client, channelId],
  );

  const remove = (message: Message) => {
    Alert.alert("Delete message?", "Everyone in the channel will see \"Message deleted\".", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: () =>
          unwrap(api.DELETE("/messages/{messageId}", { params: { path: { messageId: message.id! } } }))
            .then((deleted) => updateMessages(client, channelId, (pages) => applyMessageChange(pages, deleted)))
            .catch((error) => Alert.alert("Delete failed", errorMessage(error))),
      },
    ]);
  };

  const togglePin = (message: Message) => {
    const messageId = message.id!;
    const request = message.isPinned
      ? unwrap(api.DELETE("/channels/{channelId}/pins/{messageId}", { params: { path: { channelId, messageId } } }))
      : unwrap(api.POST("/channels/{channelId}/pins", { params: { path: { channelId } }, body: { messageId } }));
    request
      .then(() => {
        updateMessages(client, channelId, (pages) => patchMessage(pages, messageId, (m) => ({ ...m, isPinned: !message.isPinned })));
        client.invalidateQueries({ queryKey: keys.pins(channelId) });
      })
      .catch((error) => Alert.alert("Pin failed", errorMessage(error)));
  };

  const act = (run: () => void) => {
    setActionsFor(null);
    run();
  };

  useEffect(() => {
    if (!aroundParam) return;
    setHighlight(aroundParam);
    const timer = setTimeout(() => setHighlight(null), HIGHLIGHT_MS);
    return () => clearTimeout(timer);
  }, [aroundParam]);

  // Newest first: the list is inverted, so the newest message sits next to the composer.
  const rows = useMemo<Row[]>(() => {
    const result = items.map((message, index) => {
      const previous = items[index - 1];
      const day = dayOf(new Date(message.createdAt!), me);
      const newDay = !previous || dayOf(new Date(previous.createdAt!), me) !== day;
      const unreadDivider = message.id === divider;
      return { message, day: newDay ? day : null, unreadDivider, compact: !newDay && !unreadDivider && continues(previous, message) };
    });
    return result.reverse();
  }, [items, divider, me]);


  useEffect(() => {
    if (!around || scrolledTo.current === around) return;
    const index = rows.findIndex((row) => row.message.id === around);
    if (index < 0) return;
    scrolledTo.current = around;
    setTimeout(() => list.current?.scrollToIndex({ index, viewPosition: 0.5, animated: false }), 50);
  }, [around, rows]);

  const newest = items[items.length - 1];
  const markRead = useCallback(
    (message: Message | undefined) => {
      if (!message || messages.hasNextPage || AppState.currentState !== "active" || lastRead.current >= message.id!) return;
      lastRead.current = message.id!;
      api
        .PATCH("/channels/{channelId}/read-state", { params: { path: { channelId } }, body: { lastReadMessageId: message.id! } })
        .then(() => client.invalidateQueries({ queryKey: keys.unread(teamId) }));
    },
    [channelId, client, messages.hasNextPage, teamId],
  );

  // Spec 2.12: mark as read when the newest message is visible and the app is in the foreground.
  const newestVisible = useRef(false);
  const onViewableItemsChanged = useRef(({ viewableItems }: { viewableItems: { index?: number | null }[] }) => {
    newestVisible.current = viewableItems.some((token) => token.index === 0);
  }).current;
  useEffect(() => {
    if (newestVisible.current) markRead(newest);
  });
  useEffect(() => {
    const subscription = AppState.addEventListener("change", (state) => {
      if (state === "active" && newestVisible.current) markRead(newest);
    });
    return () => subscription.remove();
  }, [markRead, newest]);

  const renderItem = useCallback(
    ({ item }: { item: Row }) => (
      <View>
        {item.day && (
          <View style={styles.separator}>
            <View style={styles.line} />
            <Text style={styles.separatorText}>{formatDay(item.day, me)}</Text>
            <View style={styles.line} />
          </View>
        )}
        {item.unreadDivider && (
          <View style={styles.separator}>
            <View style={[styles.line, { backgroundColor: colors.danger }]} />
            <Text style={[styles.separatorText, { color: colors.danger }]}>NEW</Text>
            <View style={[styles.line, { backgroundColor: colors.danger }]} />
          </View>
        )}
        <MessageItem
          message={item.message}
          me={me}
          highlighted={highlight === item.message.id}
          compact={item.compact}
          onLongPress={setActionsFor}
          onToggleReaction={toggleReaction}
          onOpenOriginal={openOriginal}
        />
      </View>
    ),
    [highlight, me, toggleReaction, openOriginal],
  );

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.surface }} edges={["bottom"]}>
      {messages.error ? (
        <ErrorText error={messages.error} />
      ) : (
        <FlatList
          ref={list}
          inverted
          data={rows}
          keyExtractor={(row) => String(row.message.id)}
          renderItem={renderItem}
          onViewableItemsChanged={onViewableItemsChanged}
          viewabilityConfig={{ itemVisiblePercentThreshold: 50 }}
          onEndReached={() => messages.hasPreviousPage && !messages.isFetchingPreviousPage && void messages.fetchPreviousPage()}
          onEndReachedThreshold={0.3}
          onScrollToIndexFailed={({ index }) => setTimeout(() => list.current?.scrollToIndex({ index, viewPosition: 0.5 }), 200)}
          ListHeaderComponent={
            messages.hasNextPage ? (
              <View style={{ padding: 8 }}>
                <Button title="Load newer messages" variant="ghost" small onPress={() => void messages.fetchNextPage()} loading={messages.isFetchingNextPage} />
                <Button title="Jump to latest" variant="ghost" small onPress={() => navigation.setParams({ around: undefined })} />
              </View>
            ) : undefined
          }
          ListFooterComponent={messages.isFetchingPreviousPage || messages.isLoading ? <Hint /> : undefined}
          ListEmptyComponent={messages.isSuccess ? <Hint>No messages yet. Say hello.</Hint> : undefined}
          contentContainerStyle={rows.length === 0 ? { flexGrow: 1, justifyContent: "center" } : { paddingVertical: 8 }}
          keyboardShouldPersistTaps="handled"
        />
      )}
      <Text style={styles.typing} numberOfLines={1}>
        {typing.length > 0 ? `${typing.map((t) => t.displayName).join(", ")} ${typing.length > 1 ? "are" : "is"} typing…` : " "}
      </Text>
      <Composer
        channelId={channelId}
        placeholder={channel ? `Message ${channelLabel(channel)}` : "Message"}
        replyTo={replyTo}
        onCancelReply={() => setReplyTo(null)}
        editing={editing}
        onDoneEditing={() => setEditing(null)}
      />
      <MessageActions
        message={actionsFor}
        mine={actionsFor?.author?.id === me.id}
        isManager={isManager}
        onClose={() => setActionsFor(null)}
        onReact={(emoji) => actionsFor && act(() => toggleReaction(actionsFor, emoji, !!actionsFor.reactions?.find((r) => r.emoji === emoji)?.reactedByMe))}
        onReply={() => actionsFor && act(() => { setEditing(null); setReplyTo(actionsFor); })}
        onEdit={() => actionsFor && act(() => { setReplyTo(null); setEditing(actionsFor); })}
        onDelete={() => actionsFor && act(() => remove(actionsFor))}
        onPin={() => actionsFor && act(() => togglePin(actionsFor))}
      />
      <Sheet visible={showPins} title={`Pinned (${pins?.pinnedCount ?? 0})`} onClose={() => setShowPins(false)}>
        {pins && !pins.items?.length ? <Hint>No pinned messages.</Hint> : null}
        {(pins?.items ?? []).map((pin) => (
          <Pressable key={pin.message?.id} style={styles.pin} onPress={() => openOriginal(pin.message!.id!)}>
            <Text style={{ fontWeight: "700" }}>{pin.message?.author?.displayName ?? "System"}</Text>
            <Text numberOfLines={3}>{pin.message?.preview}</Text>
            <Caption>
              Pinned by {pin.pinnedBy?.displayName} · {formatDateTime(pin.pinnedAt!, me)}
            </Caption>
          </Pressable>
        ))}
      </Sheet>
    </SafeAreaView>
  );
}

type ActionsProps = {
  message: Message | null;
  mine: boolean;
  isManager: boolean;
  onClose: () => void;
  onReact: (emoji: string) => void;
  onReply: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onPin: () => void;
};

/** Long-press menu of a message (spec 2.6.2: the mobile app uses press and hold instead of hover). */
function MessageActions({ message, mine, isManager, onClose, onReact, onReply, onEdit, onDelete, onPin }: ActionsProps) {
  const live = !!message && !message.isDeleted;
  const user = message?.type === "USER";
  return (
    <Sheet visible={!!message} onClose={onClose}>
      {live && (
        <View style={styles.emojiRow}>
          {QUICK_EMOJI.map((emoji) => (
            <Pressable key={emoji} onPress={() => onReact(emoji)} style={styles.emoji} accessibilityLabel={`React with ${emoji}`}>
              <Text style={{ fontSize: 26 }}>{emoji}</Text>
            </Pressable>
          ))}
        </View>
      )}
      {live && <SheetAction label="Reply" onPress={onReply} />}
      {live && user && mine && (message.editCount ?? 0) < 5 && <SheetAction label="Edit" onPress={onEdit} />}
      {live && isManager && <SheetAction label={message.isPinned ? "Unpin" : "Pin"} onPress={onPin} />}
      {live && user && (mine || isManager) && <SheetAction label="Delete" danger onPress={onDelete} />}
      {!live && <Hint>This message was deleted.</Hint>}
    </Sheet>
  );
}

const styles = StyleSheet.create({
  emojiRow: { flexDirection: "row", justifyContent: "space-between", marginBottom: 8 },
  emoji: { padding: 6 },
  pin: { paddingVertical: 10, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line, gap: 2 },
  separator: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 12, marginVertical: 8 },
  line: { flex: 1, height: StyleSheet.hairlineWidth, backgroundColor: colors.lineStrong },
  separatorText: { fontSize: 12, fontWeight: "600", color: colors.muted },
  typing: { fontSize: 12, color: colors.muted, paddingHorizontal: 14, paddingVertical: 2 },
});
