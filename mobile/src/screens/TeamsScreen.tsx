import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useLayoutEffect, useState } from "react";
import { FlatList, RefreshControl, Text, View } from "react-native";
import { ApiError, api, unwrap } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { Avatar, Button, Caption, Card, ErrorText, Field, Hint, Notice, Row, Screen, Sheet } from "../components/ui";
import { keys, useTeams } from "../hooks/queries";
import type { ScreenProps } from "../navigation/types";

const ROLE_LABELS = { OWNER: "Owner", ADMIN: "Admin", MEMBER: "Member" } as const;

/** Spec 2.2: the code ignores case, spaces and hyphens, so "k7q2-m9xa" is accepted as K7Q2M9XA. */
function normalizeCode(code: string): string {
  return code.replace(/[\s-]/g, "").toUpperCase();
}

export default function TeamsScreen({ navigation, route }: ScreenProps<"Teams">) {
  const client = useQueryClient();
  const { user } = useAuth();
  const teams = useTeams();
  const [sheet, setSheet] = useState<"create" | "join" | null>(null);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");

  useLayoutEffect(() => {
    navigation.setOptions({
      headerRight: () => (
        <Row style={{ gap: 4 }}>
          <Button title="Calendar" variant="ghost" small onPress={() => navigation.navigate("Calendar")} />
          <Button title="Profile" variant="ghost" small onPress={() => navigation.navigate("Profile")} />
        </Row>
      ),
    });
  }, [navigation]);

  const close = () => {
    setSheet(null);
    setName("");
    setCode("");
    create.reset();
    join.reset();
  };

  const create = useMutation({
    mutationFn: () => unwrap(api.POST("/teams", { body: { name: name.trim() } })),
    onSuccess: (team) => {
      client.invalidateQueries({ queryKey: keys.teams });
      close();
      navigation.navigate("Team", { teamId: team.id! });
    },
  });

  const join = useMutation({
    mutationFn: () => unwrap(api.POST("/invites/join", { body: { code: normalizeCode(code) } })),
    onSuccess: (result) => {
      client.invalidateQueries({ queryKey: keys.teams });
      close();
      navigation.navigate("Team", { teamId: result.team!.id! });
    },
    onError: (error) => {
      // Spec 2.2.4: already a member, so the client simply opens the team.
      const teamId = error instanceof ApiError ? (error.body.teamId as number | undefined) : undefined;
      if (error instanceof ApiError && error.code === "ALREADY_MEMBER" && teamId) {
        close();
        navigation.navigate("Team", { teamId });
      }
    },
  });

  return (
    <Screen style={{ paddingBottom: 0 }}>
      {route.params?.notice ? <Notice>{route.params.notice}</Notice> : null}
      <FlatList
        data={teams.data ?? []}
        keyExtractor={(team) => String(team.id)}
        refreshControl={<RefreshControl refreshing={teams.isRefetching} onRefresh={() => void teams.refetch()} />}
        ListHeaderComponent={<Caption style={{ marginBottom: 8 }}>Signed in as {user?.displayName} (@{user?.tag})</Caption>}
        ListEmptyComponent={teams.isLoading ? <Hint /> : <Hint>You are not in any team yet. Create one or join with an invite code.</Hint>}
        renderItem={({ item }) => (
          <Card onPress={() => navigation.navigate("Team", { teamId: item.id! })}>
            <Row>
              <Avatar name={item.name ?? "?"} size={40} />
              <View style={{ flex: 1 }}>
                <Text style={{ fontSize: 16, fontWeight: "600" }}>{item.name}</Text>
                <Caption>
                  {ROLE_LABELS[item.myRole ?? "MEMBER"]} · {item.memberCount} {item.memberCount === 1 ? "member" : "members"}
                </Caption>
              </View>
            </Row>
          </Card>
        )}
      />
      <ErrorText error={teams.error} />
      <Row style={{ paddingVertical: 12 }}>
        <Button title="Create team" style={{ flex: 1 }} onPress={() => setSheet("create")} />
        <Button title="Join team" variant="secondary" style={{ flex: 1 }} onPress={() => setSheet("join")} />
      </Row>
      <Sheet visible={sheet === "create"} title="Create team" onClose={close}>
        <Field label="Team name" value={name} onChangeText={setName} maxLength={64} autoFocus />
        <Button title="Create" onPress={() => create.mutate()} loading={create.isPending} disabled={!name.trim()} />
        <ErrorText error={create.error} />
      </Sheet>
      <Sheet visible={sheet === "join"} title="Join team" onClose={close}>
        <Field label="Invite code" value={code} onChangeText={setCode} autoCapitalize="characters" autoCorrect={false} placeholder="K7Q2M9XA" maxLength={16} autoFocus />
        <Button title="Join" onPress={() => join.mutate()} loading={join.isPending} disabled={!normalizeCode(code)} />
        <ErrorText error={join.error} />
      </Sheet>
    </Screen>
  );
}
