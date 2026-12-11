import { useLayoutEffect } from "react";
import { FlatList, Text } from "react-native";
import { Caption, Card, ErrorText, Hint, Screen } from "../../components/ui";
import { useChannels, useTeam } from "../../hooks/queries";
import type { ScreenProps } from "../../navigation/types";

export default function TeamScreen({ navigation, route }: ScreenProps<"Team">) {
  const { teamId } = route.params;
  const team = useTeam(teamId);
  const channels = useChannels(teamId);

  useLayoutEffect(() => {
    navigation.setOptions({ title: team.data?.name ?? "Team" });
  }, [navigation, team.data?.name]);

  return (
    <Screen>
      <FlatList
        data={channels.data ?? []}
        keyExtractor={(channel) => String(channel.id)}
        ListEmptyComponent={channels.isLoading ? <Hint /> : <Hint>No channels.</Hint>}
        renderItem={({ item }) => (
          <Card>
            <Text style={{ fontSize: 16 }}>
              {item.type === "PRIVATE" ? "🔒 " : "# "}
              {item.name}
            </Text>
            {item.isDefault ? <Caption>Default channel</Caption> : null}
          </Card>
        )}
      />
      <ErrorText error={channels.error ?? team.error} />
    </Screen>
  );
}
