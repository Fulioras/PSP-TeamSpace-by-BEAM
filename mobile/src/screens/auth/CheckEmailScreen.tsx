import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Text } from "react-native";
import { api, unwrap } from "../../api/client";
import { Button, Caption, ErrorText, Field, Notice, Screen, Title } from "../../components/ui";
import type { ScreenProps } from "../../navigation/types";

/** Takes the token out of a pasted verification link, or accepts the bare token. */
export function tokenFrom(text: string): string {
  const match = /[?&]token=([^&\s]+)/.exec(text);
  return decodeURIComponent(match ? match[1] : text.trim());
}

export default function CheckEmailScreen({ navigation, route }: ScreenProps<"CheckEmail">) {
  const { email } = route.params;
  const [link, setLink] = useState("");
  const resend = useMutation({
    mutationFn: () => unwrap(api.POST("/auth/resend-verification", { body: { email } })),
  });

  return (
    <Screen scroll>
      <Title>Check your email</Title>
      <Text style={{ marginBottom: 12 }}>
        We sent a confirmation link to {email}. Open it on this phone to confirm your account and log in. The link is valid for 24 hours.
      </Text>
      {resend.isSuccess && <Notice>A new email is on its way. Older links no longer work.</Notice>}
      <Button title="Resend email" variant="secondary" onPress={() => resend.mutate()} loading={resend.isPending} />
      <ErrorText error={resend.error} />
      <Caption style={{ marginTop: 24, marginBottom: 8 }}>Opened the email on another device? Paste the link here.</Caption>
      <Field label="Confirmation link" value={link} onChangeText={setLink} autoCapitalize="none" autoCorrect={false} maxLength={1024} />
      <Button title="Confirm" onPress={() => navigation.navigate("VerifyEmail", { token: tokenFrom(link) })} disabled={!link.trim()} />
      <Button title="Back to log in" variant="ghost" style={{ marginTop: 12 }} onPress={() => navigation.navigate("Login")} />
    </Screen>
  );
}
