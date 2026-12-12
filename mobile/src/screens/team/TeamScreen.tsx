import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { useLayoutEffect } from "react";
import { Text } from "react-native";
import { colors, ErrorText, Hint, Screen } from "../../components/ui";
import { useTeamAccess } from "../../hooks/team";
import type { ScreenProps } from "../../navigation/types";
import ChannelsTab from "./ChannelsTab";
import PeopleTab from "./PeopleTab";

export type TeamTabParamList = { Channels: undefined; People: undefined };

const Tab = createBottomTabNavigator<TeamTabParamList>();

function TabIcon({ symbol, color }: { symbol: string; color: string }) {
  return <Text style={{ fontSize: 18, color }}>{symbol}</Text>;
}

export default function TeamScreen({ navigation, route }: ScreenProps<"Team">) {
  const { teamId } = route.params;
  const { team, error, isLoading } = useTeamAccess(teamId);

  useLayoutEffect(() => {
    navigation.setOptions({ title: team?.name ?? "Team" });
  }, [navigation, team?.name]);

  if (!team) {
    return <Screen>{isLoading ? <Hint /> : <ErrorText error={error} />}</Screen>;
  }

  return (
    <Tab.Navigator screenOptions={{ headerShown: false, tabBarActiveTintColor: colors.accent }}>
      <Tab.Screen name="Channels" options={{ tabBarIcon: ({ color }) => <TabIcon symbol="#" color={color} /> }}>
        {() => <ChannelsTab teamId={teamId} />}
      </Tab.Screen>
      <Tab.Screen name="People" options={{ tabBarIcon: ({ color }) => <TabIcon symbol="☺" color={color} /> }}>
        {() => <PeopleTab teamId={teamId} />}
      </Tab.Screen>
    </Tab.Navigator>
  );
}
