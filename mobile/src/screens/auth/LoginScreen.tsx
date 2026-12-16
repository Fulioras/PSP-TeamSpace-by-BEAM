import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Text } from "react-native";
import { ApiError, api, unwrap } from "../../api/client";
import { useAuth } from "../../auth/AuthProvider";
import { Button, Caption, ErrorText, Field, Notice, Screen, Title } from "../../components/ui";
import type { ScreenProps } from "../../navigation/types";

export default function LoginScreen({ navigation, route }: ScreenProps<"Login">) {
  const { signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const login = useMutation({
    mutationFn: () => unwrap(api.POST("/auth/login", { body: { email, password } })),
    onSuccess: (result) => signIn(result),
  });
  const notVerified = login.error instanceof ApiError && login.error.code === "EMAIL_NOT_VERIFIED";

  return (
    <Screen scroll>
      <Title style={{ fontSize: 30, marginTop: 24 }}>TeamSpace</Title>
      <Caption style={{ marginBottom: 24 }}>Channels, tasks and your team in one place.</Caption>
      {route.params?.notice ? <Notice>{route.params.notice}</Notice> : null}
      <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email" keyboardType="email-address" textContentType="emailAddress" maxLength={254} />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" textContentType="password" maxLength={128} onSubmitEditing={() => login.mutate()} />
      <Button title="Log in" onPress={() => login.mutate()} loading={login.isPending} disabled={!email || !password} />
      {notVerified ? (
        <>
          <Text style={{ marginTop: 12 }}>Your email is not confirmed yet.</Text>
          <Button title="Resend email" variant="ghost" onPress={() => navigation.navigate("CheckEmail", { email })} />
        </>
      ) : (
        <ErrorText error={login.error} />
      )}
      <Button title="Create an account" variant="ghost" style={{ marginTop: 16 }} onPress={() => navigation.navigate("Register")} />
    </Screen>
  );
}
