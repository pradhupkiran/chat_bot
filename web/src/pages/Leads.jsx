import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Badge, TAG_LABELS, tagColor } from "../ui.jsx";

export default function Leads({ user }) {
  const [leads, setLeads] = useState([]);
  const [users, setUsers] = useState([]);

  function load() {
    api.get("/leads").then(setLeads).catch((e) => alert(e.message));
  }
  useEffect(() => {
    load();
    if (user.role === "admin") api.get("/users").then(setUsers).catch(() => {});
  }, []);

  async function update(id, patch) { await api.patch(`/leads/${id}`, patch); load(); }

  return (
    <Page title="Leads">
      <p className="text-sm text-slate-500 mb-4">Positive responses first. Assign each to a salesperson, set a status and a call-back date.</p>
      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr>
              <th className="p-3">Contact</th><th className="p-3">Tag</th><th className="p-3">Reason</th>
              <th className="p-3">Assigned to</th><th className="p-3">Status</th><th className="p-3">Call back</th><th className="p-3">Note</th>
            </tr>
          </thead>
          <tbody>
            {leads.map((l) => (
              <tr key={l.id} className="border-t align-top">
                <td className="p-3">
                  <div className="font-medium">{l.contact?.name || l.contact?.phone}</div>
                  <div className="text-xs text-slate-500">{l.contact?.phone}</div>
                </td>
                <td className="p-3"><Badge color={tagColor(l.tag)}>{TAG_LABELS[l.tag] || l.tag || "—"}</Badge></td>
                <td className="p-3 text-xs text-slate-500 max-w-[180px]">{l.reason}</td>
                <td className="p-3">
                  {user.role === "admin" ? (
                    <Select value={l.assigned_user_id || ""} onChange={(e) => update(l.id, { assigned_user_id: e.target.value ? Number(e.target.value) : null })} className="text-xs">
                      <option value="">Unassigned</option>
                      {users.map((u) => <option key={u.id} value={u.id}>{u.name || u.email}</option>)}
                    </Select>
                  ) : (
                    <span className="text-xs">You</span>
                  )}
                </td>
                <td className="p-3">
                  <Select value={l.status} onChange={(e) => update(l.id, { status: e.target.value })} className="text-xs">
                    {["new", "assigned", "won", "lost"].map((s) => <option key={s} value={s}>{s}</option>)}
                  </Select>
                </td>
                <td className="p-3">
                  <Input type="date" value={l.callback_date || ""} onChange={(e) => update(l.id, { callback_date: e.target.value || null })} className="text-xs" />
                </td>
                <td className="p-3">
                  <Input defaultValue={l.note} onBlur={(e) => e.target.value !== l.note && update(l.id, { note: e.target.value })} placeholder="note…" className="text-xs" />
                </td>
              </tr>
            ))}
            {leads.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="7">No leads yet.</td></tr>}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
