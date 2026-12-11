import type { NativeStackScreenProps } from "@react-navigation/native-stack";

export type RootStackParamList = {
  Login: { notice?: string } | undefined;
  Register: undefined;
  CheckEmail: { email: string };
  VerifyEmail: { token: string };
  Teams: { notice?: string } | undefined;
  Team: { teamId: number };
  Channel: { teamId: number; channelId: number; around?: number };
  ChannelInfo: { teamId: number; channelId: number };
  CreateChannel: { teamId: number };
  Task: { teamId: number; taskId: number };
  TaskForm: { teamId: number; taskId?: number };
  Search: { teamId: number };
  Calendar: undefined;
  Profile: undefined;
};

export type ScreenProps<T extends keyof RootStackParamList> = NativeStackScreenProps<RootStackParamList, T>;
