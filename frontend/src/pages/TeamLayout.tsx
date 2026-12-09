import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Navigate, NavLink, Outlet } from "react-router-dom";
import { api, unwrap, type Channel } from "../api/client";
import NotificationBell from "../components/NotificationBell";
import SearchBox from "../components/SearchBox";
import { ErrorText, Field, Modal } from "../components/ui";
import { badge } from "../lib/format";
import { keys, useChannels, useMembers, usePresence, useTeam, useUnread } from "../hooks/queries";
import { useNumberParam, useTeamContext, type TeamContext } from "../hooks/team";

function CreateChannel({ teamId, onClose }: { teamId: number; onClose: () => void }) {
  const client = useQueryClient();
  const { data: members = [] } = useMembers(teamId);
  const [name, setName] = useState("");
  const [type, setType] = useState<"PUBLIC" | "PRIVATE">("PUBLIC");
  const [memberIds, setMemberIds] = useState<number[]>([]);
  const create = useMutation({
    mutationFn: () =>
      unwrap(api.POST("/teams/{teamId}/channels", { params: { path: { teamId } }, body: { name, type, memberIds: type === "PRIVATE" ? memberIds : [] } })),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: keys.channels(teamId) });
      onClose();
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    create.mutate();
  };
  return (
    <Modal title="Create channel" onClose={onClose}>
      <form onSubmit={submit}>
        <Field label="Name">
          <input className="input" value={name} onChange={(e) => setName(e.target.value)} maxLength={50} required autoFocus />
        </Field>
        <Field label="Type (cannot be changed later)">
          <select className="input" value={type} onChange={(e) => setType(e.target.value as "PUBLIC" | "PRIVATE")}>
            <option value="PUBLIC">Public: every team member</option>
            <option value="PRIVATE">Private: only added members</option>
          </select>
        </Field>
        {type === "PRIVATE" && (
          <div className="mb-3 max-h-40 overflow-y-auto rounded border border-slate-200 p-2">
            {members.map((m) => (
              <label key={m.id} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={memberIds.includes(m.id!)}
                  onChange={(e) => setMemberIds(e.target.checked ? [...memberIds, m.id!] : memberIds.filter((id) => id !== m.id))}
                />
                {m.displayName} <span className="text-slate-400">@{m.tag}</span>
              </label>
            ))}
          </div>
        )}
        <button className="btn-primary" disabled={create.isPending}>
          Create
        </button>
        <ErrorText error={create.error} />
      </form>
    </Modal>
  );
}

function ChannelLink({ teamId, channel, unread }: { teamId: number; channel: Channel; unread: number }) {
  return (
    <NavLink
      to={`/teams/${teamId}/channels/${channel.id}`}
      className={({ isActive }) =>
        `flex items-center justify-between rounded px-2 py-1 text-sm ${isActive ? "bg-indigo-600 text-white" : "text-slate-200 hover:bg-slate-700"} ${unread ? "font-semibold" : ""}`
      }
    >
      <span className="truncate">
        {channel.type === "PRIVATE" ? "🔒 " : "# "}
        {channel.name}
      </span>
      {unread > 0 && <span className="rounded-full bg-red-500 px-1.5 text-xs text-white">{badge(unread, 99)}</span>}
    </NavLink>
  );
}

export default function TeamLayout() {
  const teamId = useNumberParam("teamId");
  const { data: team, error } = useTeam(teamId);
  const { data: channels = [] } = useChannels(teamId);
  const { data: unread = [] } = useUnread(teamId);
  const { data: members = [] } = useMembers(teamId);
  const { data: presence = [] } = usePresence(teamId);
  const [creating, setCreating] = useState(false);

  if (error) return <Navigate to="/" replace />;
  if (!team) return <div className="p-6 text-slate-500">Loading…</div>;

  const isManager = team.myRole === "OWNER" || team.myRole === "ADMIN";
  const context: TeamContext = { team, isManager, isOwner: team.myRole === "OWNER" };
  const unreadById = new Map(unread.map((u) => [u.channelId, u.unreadCount ?? 0]));
  const online = new Map(presence.map((p) => [p.id, p.availability]));

  return (
    <div className="flex h-full">
      <aside className="flex w-64 shrink-0 flex-col gap-4 overflow-y-auto bg-slate-800 p-3 text-slate-100">
        <div className="flex items-center justify-between">
          <h2 className="truncate text-lg font-bold">{team.name}</h2>
          <NotificationBell teamId={teamId} />
        </div>
        <nav className="flex flex-col gap-0.5 text-sm">
          <NavLink to={`/teams/${teamId}/tasks`} className={({ isActive }) => `rounded px-2 py-1 ${isActive ? "bg-indigo-600" : "hover:bg-slate-700"}`}>
            ✅ Task board
          </NavLink>
          {isManager && (
            <NavLink to={`/teams/${teamId}/settings`} className={({ isActive }) => `rounded px-2 py-1 ${isActive ? "bg-indigo-600" : "hover:bg-slate-700"}`}>
              ⚙️ Team settings
            </NavLink>
          )}
          {!isManager && (
            <NavLink to={`/teams/${teamId}/settings`} className={({ isActive }) => `rounded px-2 py-1 ${isActive ? "bg-indigo-600" : "hover:bg-slate-700"}`}>
              👥 Members
            </NavLink>
          )}
        </nav>
        <div>
          <div className="mb-1 flex items-center justify-between text-xs uppercase tracking-wide text-slate-400">
            Channels
            {isManager && (
              <button className="rounded px-1 text-base text-slate-300 hover:bg-slate-700" onClick={() => setCreating(true)} aria-label="Create channel">
                +
              </button>
            )}
          </div>
          <div className="flex flex-col gap-0.5">
            {channels.map((channel) => (
              <ChannelLink key={channel.id} teamId={teamId} channel={channel} unread={unreadById.get(channel.id!) ?? 0} />
            ))}
          </div>
        </div>
        <div>
          <div className="mb-1 text-xs uppercase tracking-wide text-slate-400">Members</div>
          {members.map((m) => (
            <div key={m.id} className="flex items-center gap-2 py-0.5 text-sm">
              <span className={`h-2 w-2 rounded-full ${online.has(m.id!) ? "bg-emerald-400" : "bg-slate-500"}`} />
              <span className="truncate">{m.displayName}</span>
              {online.get(m.id!) && <span className="text-xs text-slate-400">{online.get(m.id!)?.toLowerCase().replaceAll("_", " ")}</span>}
            </div>
          ))}
        </div>
      </aside>
      <section className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-slate-200 bg-white px-4 py-2">
          <SearchBox teamId={teamId} />
        </div>
        <div className="min-h-0 flex-1">
          <Outlet context={context} />
        </div>
      </section>
      {creating && <CreateChannel teamId={teamId} onClose={() => setCreating(false)} />}
    </div>
  );
}

export function TeamHome() {
  const { team } = useTeamContext();
  const { data: channels = [] } = useChannels(team.id!);
  const general = channels.find((c) => c.isDefault);
  if (!general) return <div className="p-6 text-slate-500">Loading…</div>;
  return <Navigate to={`/teams/${team.id}/channels/${general.id}`} replace />;
}
