import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Text, View } from "react-native";
import { api, unwrap, type Availability } from "../api/client";
import { useAuth, useMe } from "../auth/AuthProvider";
import { Avatar, Button, Caption, Card, ErrorText, Field, Notice, Row, Screen, Segmented } from "../components/ui";
import { formatDateTime } from "../lib/format";
import type { ScreenProps } from "../navigation/types";

type AvailabilityChoice = NonNullable<Availability> | "NONE";
type DateFormat = "AUTO" | "DMY" | "MDY" | "YMD";
type TimeFormat = "AUTO" | "H24" | "H12";

/** Profile settings (spec 2.1): display name and availability; the tag is permanent. */
export default function ProfileScreen(_: ScreenProps<"Profile">) {
  const me = useMe();
  const { setUser, signOut } = useAuth();
  const [displayName, setDisplayName] = useState(me.displayName ?? "");
  const [availability, setAvailability] = useState<AvailabilityChoice>(me.availability ?? "NONE");
  const [dateFormat, setDateFormat] = useState<DateFormat>((me.dateFormat as DateFormat) ?? "AUTO");
  const [timeFormat, setTimeFormat] = useState<TimeFormat>((me.timeFormat as TimeFormat) ?? "AUTO");
  const [timeZone, setTimeZone] = useState(me.timeZone ?? "");

  const save = useMutation({
    mutationFn: async () => {
      await unwrap(api.PATCH("/users/me", { body: { displayName: displayName.trim(), availability: availability === "NONE" ? null : availability } }));
      return unwrap(api.PATCH("/users/me/preferences", { body: { dateFormat, timeFormat, timeZone: timeZone.trim() || null } }));
    },
    onSuccess: setUser,
  });

  return (
    <Screen scroll>
      <Card>
        <Row>
          <Avatar name={me.displayName ?? me.tag ?? "?"} size={48} />
          <View>
            <Text style={{ fontSize: 18, fontWeight: "700" }}>{me.displayName}</Text>
            <Caption>
              @{me.tag} · {me.email}
            </Caption>
          </View>
        </Row>
      </Card>
      <Field label="Display name" value={displayName} onChangeText={setDisplayName} maxLength={32} />
      <Text style={{ fontWeight: "600", marginBottom: 6 }}>Availability</Text>
      <Segmented<AvailabilityChoice>
        options={[
          { value: "NONE", label: "Not set" },
          { value: "AVAILABLE", label: "Available" },
          { value: "BUSY", label: "Busy" },
          { value: "DO_NOT_DISTURB", label: "DND" },
        ]}
        value={availability}
        onChange={setAvailability}
      />
      <Text style={{ fontWeight: "600", marginBottom: 6 }}>Date format</Text>
      <Segmented<DateFormat>
        options={[
          { value: "AUTO", label: "Auto" },
          { value: "DMY", label: "DD.MM.YYYY" },
          { value: "MDY", label: "MM/DD/YYYY" },
          { value: "YMD", label: "YYYY-MM-DD" },
        ]}
        value={dateFormat}
        onChange={setDateFormat}
      />
      <Text style={{ fontWeight: "600", marginBottom: 6 }}>Time format</Text>
      <Segmented<TimeFormat>
        options={[
          { value: "AUTO", label: "Auto" },
          { value: "H24", label: "24-hour" },
          { value: "H12", label: "12-hour" },
        ]}
        value={timeFormat}
        onChange={setTimeFormat}
      />
      <Field label="Time zone" value={timeZone} onChangeText={setTimeZone} placeholder="Device time zone" autoCapitalize="none" autoCorrect={false} maxLength={64} hint="IANA name, e.g. Europe/Vilnius. Empty uses the phone's time zone." />
      <Caption style={{ marginBottom: 12 }}>Preview: {formatDateTime(new Date().toISOString(), { ...me, dateFormat, timeFormat, timeZone: timeZone.trim() || null })}</Caption>
      {save.isSuccess && <Notice>Saved.</Notice>}
      <Button title="Save" onPress={() => save.mutate()} loading={save.isPending} disabled={!displayName.trim()} />
      <ErrorText error={save.error} />
      <Button title="Log out" variant="secondary" style={{ marginTop: 24 }} onPress={() => void signOut()} />
    </Screen>
  );
}
