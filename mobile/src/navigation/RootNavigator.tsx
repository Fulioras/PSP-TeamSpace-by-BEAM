import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { useAuth } from "../auth/AuthProvider";
import { Hint, Screen } from "../components/ui";
import CheckEmailScreen from "../screens/auth/CheckEmailScreen";
import LoginScreen from "../screens/auth/LoginScreen";
import RegisterScreen from "../screens/auth/RegisterScreen";
import VerifyEmailScreen from "../screens/auth/VerifyEmailScreen";
import ChannelScreen from "../screens/channel/ChannelScreen";
import TeamScreen from "../screens/team/TeamScreen";
import TeamsScreen from "../screens/TeamsScreen";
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
  return (
    <Stack.Navigator>
      <Stack.Screen name="Teams" component={TeamsScreen} options={{ title: "Your teams" }} />
      <Stack.Screen name="Team" component={TeamScreen} />
      <Stack.Screen name="Channel" component={ChannelScreen} />
    </Stack.Navigator>
  );
}
