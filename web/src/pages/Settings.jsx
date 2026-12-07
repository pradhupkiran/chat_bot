import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Badge, reloadTags } from "../ui.jsx";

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
  { key: "custom_embed_api_key", label: "Custom embedding server API key", hint: "optional — many local servers need none" },
];

const EMBED_MODELS = {
  local: ["intfloat/multilingual-e5-large", "sentence-transformers/paraphrase-multilingual-mpnet-base-v2", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"],
  gemini: ["gemini-embedding-001", "text-embedding-004"],
  openai: ["text-embedding-3-small", "text-embedding-3-large"],
  custom: ["bge-m3", "nomic-embed-text", "mxbai-embed-large", "snowflake-arctic-embed2"],
};
const EXTRACT_MODELS = {
  gemini: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.5-flash-lite"],
  claude: ["claude-haiku-5-5", "claude-sonnet-5-5"],
  openai: ["gpt-4o-mini", "gpt-4o"],
};
const EMBED_HELP = {
  local: "Runs on this PC: free and private, but uses ~2 GB RAM in the worker. Multilingual models handle Malayalam.",
  gemini: "Google's embedding API (uses your Gemini key). Good Malayalam support; frees the worker's RAM. Document text is sent to Google.",
  openai: "OpenAI's embedding API (uses your OpenAI key). Document text is sent to OpenAI.",
  custom: "Any server with an OpenAI-compatible /v1/embeddings endpoint — e.g. Ollama (http://host.docker.internal:11434/v1), LM Studio, vLLM, Jina.",
};

function TagEditor({ initial, colors, timezone }) {
  const [rows, setRows] = useState(initial);
  const [msg, setMsg] = useState("");
  useEffect(() => setRows(initial), [initial]);

  function edit(i, k, v) { setRows(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r))); setMsg(""); }
  function add() { setRows([...rows, { name: "", label: "", color: "slate", description: "", hot: false, handover: false }]); }
  function remove(i) { setRows(rows.filter((_, j) => j !== i)); }
  async function save() {
    try {
      await api.patch("/settings", { values: { tags: rows } });
      const fresh = await reloadTags();
      setRows(fresh);
      setMsg("Saved ✓ — the AI uses these from the next message.");
    } catch (e) { setMsg(e.message); }
  }

  return (
    <Card className="p-4 mt-4">
      <div className="flex items-center justify-between mb-1">
        <h2 className="font-semibold">🏷️ Reply tags</h2>
        <div className="flex gap-2"><Btn variant="ghost" onClick={add}>+ Add tag</Btn><Btn onClick={save}>Save tags</Btn></div>
      </div>
      <p className="text-xs text-slate-400 mb-3">
        The AI puts one tag on every customer message, using the description to decide. <b>Hand over</b> = a tag that always
        pauses the AI and creates a lead. <b>Hot</b> = counted as a hot lead on the Dashboard and listed first on Leads.
        Built-in tags can be edited but not removed. Timezone: {timezone}.
      </p>
      {msg && <p className={`text-sm mb-2 ${msg.startsWith("Saved") ? "text-emerald-700" : "text-red-600"}`}>{msg}</p>}
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-slate-500">
          <tr><th className="p-1">Label</th><th className="p-1">When to use it (for the AI)</th><th className="p-1">Colour</th><th className="p-1 text-center">Hand over</th><th className="p-1 text-center">Hot</th><th></th></tr>
        </thead>
        <tbody>
          {rows.map((t, i) => (
            <tr key={t.name || `new-${i}`} className="border-t">
              <td className="p-1 w-48">
                <Input value={t.label || ""} onChange={(e) => edit(i, "label", e.target.value)} placeholder="e.g. 💰 Price asked" />
                <div className="text-[10px] text-slate-400 mt-0.5">{t.name || "name made from label"}{t.builtin && " · built-in"}</div>
              </td>
              <td className="p-1"><Input value={t.description || ""} onChange={(e) => edit(i, "description", e.target.value)} placeholder="e.g. asks for the price of a product" /></td>
              <td className="p-1 w-28">
                <Select value={t.color} onChange={(e) => edit(i, "color", e.target.value)}>
                  {colors.map((c) => <option key={c} value={c}>{c}</option>)}
                </Select>
              </td>
              <td className="p-1 text-center"><input type="checkbox" checked={!!t.handover} onChange={(e) => edit(i, "handover", e.target.checked)} /></td>
              <td className="p-1 text-center"><input type="checkbox" checked={!!t.hot} onChange={(e) => edit(i, "hot", e.target.checked)} /></td>
              <td className="p-1 text-right">
                <Badge color={t.color}>{t.label || "preview"}</Badge>
                {!t.builtin && <button className="ml-2 text-red-600 text-xs" onClick={() => remove(i)}>Remove</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function KnowledgeBaseSettings({ kb, form, set, keys }) {
  const [test, setTest] = useState(null);
  const [reindex, setReindex] = useState("");
  const ep = form.embed_provider;
  const xp = form.extract_provider;
  const changed =
    ep !== kb.embed_provider || (form.embed_model || "") !== kb.embed_model ||
    String(form.embed_dimensions || "") !== String(kb.embed_dimensions || "") ||
    (form.embed_base_url || "") !== kb.embed_base_url;
  const keyFor = { gemini: "gemini_api_key", openai: "openai_api_key", claude: "anthropic_api_key" };

  async function runTest() {
    setTest({ running: true });
    try { setTest(await api.post("/settings/embed/test")); }
    catch (e) { setTest({ ok: false, error: e.message }); }
  }
  async function reindexAll() {
    try {
      const r = await api.post("/kb/reindex-all");
      setReindex(`${r.queued} document(s) queued — watch progress on the Knowledge Base page.`);
    } catch (e) { setReindex(e.message); }
  }

  return (
    <Card className="p-4 mt-4">
      <h2 className="font-semibold mb-3">📚 Knowledge base</h2>
      <div className="grid md:grid-cols-2 gap-6">
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-slate-600">Embeddings (search)</h3>
          <p className="text-xs text-slate-400">Turns document text into vectors so the bot can find the right passage for each question.</p>
          <div><label className="text-sm">Provider</label>
            <Select value={ep} onChange={(e) => { set("embed_provider", e.target.value); set("embed_model", ""); set("embed_dimensions", ""); }}>
              <option value="local">Local (on this PC)</option>
              <option value="gemini">Gemini (Google)</option>
              <option value="openai">OpenAI</option>
              <option value="custom">Custom server (OpenAI-compatible)</option>
            </Select>
            <p className="text-xs text-slate-500 mt-1">{EMBED_HELP[ep]}</p>
          </div>
          {ep === "custom" && (
            <div><label className="text-sm">Server URL</label>
              <Input value={form.embed_base_url || ""} onChange={(e) => set("embed_base_url", e.target.value)} placeholder="http://host.docker.internal:11434/v1" />
              <p className="text-xs text-slate-400 mt-1">API key (if the server needs one): API keys section below. {keys.custom_embed_api_key?.set ? "✓ saved" : ""}</p>
            </div>
          )}
          <div><label className="text-sm">Model <span className="text-xs text-slate-400">(empty = {kb.embed_defaults[ep] || "required"})</span></label>
            <Input list="embed-models" value={form.embed_model || ""} onChange={(e) => set("embed_model", e.target.value.trim())} placeholder={kb.embed_defaults[ep] || "model name"} />
            <datalist id="embed-models">{(EMBED_MODELS[ep] || []).map((m) => <option key={m} value={m} />)}</datalist>
          </div>
          {ep !== "local" && (
            <div><label className="text-sm">Vector size <span className="text-xs text-slate-400">(optional, e.g. 768 — smaller is cheaper to store; empty = model default)</span></label>
              <Input type="number" value={form.embed_dimensions || ""} onChange={(e) => set("embed_dimensions", e.target.value)} placeholder="model default" className="max-w-[160px]" />
            </div>
          )}
          {keyFor[ep] && !keys[keyFor[ep]]?.set && <p className="text-xs text-amber-600">Add the {ep} API key in the section below.</p>}
          <div className="text-xs bg-slate-50 rounded p-2">
            Active now: <b>{kb.active_embedder.label}</b>
            {changed && <div className="text-amber-700 mt-1">Unsaved change — click <b>Save changes</b> (top right) first.</div>}
            {kb.documents_to_reindex > 0 && (
              <div className="text-amber-700 mt-1">
                {kb.documents_to_reindex} document(s) were indexed with a different embedder and are not searched until re-indexed.{" "}
                <button className="underline" onClick={reindexAll}>Re-index them now</button>
              </div>
            )}
            {reindex && <div className="text-emerald-700 mt-1">{reindex}</div>}
          </div>
          <div className="flex items-center gap-2">
            <Btn variant="ghost" onClick={runTest} disabled={test?.running || changed}>{test?.running ? "Testing…" : "Test embeddings"}</Btn>
            {test && !test.running && (
              <span className={`text-xs ${test.ok ? "text-emerald-700" : "text-red-700"}`}>
                {test.ok ? `✓ ${test.label} → ${test.dims}-number vectors` : `✗ ${test.error}`}
              </span>
            )}
          </div>
        </div>

        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-slate-600">Document extraction (reading files)</h3>
          <p className="text-xs text-slate-400">How text is read from uploaded PDFs and images. Word, Excel and text files are always read locally.</p>
          <div><label className="text-sm">Provider</label>
            <Select value={xp} onChange={(e) => { set("extract_provider", e.target.value); set("extract_model", ""); }}>
              <option value="local">Local only (free; can't read scans or photos)</option>
              <option value="gemini">Gemini (Google)</option>
              <option value="claude">Claude (Anthropic)</option>
              <option value="openai">GPT (OpenAI)</option>
            </Select>
          </div>
          {xp !== "local" && (
            <>
              <div><label className="text-sm">Model <span className="text-xs text-slate-400">(empty = {kb.extract_defaults[xp]})</span></label>
                <Input list="extract-models" value={form.extract_model || ""} onChange={(e) => set("extract_model", e.target.value.trim())} placeholder={kb.extract_defaults[xp]} />
                <datalist id="extract-models">{(EXTRACT_MODELS[xp] || []).map((m) => <option key={m} value={m} />)}</datalist>
              </div>
              <div><label className="text-sm">Use the AI for</label>
                <Select value={form.extract_mode} onChange={(e) => set("extract_mode", e.target.value)}>
                  <option value="auto">Images and scanned PDFs only (cheaper)</option>
                  <option value="always">Every PDF and image (best for Malayalam PDFs and tables)</option>
                </Select>
              </div>
              {!keys[keyFor[xp]]?.set && <p className="text-xs text-amber-600">Add the {xp} API key in the section below.</p>}
              <p className="text-xs text-slate-400">The file is sent to {xp === "claude" ? "Anthropic" : xp === "gemini" ? "Google" : "OpenAI"}. Each 5 pages is one AI request. Changes apply to the next upload or re-index.</p>
            </>
          )}
        </div>
      </div>
    </Card>
  );
}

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
      setForm({
        llm_provider: d.llm_provider, llm_model: d.llm_model, wa_provider: d.wa_provider, meta_phone_number_id: d.meta_phone_number_id, meta_waba_id: d.meta_waba_id,
        embed_provider: d.kb.embed_provider, embed_model: d.kb.embed_model, embed_dimensions: d.kb.embed_dimensions || "",
        embed_base_url: d.kb.embed_base_url, extract_provider: d.kb.extract_provider, extract_model: d.kb.extract_model,
        extract_mode: d.kb.extract_mode,
      });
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
    try {
      await api.patch("/settings", { values: form });
    } catch (e) {
      return alert(e.message);
    }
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
              <div><label className="text-sm">WhatsApp Business Account ID <span className="text-xs text-slate-400">(for the Templates page)</span></label><Input value={form.meta_waba_id || ""} onChange={(e) => set("meta_waba_id", e.target.value)} /></div>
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

      <KnowledgeBaseSettings kb={s.kb} form={form} set={set} keys={s.keys} />

      <ApiKeys keys={s.keys} onChange={load} />

      <TagEditor initial={s.tags} colors={s.tag_colors} timezone={s.timezone} />
    </Page>
  );
}
