import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Badge } from "../ui.jsx";

export default function Users() {
  const [users, setUsers] = useState([]);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "sales", phone: "" });

  function load() { api.get("/users").then(setUsers).catch((e) => alert(e.message)); }
  useEffect(load, []);

  async function create() {
    if (!form.email || !form.password) return alert("Email and password required");
    try {
      await api.post("/users", form);
      setForm({ name: "", email: "", password: "", role: "sales", phone: "" });
      load();
    } catch (e) { alert(e.message); }
  }
  async function toggleActive(u) { await api.patch(`/users/${u.id}`, { active: !u.active }); load(); }
  async function del(id) { if (confirm("Delete user?")) { await api.del(`/users/${id}`); load(); } }

  return (
    <Page title="Salespeople & Users">
      <Card className="p-4 mb-4">
        <h2 className="font-semibold mb-3">Add a user</h2>
        <div className="grid md:grid-cols-5 gap-2">
          <Input placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input placeholder="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Input placeholder="Password" type="text" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <Input placeholder="WhatsApp (for alerts) +91…" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            <option value="sales">Salesperson</option>
            <option value="admin">Admin</option>
          </Select>
        </div>
        <div className="mt-3"><Btn onClick={create}>Add user</Btn></div>
        <p className="text-xs text-slate-400 mt-2">The WhatsApp number receives a 🔔 alert when a hot lead is handed over to that person.</p>
      </Card>

      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr><th className="p-3">Name</th><th className="p-3">Email</th><th className="p-3">Role</th><th className="p-3">WhatsApp</th><th className="p-3">Active</th><th className="p-3"></th></tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-t">
                <td className="p-3">{u.name}</td>
                <td className="p-3">{u.email}</td>
                <td className="p-3"><Badge color={u.role === "admin" ? "blue" : "slate"}>{u.role}</Badge></td>
                <td className="p-3">{u.phone || "—"}</td>
                <td className="p-3">{u.active ? "✓" : "✗"}</td>
                <td className="p-3 text-right space-x-2">
                  <Btn variant="ghost" onClick={() => toggleActive(u)}>{u.active ? "Disable" : "Enable"}</Btn>
                  <Btn variant="danger" onClick={() => del(u.id)}>Delete</Btn>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
