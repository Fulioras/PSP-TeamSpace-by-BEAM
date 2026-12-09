import { NavLink, Outlet } from "react-router-dom";
import { useAuth, useMe } from "../hooks/auth";
import { useRealtime } from "../realtime/useRealtime";

export default function AppShell() {
  const me = useMe();
  const { signOut } = useAuth();
  useRealtime();
  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center gap-4 border-b border-slate-200 bg-white px-4 py-2">
        <NavLink to="/" className="text-lg font-bold text-indigo-700">
          TeamSpace
        </NavLink>
        <nav className="flex gap-1 text-sm">
          <NavLink to="/" end className={({ isActive }) => `btn-ghost ${isActive ? "bg-slate-200" : ""}`}>
            Teams
          </NavLink>
          <NavLink to="/calendar" className={({ isActive }) => `btn-ghost ${isActive ? "bg-slate-200" : ""}`}>
            My calendar
          </NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-2 text-sm">
          <NavLink to="/profile" className="btn-ghost">
            {me.displayName} <span className="text-slate-400">@{me.tag}</span>
          </NavLink>
          <button className="btn-secondary" onClick={signOut}>
            Log out
          </button>
        </div>
      </header>
      <main className="min-h-0 flex-1">
        <Outlet />
      </main>
    </div>
  );
}
