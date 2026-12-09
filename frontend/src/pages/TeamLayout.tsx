import { Navigate, NavLink, Outlet } from "react-router-dom";
import { useMembers, useTeam } from "../hooks/queries";
import { useNumberParam, useTeamContext, type TeamContext } from "../hooks/team";

export default function TeamLayout() {
  const teamId = useNumberParam("teamId");
  const { data: team, error } = useTeam(teamId);
  const { data: members = [] } = useMembers(teamId);

  if (error) return <Navigate to="/" replace />;
  if (!team) return <div className="p-6 text-slate-500">Loading…</div>;

  const isManager = team.myRole === "OWNER" || team.myRole === "ADMIN";
  const context: TeamContext = { team, isManager, isOwner: team.myRole === "OWNER" };

  return (
    <div className="flex h-full">
      <aside className="flex w-64 shrink-0 flex-col gap-4 overflow-y-auto bg-slate-800 p-3 text-slate-100">
        <div className="flex items-center justify-between">
          <h2 className="truncate text-lg font-bold">{team.name}</h2>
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
          <div className="mb-1 text-xs uppercase tracking-wide text-slate-400">Members</div>
          {members.map((m) => (
            <div key={m.id} className="flex items-center gap-2 py-0.5 text-sm">
              <span className="truncate">{m.displayName}</span>
            </div>
          ))}
        </div>
      </aside>
      <section className="flex min-w-0 flex-1 flex-col">
        <div className="min-h-0 flex-1">
          <Outlet context={context} />
        </div>
      </section>
    </div>
  );
}

export function TeamHome() {
  const { team } = useTeamContext();
  return <Navigate to={`/teams/${team.id}/tasks`} replace />;
}
