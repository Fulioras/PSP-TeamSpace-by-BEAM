import { useMutation } from "@tanstack/react-query";
import { useEffect } from "react";
import { ApiError, api, unwrap } from "../../api/client";
import { useAuth } from "../../auth/AuthProvider";
import { Button, ErrorText, Hint, Screen, Title } from "../../components/ui";
import type { ScreenProps } from "../../navigation/types";

/** Opened by the teamspace://verify-email?token=... link or a pasted link: confirms the email and logs in (spec 2.1). */
export default function VerifyEmailScreen({ navigation, route }: ScreenProps<"VerifyEmail">) {
  const { signIn } = useAuth();
  const { token } = route.params;
  const verify = useMutation({
    mutationFn: () => unwrap(api.POST("/auth/verify-email", { body: { token } })),
    onSuccess: (result) => signIn(result),
  });
  const { mutate } = verify;
  useEffect(() => mutate(), [token, mutate]);
  const expired = verify.error instanceof ApiError && verify.error.code === "VERIFICATION_TOKEN_EXPIRED";

  return (
    <Screen>
      <Title>Confirming your email</Title>
      {verify.isPending && <Hint />}
      <ErrorText error={verify.error} />
      {expired && <Hint>Log in to get a new link.</Hint>}
      {verify.isError && <Button title="Back to log in" style={{ marginTop: 16 }} onPress={() => navigation.navigate("Login")} />}
    </Screen>
  );
}
