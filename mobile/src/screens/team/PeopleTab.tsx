import { FlatList, RefreshControl, Text, View } from "react-native";
import { useAuth } from "../../auth/AuthProvider";
import { Avatar, Caption, Card, ErrorText, Hint, Notice, Row, Screen } from "../../components/ui";
import { useMembers, usePresence } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import { AVAILABILITY_LABELS } from "../../lib/format";

const ROLE_LABELS = { OWNER: "Owner", ADMIN: "Admin", MEMBER: "Member" } as const;

export default function PeopleTab({ teamId }: { teamId: number }) {
  const me = useAuth().user;
  const { isManager } = useTeamAccess(teamId);
  const members = useMembers(teamId);
  const presence = usePresence(teamId);
  const online = new Map((presence.data ?? []).map((p) => [p.id, p]));
  const sorted = [...(members.data ?? [])].sort((a, b) => Number(online.has(b.id)) - Number(online.has(a.id)));

  return (
    <Screen style={{ paddingBottom: 0 }}>
      {isManager && <Notice>Roles, invites and other team settings are managed in the web app.</Notice>}
      <FlatList
        data={sorted}
        keyExtractor={(member) => String(member.id)}
        refreshControl={<RefreshControl refreshing={members.isRefetching} onRefresh={() => { void members.refetch(); void presence.refetch(); }} />}
        ListEmptyComponent={members.isLoading ? <Hint /> : undefined}
        renderItem={({ item }) => {
          const status = online.get(item.id);
          const availability = status?.availability ?? (item.id === me?.id ? me?.availability : null);
          return (
            <Card>
              <Row>
                <Avatar name={item.displayName ?? item.tag ?? "?"} online={!!status} />
                <View style={{ flex: 1 }}>
                  <Text style={{ fontSize: 16, fontWeight: "600" }}>
                    {item.displayName}
                    {item.id === me?.id ? " (you)" : ""}
                  </Text>
                  <Caption>
                    @{item.tag} · {ROLE_LABELS[item.role ?? "MEMBER"]}
                    {status ? " · Online" : " · Offline"}
                    {availability ? ` · ${AVAILABILITY_LABELS[availability]}` : ""}
                  </Caption>
                </View>
              </Row>
            </Card>
          );
        }}
      />
      <ErrorText error={members.error} />
    </Screen>
  );
}
