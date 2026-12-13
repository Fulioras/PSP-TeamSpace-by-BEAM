import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { FlatList, RefreshControl, Text, View } from "react-native";
import { Badge, Button, Caption, Card, ErrorText, Hint, Row, Screen } from "../../components/ui";
import { useChannels, useUnread } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import type { RootStackParamList } from "../../navigation/types";

export function channelLabel(channel: { name?: string; type?: string }) {
  return `${channel.type === "PRIVATE" ? "🔒" : "#"} ${channel.name ?? ""}`;
}

export default function ChannelsTab({ teamId }: { teamId: number }) {
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const channels = useChannels(teamId);
  const unread = useUnread(teamId);
  const { isManager } = useTeamAccess(teamId);
  const counts = new Map((unread.data ?? []).map((u) => [u.channelId, u.unreadCount ?? 0]));

  const refresh = () => {
    void channels.refetch();
    void unread.refetch();
  };

  return (
    <Screen style={{ paddingBottom: 0 }}>
      <FlatList
        data={channels.data ?? []}
        keyExtractor={(channel) => String(channel.id)}
        refreshControl={<RefreshControl refreshing={channels.isRefetching} onRefresh={refresh} />}
        ListEmptyComponent={channels.isLoading ? <Hint /> : <Hint>No channels.</Hint>}
        renderItem={({ item }) => {
          const count = counts.get(item.id) ?? 0;
          return (
            <Card onPress={() => navigation.navigate("Channel", { teamId, channelId: item.id! })}>
              <Row>
                <View style={{ flex: 1 }}>
                  <Text style={{ fontSize: 16, fontWeight: count ? "700" : "400" }}>{channelLabel(item)}</Text>
                  {item.isDefault ? <Caption>Team announcements and system messages</Caption> : null}
                </View>
                <Badge count={count} />
              </Row>
            </Card>
          );
        }}
      />
      <ErrorText error={channels.error} />
      {isManager && <Button title="New channel" variant="secondary" style={{ marginVertical: 10 }} onPress={() => navigation.navigate("CreateChannel", { teamId })} />}
    </Screen>
  );
}
