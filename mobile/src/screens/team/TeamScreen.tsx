import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { useLayoutEffect } from "react";
import { Pressable, Text } from "react-native";
import { colors, ErrorText, Hint, Screen } from "../../components/ui";
import { useNotifications } from "../../hooks/queries";
import { useTeamAccess } from "../../hooks/team";
import type { ScreenProps } from "../../navigation/types";
import ChannelsTab from "./ChannelsTab";
import InboxTab from "./InboxTab";
import PeopleTab from "./PeopleTab";
import TasksTab from "./TasksTab";

export type TeamTabParamList = { Channels: undefined; Tasks: undefined; Inbox: undefined; People: undefined };

const Tab = createBottomTabNavigator<TeamTabParamList>();

function TabIcon({ symbol, color }: { symbol: string; color: string }) {
  return <Text style={{ fontSize: 18, color }}>{symbol}</Text>;
}

export default function TeamScreen({ navigation, route }: ScreenProps<"Team">) {
  const { teamId } = route.params;
  const { team, error, isLoading } = useTeamAccess(teamId);
  const { data: notifications } = useNotifications(teamId);
  const unread = notifications?.unreadCount ?? 0;

  useLayoutEffect(() => {
    navigation.setOptions({
      title: team?.name ?? "Team",
      headerRight: () => (
        <Pressable onPress={() => navigation.navigate("Search", { teamId })} hitSlop={8} accessibilityLabel="Search messages">
          <Text style={{ fontSize: 18 }}>🔍</Text>
        </Pressable>
      ),
    });
  }, [navigation, team?.name, teamId]);

  if (!team) {
    return <Screen>{isLoading ? <Hint /> : <ErrorText error={error} />}</Screen>;
  }

  return (
    <Tab.Navigator screenOptions={{ headerShown: false, tabBarActiveTintColor: colors.accent }}>
      <Tab.Screen name="Channels" options={{ tabBarIcon: ({ color }) => <TabIcon symbol="#" color={color} /> }}>
        {() => <ChannelsTab teamId={teamId} />}
      </Tab.Screen>
      <Tab.Screen name="Tasks" options={{ title: "Tasks", tabBarIcon: ({ color }) => <TabIcon symbol="✓" color={color} /> }}>
        {() => <TasksTab teamId={teamId} />}
      </Tab.Screen>
      <Tab.Screen
        name="Inbox"
        options={{
          title: "Notifications",
          tabBarIcon: ({ color }) => <TabIcon symbol="🔔" color={color} />,
          // Spec 2.11: the bell shows unread notifications of the team, 9+ above 9.
          tabBarBadge: unread ? (unread > 9 ? "9+" : unread) : undefined,
        }}
      >
        {() => <InboxTab teamId={teamId} />}
      </Tab.Screen>
      <Tab.Screen name="People" options={{ tabBarIcon: ({ color }) => <TabIcon symbol="☺" color={color} /> }}>
        {() => <PeopleTab teamId={teamId} />}
      </Tab.Screen>
    </Tab.Navigator>
  );
}
