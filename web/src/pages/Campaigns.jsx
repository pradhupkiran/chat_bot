import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Textarea, Badge } from "../ui.jsx";

const STATUSES = ["new_lead", "contacted", "called", "demo_taken", "purchased", "renewal_due", "not_interested", "old_lead"];

function blankForm() {
  return {
    name: "", group_id: "", trigger_type: "one_off_date",
    date: "", months: 11, days: 0, status: "demo_taken", days_after: 7,
    body_en: "", body_ml: "", template_name: "",
  };
}

export default function Campaigns() {
  const [campaigns, setCampaigns] = useState([]);
  const [groups, setGroups] = useState([]);
  const [form, setForm] = useState(blankForm());
  const [show, setShow] = useState(false);

  function load() {
    api.get("/campaigns").then(setCampaigns).catch((e) => alert(e.message));
    api.get("/groups").then(setGroups);
  }
  useEffect(load, []);

  function set(k, v) { setForm({ ...form, [k]: v }); }

  async function create() {
    if (!form.name || !form.group_id) return alert("Name and group are required");
    let trigger = {};
    if (form.trigger_type === "one_off_date") trigger = { date: form.date };
    if (form.trigger_type === "relative_purchase") trigger = { months: Number(form.months), days: Number(form.days) };
    if (form.trigger_type === "status_based") trigger = { status: form.status, days_after: Number(form.days_after) };
    await api.post("/campaigns", {
      name: form.name, group_id: Number(form.group_id), trigger_type: form.trigger_type,
      trigger, body_en: form.body_en, body_ml: form.body_ml, template_name: form.template_name, active: true,
    });
    setForm(blankForm());
    setShow(false);
    load();
  }
  async function run(id) { const r = await api.post(`/campaigns/${id}/run`); alert(`Dispatched ${r.dispatched} message(s).`); load(); }
  async function toggle(c) { await api.patch(`/campaigns/${c.id}`, { ...c, active: !c.active }); load(); }
  async function del(id) { if (confirm("Delete campaign?")) { await api.del(`/campaigns/${id}`); load(); } }

  return (
    <Page title="Campaigns & Follow-ups" actions={<Btn onClick={() => setShow((v) => !v)}>{show ? "Close" : "New campaign"}</Btn>}>
      {show && (
        <Card className="p-5 mb-5 space-y-3">
          <div className="grid md:grid-cols-2 gap-3">
            <div><label className="text-sm">Name</label><Input value={form.name} onChange={(e) => set("name", e.target.value)} /></div>
            <div><label className="text-sm">Target group</label>
              <Select value={form.group_id} onChange={(e) => set("group_id", e.target.value)}>
                <option value="">— choose —</option>
                {groups.map((g) => <option key={g.id} value={g.id}>{g.name} ({g.count})</option>)}
              </Select>
            </div>
          </div>

          <div><label className="text-sm">When to send</label>
            <Select value={form.trigger_type} onChange={(e) => set("trigger_type", e.target.value)}>
              <option value="one_off_date">On a specific date (e.g. December offer)</option>
              <option value="relative_purchase">A set time after last purchase (e.g. renewal)</option>
              <option value="status_based">A set time after a status (e.g. demo, no purchase)</option>
            </Select>
          </div>

          {form.trigger_type === "one_off_date" && (
            <div><label className="text-sm">Send on / after</label><Input type="date" value={form.date} onChange={(e) => set("date", e.target.value)} className="max-w-xs" /></div>
          )}
          {form.trigger_type === "relative_purchase" && (
            <div className="flex gap-3">
              <div><label className="text-sm">Months after purchase</label><Input type="number" value={form.months} onChange={(e) => set("months", e.target.value)} className="max-w-[120px]" /></div>
              <div><label className="text-sm">+ extra days</label><Input type="number" value={form.days} onChange={(e) => set("days", e.target.value)} className="max-w-[120px]" /></div>
            </div>
          )}
          {form.trigger_type === "status_based" && (
            <div className="flex gap-3">
              <div><label className="text-sm">Status</label>
                <Select value={form.status} onChange={(e) => set("status", e.target.value)}>
                  {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
                </Select>
              </div>
              <div><label className="text-sm">Days after</label><Input type="number" value={form.days_after} onChange={(e) => set("days_after", e.target.value)} className="max-w-[120px]" /></div>
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-3">
            <div><label className="text-sm">Message (English)</label><Textarea rows={3} value={form.body_en} onChange={(e) => set("body_en", e.target.value)} placeholder="Hi {name}, ..." /></div>
            <div><label className="text-sm">Message (Malayalam)</label><Textarea rows={3} value={form.body_ml} onChange={(e) => set("body_ml", e.target.value)} placeholder="നമസ്കാരം {name}, ..." /></div>
          </div>
          <p className="text-xs text-slate-400">Use {"{name}"}, {"{product}"}, {"{city}"} as placeholders. Malayalam is sent when provided, else English. For Cloud-API sending outside the 24-hour window, set an approved template name.</p>
          <Input value={form.template_name} onChange={(e) => set("template_name", e.target.value)} placeholder="Cloud API template name (optional)" className="max-w-sm" />
          <div><Btn onClick={create}>Create campaign</Btn></div>
        </Card>
      )}

      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr><th className="p-3">Name</th><th className="p-3">Trigger</th><th className="p-3">Due</th><th className="p-3">Sent</th><th className="p-3">Active</th><th className="p-3"></th></tr>
          </thead>
          <tbody>
            {campaigns.map((c) => (
              <tr key={c.id} className="border-t">
                <td className="p-3 font-medium">{c.name}</td>
                <td className="p-3 text-xs">{c.trigger_type} {JSON.stringify(c.trigger)}</td>
                <td className="p-3">{c.due}</td>
                <td className="p-3">{c.sent}</td>
                <td className="p-3"><Badge color={c.active ? "green" : "slate"}>{c.active ? "on" : "off"}</Badge></td>
                <td className="p-3 text-right space-x-2">
                  <Btn onClick={() => run(c.id)}>Run now</Btn>
                  <Btn variant="ghost" onClick={() => toggle(c)}>{c.active ? "Pause" : "Activate"}</Btn>
                  <Btn variant="danger" onClick={() => del(c.id)}>Delete</Btn>
                </td>
              </tr>
            ))}
            {campaigns.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="6">No campaigns yet.</td></tr>}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
