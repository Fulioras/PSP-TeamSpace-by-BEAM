import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Alert, Text, View } from "react-native";
import { api, unwrap } from "../../api/client";
import { useMe } from "../../auth/AuthProvider";
import { Avatar, Button, Caption, Card, ErrorText, Field, Hint, Row, Screen, Sheet, SheetAction } from "../../components/ui";
import { keys, useMembers } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import type { ScreenProps } from "../../navigation/types";

export default function ChannelInfoScreen({ navigation, route }: ScreenProps<"ChannelInfo">) {
  const { teamId, channelId } = route.params;
  const me = useMe();
  const client = useQueryClient();
  const { isManager } = useTeamAccess(teamId);
  const channel = useQuery({
    queryKey: ["channel", channelId],
    queryFn: () => unwrap(api.GET("/channels/{channelId}", { params: { path: { channelId } } })),
  });
  const isPrivate = channel.data?.type === "PRIVATE";
  const members = useQuery({
    queryKey: keys.channelMembers(channelId),
    enabled: isPrivate,
    queryFn: () => unwrap(api.GET("/channels/{channelId}/members", { params: { path: { channelId }, query: { limit: 50 } } })).then((r) => r.items ?? []),
  });
  const { data: teamMembers = [] } = useMembers(teamId);
  const [name, setName] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  const refresh = () => {
    client.invalidateQueries({ queryKey: keys.channels(teamId) });
    client.invalidateQueries({ queryKey: ["channel", channelId] });
    client.invalidateQueries({ queryKey: keys.channelMembers(channelId) });
  };
  const rename = useMutation({
    mutationFn: (value: string) => unwrap(api.PATCH("/channels/{channelId}", { params: { path: { channelId } }, body: { name: value } })),
    onSuccess: () => {
      setName(null);
      refresh();
    },
  });
  const change = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onSuccess: refresh,
  });

  const leave = () =>
    Alert.alert("Leave channel?", "You will need to be added again to see it.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Leave",
        style: "destructive",
        onPress: () =>
          change.mutate(async () => {
            await unwrap(api.POST("/channels/{channelId}/leave", { params: { path: { channelId } } }));
            navigation.navigate("Team", { teamId });
          }),
      },
    ]);
  const remove = () =>
    Alert.alert("Delete channel?", "All its messages are deleted for everyone.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: () =>
          change.mutate(async () => {
            await unwrap(api.DELETE("/channels/{channelId}", { params: { path: { channelId } } }));
            navigation.navigate("Team", { teamId });
          }),
      },
    ]);

  if (!channel.data) return <Screen>{channel.isLoading ? <Hint /> : <ErrorText error={channel.error} />}</Screen>;
  const memberIds = new Set<number | undefined>((members.data ?? []).map((m) => m.id));
  const addable = teamMembers.filter((m) => !memberIds.has(m.id));
  const canChange = isManager && !channel.data.isDefault;

  return (
    <Screen scroll>
      <Card>
        <Text style={{ fontSize: 18, fontWeight: "700" }}>
          {isPrivate ? "🔒" : "#"} {channel.data.name}
        </Text>
        <Caption>{channel.data.isDefault ? "Default channel of the team" : isPrivate ? "Private channel" : "Public channel"}</Caption>
      </Card>
      {canChange && (
        <>
          {name === null ? (
            <Button title="Rename" variant="secondary" onPress={() => setName(channel.data.name ?? "")} />
          ) : (
            <View>
              <Field label="New name" value={name} onChangeText={setName} maxLength={50} autoFocus autoCapitalize="none" />
              <Row>
                <Button title="Save" style={{ flex: 1 }} onPress={() => rename.mutate(name.trim())} disabled={!name.trim()} loading={rename.isPending} />
                <Button title="Cancel" variant="secondary" style={{ flex: 1 }} onPress={() => setName(null)} />
              </Row>
              <ErrorText error={rename.error} />
            </View>
          )}
        </>
      )}
      {isPrivate && (
        <View style={{ marginTop: 16 }}>
          <Row style={{ justifyContent: "space-between", marginBottom: 8 }}>
            <Text style={{ fontSize: 16, fontWeight: "700" }}>Members</Text>
            {isManager && <Button title="Add" variant="ghost" small onPress={() => setAdding(true)} />}
          </Row>
          {(members.data ?? []).map((m) => (
            <Card key={m.id}>
              <Row>
                <Avatar name={m.displayName ?? "?"} size={30} />
                <Text style={{ flex: 1 }}>
                  {m.displayName} <Text style={{ color: "#6b7280" }}>@{m.tag}</Text>
                </Text>
                {isManager && m.id !== me.id && (
                  <Button
                    title="Remove"
                    variant="ghost"
                    small
                    onPress={() => change.mutate(() => unwrap(api.DELETE("/channels/{channelId}/members/{userId}", { params: { path: { channelId, userId: m.id! } } })))}
                  />
                )}
              </Row>
            </Card>
          ))}
        </View>
      )}
      <View style={{ marginTop: 16, gap: 8 }}>
        {isPrivate && memberIds.has(me.id) && <Button title="Leave channel" variant="secondary" onPress={leave} />}
        {canChange && <Button title="Delete channel" variant="danger" onPress={remove} />}
      </View>
      <ErrorText error={change.error} />
      <Sheet visible={adding} title="Add member" onClose={() => setAdding(false)}>
        {addable.length === 0 && <Hint>Everyone in the team is already a member.</Hint>}
        {addable.map((m) => (
          <SheetAction
            key={m.id}
            label={`${m.displayName} (@${m.tag})`}
            onPress={() => {
              setAdding(false);
              change.mutate(() => unwrap(api.POST("/channels/{channelId}/members", { params: { path: { channelId } }, body: { userId: m.id! } })));
            }}
          />
        ))}
      </Sheet>
    </Screen>
  );
}
