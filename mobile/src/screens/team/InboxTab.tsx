import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FlatList, RefreshControl, Text, View } from "react-native";
import { api, unwrap, type NotificationItem } from "../../api/client";
import { useMe } from "../../auth/AuthProvider";
import { Button, Caption, Card, colors, ErrorText, Hint, Row, Screen } from "../../components/ui";
import { keys, useChannels, useNotifications } from "../../hooks/queries";
import { formatDateTime } from "../../lib/format";
import { describeNotification, notificationTarget } from "../../lib/notifications";
import type { RootStackParamList } from "../../navigation/types";

export default function InboxTab({ teamId }: { teamId: number }) {
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const me = useMe();
  const client = useQueryClient();
  const notifications = useNotifications(teamId);
  const { data: channels = [] } = useChannels(teamId);
  const names = new Map(channels.map((c) => [c.id, c.name]));
  const refresh = () => client.invalidateQueries({ queryKey: keys.notifications(teamId) });

  const readAll = useMutation({
    mutationFn: () => unwrap(api.POST("/teams/{teamId}/notifications/read-all", { params: { path: { teamId } } })),
    onSuccess: refresh,
  });

  const open = (item: NotificationItem) => {
    if (!item.isRead) {
      void api.PATCH("/notifications/{notificationId}", { params: { path: { notificationId: item.id! } }, body: { isRead: true } }).then(refresh);
    }
    const target = notificationTarget(teamId, item);
    if (target?.screen === "Channel") navigation.navigate("Channel", target.params);
    else if (target?.screen === "Task") navigation.navigate("Task", target.params);
  };

  const unread = notifications.data?.unreadCount ?? 0;
  return (
    <Screen style={{ paddingBottom: 0 }}>
      <Row style={{ justifyContent: "space-between", marginBottom: 8 }}>
        <Caption>{unread ? `${unread} unread` : "All caught up"}</Caption>
        {unread > 0 && <Button title="Mark all as read" variant="ghost" small onPress={() => readAll.mutate()} loading={readAll.isPending} />}
      </Row>
      <FlatList
        data={notifications.data?.items ?? []}
        keyExtractor={(item) => String(item.id)}
        refreshControl={<RefreshControl refreshing={notifications.isRefetching} onRefresh={() => void notifications.refetch()} />}
        ListEmptyComponent={notifications.isLoading ? <Hint /> : <Hint>No notifications yet. Mentions, replies and task updates show up here.</Hint>}
        renderItem={({ item }) => (
          <Card onPress={() => open(item)} style={!item.isRead && { borderColor: colors.accent, backgroundColor: "#f8fbff" }}>
            <Row style={{ alignItems: "flex-start" }}>
              {!item.isRead && <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: colors.accent, marginTop: 6 }} />}
              <View style={{ flex: 1 }}>
                <Text style={{ fontWeight: item.isRead ? "400" : "700" }}>{describeNotification(item, item.channelId ? names.get(item.channelId) : undefined)}</Text>
                <Text numberOfLines={2} style={{ color: colors.muted, marginTop: 2 }}>
                  {item.preview ?? "Message deleted"}
                </Text>
                <Caption>{formatDateTime(item.createdAt!, me)}</Caption>
              </View>
            </Row>
          </Card>
        )}
      />
      <ErrorText error={notifications.error ?? readAll.error} />
    </Screen>
  );
}
