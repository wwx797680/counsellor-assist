import { NavLink, Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../session";

const LINKS = [
  { to: "/dashboard", label: "Dashboard", admin: false },
  { to: "/ask", label: "Ask", admin: false },
  { to: "/enquiries", label: "Enquiries", admin: false },
  { to: "/documents", label: "Documents", admin: true },
];

export function Layout() {
  const { session, setSession } = useAuth();
  if (!session) return <Navigate to="/login" replace />;
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">CA</span>
          <div>
            <strong>Counsellor Assist</strong>
            <small>Gulf Horizon desk</small>
          </div>
        </div>
        <nav>
          {LINKS.filter((link) => !link.admin || session.role === "admin").map((link) => (
            <NavLink key={link.to} to={link.to}>
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div>
            <strong>{session.name}</strong>
            <small>{session.role}</small>
          </div>
          <button type="button" className="ghost" onClick={() => setSession(null)}>
            Log out
          </button>
        </div>
      </aside>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}

export function AdminOnly() {
  const { session } = useAuth();
  if (session?.role !== "admin") return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}
