import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Badge } from "../ui.jsx";

// ready-made smart-group rules the user can pick
const PRESETS = {
  renewal_due: {
    label: "Renewal due (bought 11–12 months ago)",
    rule: { conditions: [{ field: "last_purchase_date", op: "days_ago_between", min: 330, max: 395 }] },
  },
  multi_branch: {
    label: "Multi-branch prospects (branches > 1)",
    rule: { conditions: [{ field: "branches", op: "gt", value: 1 }] },
  },
  old_leads: {
    label: "Old leads",
    rule: { conditions: [{ field: "status", op: "eq", value: "old_lead" }] },
  },
  demo_not_purchased: {
    label: "Demo taken but not purchased",
    rule: { conditions: [{ field: "status", op: "eq", value: "demo_taken" }] },
  },
  called_no_demo: {
    label: "Called but no demo",
    rule: { conditions: [{ field: "status", op: "eq", value: "called" }] },
  },
};

export default function Groups() {
  const [groups, setGroups] = useState([]);
  const [name, setName] = useState("");
  const [preset, setPreset] = useState("renewal_due");

  function load() {
    api.get("/groups").then(setGroups).catch((e) => alert(e.message));
  }
  useEffect(load, []);

  async function createSmart() {
    if (!name.trim()) return alert("Give the group a name");
    await api.post("/groups", { name, kind: "smart", rule: PRESETS[preset].rule });
    setName("");
    load();
  }
  async function del(id) {
    if (!confirm("Delete this group?")) return;
    await api.del(`/groups/${id}`);
    load();
  }

  return (
    <Page title="Groups & Segments">
      <Card className="p-4 mb-4">
        <h2 className="font-semibold mb-3">Create a smart group</h2>
        <div className="flex flex-wrap gap-2 items-center">
          <Input placeholder="Group name (e.g. Renewal — Dec)" value={name} onChange={(e) => setName(e.target.value)} className="max-w-xs" />
          <Select value={preset} onChange={(e) => setPreset(e.target.value)} className="max-w-md">
            {Object.entries(PRESETS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </Select>
          <Btn onClick={createSmart}>Create</Btn>
        </div>
        <p className="text-xs text-slate-400 mt-2">Smart groups recompute automatically from contact data. Static groups can be built by importing contacts into a group (coming from the Contacts page).</p>
      </Card>

      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr><th className="p-3">Name</th><th className="p-3">Type</th><th className="p-3">Contacts</th><th className="p-3"></th></tr>
          </thead>
          <tbody>
            {groups.map((g) => (
              <tr key={g.id} className="border-t">
                <td className="p-3 font-medium">{g.name}</td>
                <td className="p-3"><Badge color={g.kind === "smart" ? "blue" : "slate"}>{g.kind}</Badge></td>
                <td className="p-3">{g.count}</td>
                <td className="p-3 text-right"><Btn variant="danger" onClick={() => del(g.id)}>Delete</Btn></td>
              </tr>
            ))}
            {groups.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="4">No groups yet.</td></tr>}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
