import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card } from "../ui.jsx";

function Stat({ label, value, sub }) {
  return (
    <Card className="p-4">
      <div className="text-sm text-slate-500">{label}</div>
      <div className="text-3xl font-semibold mt-1">{value}</div>
      {sub != null && <div className="text-xs text-slate-400 mt-1">{sub}</div>}
    </Card>
  );
}

function Range({ title, s }) {
  return (
    <div className="mb-6">
      <h2 className="text-sm font-semibold text-slate-600 mb-2">{title}</h2>
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
        <Stat label="Messages sent" value={s.messages_sent} />
        <Stat label="Replies" value={s.replies} />
        <Stat label="Reply rate" value={`${Math.round(s.reply_rate * 100)}%`} />
        <Stat label="🔥 Hot leads" value={s.hot_leads} />
        <Stat label="Demos" value={s.demos} />
        <Stat label="Sales" value={s.sales} />
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get("/dashboard/stats").then(setData).catch((e) => setErr(e.message));
  }, []);

  if (err) return <Page title="Dashboard"><div className="text-red-600">{err}</div></Page>;
  if (!data) return <Page title="Dashboard"><div className="text-slate-400">Loading…</div></Page>;

  return (
    <Page title="Dashboard">
      <Range title="Today" s={data.today} />
      <Range title="Last 7 days" s={data.last_7_days} />
      <Range title="Last 30 days" s={data.last_30_days} />

      <div className="grid md:grid-cols-2 gap-4">
        <Card className="p-4">
          <h2 className="font-semibold mb-3">Totals</h2>
          <ul className="text-sm space-y-1">
            <li>Contacts: <b>{data.totals.contacts}</b></li>
            <li>Opted out: <b>{data.totals.opted_out}</b></li>
            <li>Open leads: <b>{data.totals.open_leads}</b></li>
          </ul>
        </Card>
        <Card className="p-4">
          <h2 className="font-semibold mb-3">Leads by salesperson</h2>
          <table className="w-full text-sm">
            <tbody>
              {data.per_salesperson.map((p) => (
                <tr key={p.user_id} className="border-b last:border-0">
                  <td className="py-1">{p.name || `User ${p.user_id}`}</td>
                  <td className="py-1 text-right font-medium">{p.leads}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
    </Page>
  );
}
