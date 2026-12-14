import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { useAuth } from "../auth/AuthProvider";
import { Hint, Screen } from "../components/ui";
import CheckEmailScreen from "../screens/auth/CheckEmailScreen";
import LoginScreen from "../screens/auth/LoginScreen";
import RegisterScreen from "../screens/auth/RegisterScreen";
import VerifyEmailScreen from "../screens/auth/VerifyEmailScreen";
import ChannelInfoScreen from "../screens/channel/ChannelInfoScreen";
import ChannelScreen from "../screens/channel/ChannelScreen";
import CreateChannelScreen from "../screens/channel/CreateChannelScreen";
import CalendarScreen from "../screens/CalendarScreen";
import ProfileScreen from "../screens/ProfileScreen";
import SearchScreen from "../screens/SearchScreen";
import TaskFormScreen from "../screens/task/TaskFormScreen";
import TaskScreen from "../screens/task/TaskScreen";
import TeamScreen from "../screens/team/TeamScreen";
import TeamsScreen from "../screens/TeamsScreen";
import { usePushNotifications } from "../push/push";
import { useRealtime } from "../realtime/useRealtime";
import type { RootStackParamList } from "./types";

const Stack = createNativeStackNavigator<RootStackParamList>();

export default function RootNavigator() {
  const { user, ready } = useAuth();
  if (!ready) {
    return (
      <Screen>
        <Hint />
      </Screen>
    );
  }
  if (!user) {
    return (
      <Stack.Navigator>
        <Stack.Screen name="Login" component={LoginScreen} options={{ headerShown: false }} />
        <Stack.Screen name="Register" component={RegisterScreen} options={{ title: "Sign up" }} />
        <Stack.Screen name="CheckEmail" component={CheckEmailScreen} options={{ title: "Confirm email" }} />
        <Stack.Screen name="VerifyEmail" component={VerifyEmailScreen} options={{ title: "Confirm email" }} />
      </Stack.Navigator>
    );
  }
  return <SignedIn />;
}

function SignedIn() {
  useRealtime();
  usePushNotifications();
  return (
    <Stack.Navigator>
      <Stack.Screen name="Teams" component={TeamsScreen} options={{ title: "Your teams" }} />
      <Stack.Screen name="Team" component={TeamScreen} />
      <Stack.Screen name="Channel" component={ChannelScreen} />
      <Stack.Screen name="ChannelInfo" component={ChannelInfoScreen} options={{ title: "Channel details" }} />
      <Stack.Screen name="CreateChannel" component={CreateChannelScreen} options={{ title: "New channel", presentation: "modal" }} />
      <Stack.Screen name="Search" component={SearchScreen} options={{ title: "Search" }} />
      <Stack.Screen name="Task" component={TaskScreen} options={{ title: "Task" }} />
      <Stack.Screen
        name="TaskForm"
        component={TaskFormScreen}
        options={({ route }) => ({ title: route.params.taskId ? "Edit task" : "New task", presentation: "modal" })}
      />
      <Stack.Screen name="Calendar" component={CalendarScreen} options={{ title: "My calendar" }} />
      <Stack.Screen name="Profile" component={ProfileScreen} options={{ title: "Profile" }} />
    </Stack.Navigator>
  );
}
