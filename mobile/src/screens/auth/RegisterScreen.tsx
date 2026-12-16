import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, unwrap } from "../../api/client";
import { Button, ErrorText, Field, Screen, Title } from "../../components/ui";
import type { ScreenProps } from "../../navigation/types";

const TAG_FORMAT = /^(?!\.)(?!.*\.\.)[a-z0-9_.]{3,32}(?<!\.)$/;

export default function RegisterScreen({ navigation }: ScreenProps<"Register">) {
  const [email, setEmail] = useState("");
  const [tag, setTag] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const normalized = tag.trim().toLowerCase();
  const validTag = TAG_FORMAT.test(normalized);
  const { data: availability } = useQuery({
    queryKey: ["tag-available", normalized],
    enabled: validTag,
    queryFn: () => unwrap(api.GET("/users/tag-available", { params: { query: { tag: normalized } } })),
  });
  const register = useMutation({
    mutationFn: () =>
      unwrap(api.POST("/auth/register", { body: { email: email.trim(), tag: normalized, displayName: displayName.trim() || undefined, password } })),
    onSuccess: () => navigation.replace("CheckEmail", { email: email.trim() }),
  });

  const tagHint = !tag
    ? "3-32 characters: a-z, 0-9, _ and . Used for @mentions; it cannot be changed later."
    : !validTag
      ? "Use 3-32 characters: a-z, 0-9, _ and . (no period at the start or end, no two in a row)"
      : availability?.available === false
        ? `@${normalized} is taken`
        : availability?.available
          ? `@${normalized} is free`
          : undefined;

  return (
    <Screen scroll>
      <Title>Create an account</Title>
      <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" autoComplete="email" maxLength={254} />
      <Field label="Tag" value={tag} onChangeText={setTag} autoCapitalize="none" autoCorrect={false} hint={tagHint} maxLength={32} />
      <Field label="Display name (optional)" value={displayName} onChangeText={setDisplayName} maxLength={32} hint="Shown next to your messages. Your tag is used when empty." />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry hint="8-128 characters" autoComplete="new-password" maxLength={128} />
      <Button
        title="Create account"
        onPress={() => register.mutate()}
        loading={register.isPending}
        disabled={!email || !validTag || availability?.available === false || password.length < 8}
      />
      <ErrorText error={register.error} />
      <Button title="I already have an account" variant="ghost" style={{ marginTop: 12 }} onPress={() => navigation.navigate("Login")} />
    </Screen>
  );
}
