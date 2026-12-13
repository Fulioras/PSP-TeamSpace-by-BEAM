import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { FlatList, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { api, unwrap } from "../api/client";
import { useMe } from "../auth/AuthProvider";
import { Caption, Card, colors, ErrorText, Hint, Screen, styles as ui } from "../components/ui";
import { useChannels } from "../hooks/queries";
import { formatDateTime } from "../lib/format";
import type { ScreenProps } from "../navigation/types";

/** Spec 2.12 Search: 2-100 characters, case-insensitive, in the team or one channel; newest first. */
export default function SearchScreen({ navigation, route }: ScreenProps<"Search">) {
  const { teamId } = route.params;
  const me = useMe();
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState<string>("all");
  const { data: channels = [] } = useChannels(teamId);
  const channelId = scope === "all" ? undefined : Number(scope);
  const results = useQuery({
    queryKey: ["search", teamId, query, channelId],
    enabled: query.length >= 2,
    queryFn: () => unwrap(api.GET("/teams/{teamId}/messages/search", { params: { path: { teamId }, query: { q: query, channelId, limit: 30 } } })),
  });

  const submit = () => setQuery(text.trim().slice(0, 100));

  return (
    <Screen style={{ paddingBottom: 0 }}>
      <TextInput
        style={[ui.input, { marginBottom: 10 }]}
        placeholder="Search messages"
        placeholderTextColor={colors.muted}
        value={text}
        onChangeText={setText}
        onSubmitEditing={submit}
        returnKeyType="search"
        autoFocus
        maxLength={100}
      />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0, marginBottom: 10 }} contentContainerStyle={{ gap: 6 }}>
        {[{ value: "all", label: "All channels" }, ...channels.map((c) => ({ value: String(c.id), label: `#${c.name}` }))].map((option) => (
          <Pressable
            key={option.value}
            onPress={() => setScope(option.value)}
            style={{
              borderRadius: 999,
              borderWidth: 1,
              paddingHorizontal: 12,
              paddingVertical: 6,
              borderColor: scope === option.value ? colors.accent : colors.lineStrong,
              backgroundColor: scope === option.value ? colors.accentSoft : colors.surface,
            }}
          >
            <Text style={{ color: scope === option.value ? colors.accent : colors.text }}>{option.label}</Text>
          </Pressable>
        ))}
      </ScrollView>
      {query.length > 0 && query.length < 2 && <Hint>Type at least 2 characters.</Hint>}
      <FlatList
        data={results.data?.items ?? []}
        keyExtractor={(item) => String(item.messageId)}
        keyboardShouldPersistTaps="handled"
        ListEmptyComponent={results.isFetching ? <Hint /> : results.isSuccess ? <Hint>No messages found.</Hint> : undefined}
        renderItem={({ item }) => (
          <Card onPress={() => navigation.navigate("Channel", { teamId, channelId: item.channel!.id!, around: item.messageId })}>
            <Caption>
              #{item.channel?.name} · {item.author?.displayName} · {formatDateTime(item.createdAt!, me)}
            </Caption>
            <Highlight text={item.content ?? ""} ranges={item.highlights ?? []} />
          </Card>
        )}
      />
      <ErrorText error={results.error} />
    </Screen>
  );
}

function Highlight({ text, ranges }: { text: string; ranges: { start?: number; length?: number }[] }) {
  const parts = [];
  let cursor = 0;
  for (const [index, range] of [...ranges].sort((a, b) => (a.start ?? 0) - (b.start ?? 0)).entries()) {
    const start = range.start ?? 0;
    if (start < cursor) continue;
    parts.push(text.slice(cursor, start));
    parts.push(
      <Text key={index} style={{ backgroundColor: colors.mentionMe, fontWeight: "600" }}>
        {text.slice(start, start + (range.length ?? 0))}
      </Text>,
    );
    cursor = start + (range.length ?? 0);
  }
  parts.push(text.slice(cursor));
  return (
    <View style={{ marginTop: 4 }}>
      <Text numberOfLines={4}>{parts}</Text>
    </View>
  );
}
