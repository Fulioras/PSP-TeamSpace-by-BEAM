import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { api, unwrap } from "../../api/client";
import { useMe } from "../../auth/AuthProvider";
import { Button, Caption, colors, ErrorText, Field, Row, Screen, Segmented } from "../../components/ui";
import { keys, useMembers } from "../../hooks/queries";
import type { ScreenProps } from "../../navigation/types";

/** Spec 2.5: Owner or Admin creates a public or private channel, optionally choosing private members. */
export default function CreateChannelScreen({ navigation, route }: ScreenProps<"CreateChannel">) {
  const { teamId } = route.params;
  const me = useMe();
  const client = useQueryClient();
  const { data: members = [] } = useMembers(teamId);
  const [name, setName] = useState("");
  const [type, setType] = useState<"PUBLIC" | "PRIVATE">("PUBLIC");
  const [memberIds, setMemberIds] = useState<number[]>([]);
  const create = useMutation({
    mutationFn: () =>
      unwrap(api.POST("/teams/{teamId}/channels", { params: { path: { teamId } }, body: { name: name.trim(), type, memberIds: type === "PRIVATE" ? memberIds : [] } })),
    onSuccess: (channel) => {
      client.invalidateQueries({ queryKey: keys.channels(teamId) });
      client.invalidateQueries({ queryKey: keys.unread(teamId) });
      navigation.replace("Channel", { teamId, channelId: channel.id! });
    },
  });
  const toggle = (id: number) => setMemberIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));

  return (
    <Screen scroll>
      <Field label="Channel name" value={name} onChangeText={setName} maxLength={50} autoFocus autoCapitalize="none" />
      <Segmented
        options={[
          { value: "PUBLIC", label: "Public" },
          { value: "PRIVATE", label: "Private" },
        ]}
        value={type}
        onChange={setType}
      />
      <Caption style={{ marginBottom: 12 }}>
        {type === "PUBLIC" ? "Everyone in the team can see and join the conversation." : "Only the members you add can see it. This cannot be changed later."}
      </Caption>
      {type === "PRIVATE" && (
        <View style={{ marginBottom: 12 }}>
          <Text style={{ fontWeight: "600", marginBottom: 6 }}>Members (optional, can be added later)</Text>
          {members
            .filter((m) => m.id !== me.id)
            .map((m) => {
              const on = memberIds.includes(m.id!);
              return (
                <Pressable key={m.id} onPress={() => toggle(m.id!)} style={{ paddingVertical: 8 }}>
                  <Row>
                    <Text style={{ fontSize: 18, color: on ? colors.accent : colors.muted }}>{on ? "☑" : "☐"}</Text>
                    <Text>
                      {m.displayName} <Text style={{ color: colors.muted }}>@{m.tag}</Text>
                    </Text>
                  </Row>
                </Pressable>
              );
            })}
        </View>
      )}
      <Button title="Create channel" onPress={() => create.mutate()} loading={create.isPending} disabled={!name.trim()} />
      <ErrorText error={create.error} />
    </Screen>
  );
}
