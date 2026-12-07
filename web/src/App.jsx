import { useEffect, useState } from "react";
import { Routes, Route, Navigate, NavLink, useNavigate } from "react-router-dom";
import { api, getToken, setToken } from "./api";

import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Contacts from "./pages/Contacts.jsx";
import Groups from "./pages/Groups.jsx";
import Knowledge from "./pages/Knowledge.jsx";
import Campaigns from "./pages/Campaigns.jsx";
import Inbox from "./pages/Inbox.jsx";
import Leads from "./pages/Leads.jsx";
import Settings from "./pages/Settings.jsx";
import Users from "./pages/Users.jsx";
import Templates from "./pages/Templates.jsx";
import Bell from "./Bell.jsx";

const NAV = [
  { to: "/", label: "Dashboard", admin: false },
  { to: "/inbox", label: "Inbox", admin: false },
  { to: "/leads", label: "Leads", admin: false },
  { to: "/contacts", label: "Contacts", admin: true },
  { to: "/groups", label: "Groups", admin: true },
  { to: "/knowledge", label: "Knowledge Base", admin: true },
  { to: "/campaigns", label: "Campaigns", admin: true },
  { to: "/templates", label: "Templates", admin: true },
  { to: "/users", label: "Salespeople", admin: true },
  { to: "/settings", label: "Settings", admin: true },
];

function Layout({ user, onLogout, children }) {
  return (
    <div className="min-h-screen flex">
      <aside className="w-60 bg-slate-900 text-slate-200 flex flex-col">
        <div className="px-5 py-4 text-lg font-semibold border-b border-slate-700">
          💬 Sales AI
        </div>
        <div className="px-3 pt-3"><Bell /></div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV.filter((n) => !n.admin || user.role === "admin").map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.to === "/"}
              className={({ isActive }) =>
                `block px-3 py-2 rounded text-sm ${
                  isActive ? "bg-emerald-600 text-white" : "hover:bg-slate-800"
                }`
              }
            >
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="p-3 border-t border-slate-700 text-xs">
          <div className="mb-2 truncate">{user.name || user.email} ({user.role})</div>
          <button onClick={onLogout} className="w-full bg-slate-700 hover:bg-slate-600 rounded py-1">
            Log out
          </button>
        </div>
      </aside>
      <main className="flex-1 p-6 overflow-auto">{children}</main>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();

  useEffect(() => {
    if (!getToken()) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me")
      .then(setUser)
      .catch(() => setToken(""))
      .finally(() => setLoading(false));
  }, []);

  function onLogin(data) {
    setToken(data.access_token);
    setUser(data.user);
    nav("/");
  }
  function onLogout() {
    setToken("");
    setUser(null);
    nav("/login");
  }

  if (loading) return <div className="p-10 text-slate-500">Loading…</div>;

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login onLogin={onLogin} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  const admin = user.role === "admin";
  return (
    <Layout user={user} onLogout={onLogout}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/inbox" element={<Inbox user={user} />} />
        <Route path="/leads" element={<Leads user={user} />} />
        {admin && <Route path="/contacts" element={<Contacts />} />}
        {admin && <Route path="/groups" element={<Groups />} />}
        {admin && <Route path="/knowledge" element={<Knowledge />} />}
        {admin && <Route path="/campaigns" element={<Campaigns />} />}
        {admin && <Route path="/templates" element={<Templates />} />}
        {admin && <Route path="/users" element={<Users />} />}
        {admin && <Route path="/settings" element={<Settings />} />}
        <Route path="/login" element={<Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
