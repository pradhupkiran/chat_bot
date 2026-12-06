import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Badge } from "../ui.jsx";

const MODELS = {
  claude: ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"],
  gemini: ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro", "gemini-3.5-flash", "gemini-flash-latest"],
  openai: ["gpt-4o-mini", "gpt-4o"],
};

const KEY_FIELDS = [
  { key: "anthropic_api_key", label: "Claude (Anthropic) API key", hint: "starts with sk-ant-" },
  { key: "gemini_api_key", label: "Gemini (Google) API key", hint: "from Google AI Studio" },
  { key: "openai_api_key", label: "OpenAI (GPT) API key", hint: "starts with sk-" },
  { key: "meta_access_token", label: "Meta WhatsApp Cloud API access token", hint: "only for Cloud API mode" },
];

function sourceBadge(k) {
  if (!k?.set) return <Badge color="amber">not set</Badge>;
  if (k.source === "panel") return <Badge color="green">saved here</Badge>;
  return <Badge color="blue">from .env</Badge>;
}

function ApiKeys({ keys, onChange }) {
  const [vals, setVals] = useState({});
  const [busy, setBusy] = useState("");
  const [test, setTest] = useState(null);

  async function save(k) {
    if (!vals[k]?.trim()) return alert("Paste a key first");
    setBusy(k);
    try {
      await api.patch("/settings", { values: { [k]: vals[k].trim() } });
      setVals({ ...vals, [k]: "" });
      onChange();
    } catch (e) { alert(e.message); } finally { setBusy(""); }
  }
  async function clear(k) {
    if (!confirm("Remove this key from the panel?")) return;
    await api.del(`/settings/keys/${k}`);
    onChange();
  }
  async function runTest() {
    setTest({ running: true });
    try { setTest(await api.post("/settings/llm/test")); }
    catch (e) { setTest({ ok: false, error: e.message }); }
  }

  return (
    <Card className="p-4 mt-4">
      <div className="flex items-center justify-between mb-1">
        <h2 className="font-semibold">🔑 API keys</h2>
        <Btn variant="ghost" onClick={runTest} disabled={test?.running}>{test?.running ? "Testing…" : "Test AI connection"}</Btn>
      </div>
      <p className="text-xs text-slate-400 mb-4">Keys are encrypted before being stored and are never shown again — only the last 4 characters. Leave a box empty to keep the current key.</p>

      {test && !test.running && (
        <div className={`text-sm rounded px-3 py-2 mb-4 ${test.ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>
          {test.ok ? `✓ ${test.provider} / ${test.model} replied: "${test.reply}"` : `✗ ${test.error}`}
        </div>
      )}

      <div className="space-y-3">
        {KEY_FIELDS.map(({ key, label, hint }) => {
          const k = keys[key];
          return (
            <div key={key} className="grid md:grid-cols-[260px_1fr_auto] gap-2 items-center border-b last:border-0 pb-3">
              <div>
                <div className="text-sm font-medium">{label}</div>
                <div className="text-xs text-slate-400 flex items-center gap-2 mt-0.5">
                  {sourceBadge(k)} {k?.masked && <code>{k.masked}</code>}
                </div>
              </div>
              <Input type="password" autoComplete="off" placeholder={hint}
                value={vals[key] || ""} onChange={(e) => setVals({ ...vals, [key]: e.target.value })}
                onKeyDown={(e) => e.key === "Enter" && save(key)} />
              <div className="flex gap-2">
                <Btn onClick={() => save(key)} disabled={busy === key}>{busy === key ? "Saving…" : "Save"}</Btn>
                {k?.source === "panel" && <Btn variant="danger" onClick={() => clear(key)}>Clear</Btn>}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

export default function Settings() {
  const [s, setS] = useState(null);
  const [form, setForm] = useState({});
  const [wa, setWa] = useState(null);
  const [qr, setQr] = useState(null);
  const [saved, setSaved] = useState(false);
  const [models, setModels] = useState({}); // provider -> models fetched from the provider
  const [modelsMsg, setModelsMsg] = useState("");

  async function loadModels() {
    setModelsMsg("Loading…");
    try {
      const r = await api.get(`/settings/llm/models?provider=${form.llm_provider}`);
      if (r.ok) {
        setModels((m) => ({ ...m, [form.llm_provider]: r.models }));
        setModelsMsg(`${r.models.length} models available for your key — pick one or type a name.`);
      } else setModelsMsg(r.error);
    } catch (e) { setModelsMsg(e.message); }
  }

  function load() {
    api.get("/settings").then((d) => {
      setS(d);
      setForm({ llm_provider: d.llm_provider, llm_model: d.llm_model, wa_provider: d.wa_provider, meta_phone_number_id: d.meta_phone_number_id });
    });
  }
  function loadWa() { api.get("/settings/wa/status").then(setWa).catch(() => setWa({ connected: false })); }
  useEffect(() => {
    load();
    loadWa();
    const t = setInterval(loadWa, 5000);
    return () => clearInterval(t);
  }, []);

  function set(k, v) { setForm((f) => ({ ...f, [k]: v })); }

  async function save() {
    await api.patch("/settings", { values: form });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
    load();
  }
  async function showQr() { setQr(await api.get("/settings/wa/qr")); }
  async function logout() { if (confirm("Unlink the WhatsApp number?")) { await api.post("/settings/wa/logout"); setQr(null); loadWa(); } }

  if (!s) return <Page title="Settings"><div className="text-slate-400">Loading…</div></Page>;

  const providerKey = { claude: "anthropic_api_key", gemini: "gemini_api_key", openai: "openai_api_key" }[form.llm_provider];

  return (
    <Page title="Settings" actions={<Btn onClick={save}>{saved ? "Saved ✓" : "Save changes"}</Btn>}>
      <div className="grid md:grid-cols-2 gap-4">
        <Card className="p-4 space-y-3">
          <h2 className="font-semibold">AI model</h2>
          <div><label className="text-sm">Provider</label>
            <Select value={form.llm_provider} onChange={(e) => { setModelsMsg(""); setForm((f) => ({ ...f, llm_provider: e.target.value, llm_model: MODELS[e.target.value][0] })); }}>
              <option value="claude">Claude (Anthropic)</option>
              <option value="gemini">Gemini (Google)</option>
              <option value="openai">GPT (OpenAI)</option>
            </Select>
          </div>
          <div><label className="text-sm">Model <span className="text-xs text-slate-400">(choose from the list or type any model name)</span></label>
            <div className="flex gap-2">
              <Input list="model-options" value={form.llm_model || ""} onChange={(e) => set("llm_model", e.target.value.trim())} placeholder="e.g. gemini-2.5-flash" />
              <Btn variant="ghost" onClick={loadModels} className="whitespace-nowrap">Load models from provider</Btn>
            </div>
            <datalist id="model-options">
              {[...new Set([...(MODELS[form.llm_provider] || []), ...(models[form.llm_provider] || [])])].map((m) => <option key={m} value={m} />)}
            </datalist>
            {modelsMsg && <p className="text-xs text-slate-500 mt-1">{modelsMsg}</p>}
            {models[form.llm_provider]?.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-2 max-h-28 overflow-auto">
                {models[form.llm_provider].map((m) => (
                  <button key={m} type="button" onClick={() => set("llm_model", m)}
                    className={`text-xs px-2 py-0.5 rounded border ${m === form.llm_model ? "bg-emerald-600 text-white border-emerald-600" : "bg-white hover:bg-slate-100"}`}>{m}</button>
                ))}
              </div>
            )}
          </div>
          <p className="text-xs text-slate-400">After changing the model, click <b>Save changes</b>, then <b>Test AI connection</b>.</p>
          <div className="text-sm">Key for this provider: {sourceBadge(s.keys[providerKey])}</div>
          {!s.keys[providerKey]?.set && <p className="text-xs text-amber-600">Add the key in the API keys section below, then click Save changes.</p>}
        </Card>

        <Card className="p-4 space-y-3">
          <h2 className="font-semibold">WhatsApp connection</h2>
          <div><label className="text-sm">Mode</label>
            <Select value={form.wa_provider} onChange={(e) => set("wa_provider", e.target.value)}>
              <option value="web">QR (link a normal number)</option>
              <option value="cloud">Meta Cloud API (official)</option>
            </Select>
          </div>
          {form.wa_provider === "cloud" && (
            <>
              <div><label className="text-sm">Phone number ID</label><Input value={form.meta_phone_number_id || ""} onChange={(e) => set("meta_phone_number_id", e.target.value)} /></div>
              <p className="text-xs text-slate-400">Access token: set it in API keys below. Webhook URL for Meta: <code>https://YOUR-DOMAIN/webhooks/meta</code></p>
            </>
          )}
          {form.wa_provider === "web" && (
            <div className="space-y-2">
              <div className="text-sm">Status: {wa?.connected ? <Badge color="green">connected</Badge> : <Badge color="amber">not linked</Badge>} {wa?.user && <span className="text-xs text-slate-400">{wa.user}</span>}</div>
              {!wa?.connected && <Btn onClick={showQr}>Show QR to link</Btn>}
              {wa?.connected && <Btn variant="danger" onClick={logout}>Unlink number</Btn>}
              {qr?.qr && <img src={qr.qr} alt="WhatsApp QR" className="w-56 h-56 border rounded" />}
              {qr && !qr.qr && <p className="text-xs text-slate-400">{qr.error || "QR not ready yet — wait a moment and click again."}</p>}
              <p className="text-xs text-amber-600">⚠ Linking a normal number for bulk messaging can get it banned by WhatsApp. The official Cloud API is safer for scale.</p>
            </div>
          )}
        </Card>
      </div>

      <ApiKeys keys={s.keys} onChange={load} />

      <Card className="p-4 mt-4">
        <h2 className="font-semibold mb-2">Reply tags</h2>
        <div className="flex flex-wrap gap-2">{s.tags.map((t) => <Badge key={t} color="blue">{t}</Badge>)}</div>
        <p className="text-xs text-slate-400 mt-2">Every AI reply is classified with one of these tags. Timezone: {s.timezone}.</p>
      </Card>
    </Page>
  );
}
