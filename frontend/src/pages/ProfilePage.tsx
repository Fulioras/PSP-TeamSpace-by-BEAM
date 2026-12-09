import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api, unwrap } from "../api/client";
import { ErrorText, Field } from "../components/ui";
import { useAuth, useMe } from "../hooks/auth";
import { formatDateTime } from "../lib/format";

const ZONES = Intl.supportedValuesOf("timeZone");

export default function ProfilePage() {
  const me = useMe();
  const { setUser } = useAuth();
  const [displayName, setDisplayName] = useState(me.displayName ?? "");
  const [dateFormat, setDateFormat] = useState(me.dateFormat ?? "AUTO");
  const [timeFormat, setTimeFormat] = useState(me.timeFormat ?? "AUTO");
  const [timeZone, setTimeZone] = useState(me.timeZone ?? "");
  const [saved, setSaved] = useState(false);

  const save = useMutation({
    mutationFn: async () => {
      await unwrap(api.PATCH("/users/me", { body: { displayName } }));
      return unwrap(api.PATCH("/users/me/preferences", { body: { dateFormat, timeFormat, timeZone: timeZone || null } }));
    },
    onSuccess: (user) => {
      setUser(user);
      setSaved(true);
    },
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSaved(false);
    save.mutate();
  };

  return (
    <div className="mx-auto max-w-lg p-6">
      <h1 className="mb-4 text-2xl font-bold">Profile settings</h1>
      <form className="card" onSubmit={submit}>
        <p className="mb-3 text-sm text-slate-600">
          @{me.tag} · {me.email} · joined {formatDateTime(me.createdAt!, me)}
        </p>
        <Field label="Display name">
          <input className="input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} maxLength={32} required />
        </Field>
        <Field label="Date format">
          <select className="input" value={dateFormat} onChange={(e) => setDateFormat(e.target.value as typeof dateFormat)}>
            <option value="AUTO">Automatic</option>
            <option value="DMY">DD/MM/YYYY</option>
            <option value="MDY">MM/DD/YYYY</option>
            <option value="YMD">YYYY-MM-DD</option>
          </select>
        </Field>
        <Field label="Time format">
          <select className="input" value={timeFormat} onChange={(e) => setTimeFormat(e.target.value as typeof timeFormat)}>
            <option value="AUTO">Automatic</option>
            <option value="H24">24-hour</option>
            <option value="H12">12-hour</option>
          </select>
        </Field>
        <Field label="Time zone">
          <select className="input" value={timeZone} onChange={(e) => setTimeZone(e.target.value)}>
            <option value="">This device's time zone</option>
            {ZONES.map((zone) => (
              <option key={zone} value={zone}>
                {zone}
              </option>
            ))}
          </select>
        </Field>
        <button className="btn-primary" disabled={save.isPending}>
          Save
        </button>
        {saved && <span className="ml-3 text-sm text-emerald-700">Saved</span>}
        <ErrorText error={save.error} />
      </form>
    </div>
  );
}
