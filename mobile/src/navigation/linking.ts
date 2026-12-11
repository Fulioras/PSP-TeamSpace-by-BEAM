import type { LinkingOptions } from "@react-navigation/native";
import * as Linking from "expo-linking";
import type { RootStackParamList } from "./types";

/** teamspace://verify-email?token=... opens the confirmation screen (spec 2.1). */
export const linking: LinkingOptions<RootStackParamList> = {
  prefixes: [Linking.createURL("/"), "teamspace://"],
  config: {
    screens: {
      VerifyEmail: "verify-email",
      Login: "login",
    },
  },
};
