import { useState } from "react";
import { api } from "../api";
import { Btn, Input } from "../ui.jsx";

export default function Login({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const data = await api.login(email.trim(), password);
      onLogin(data);
    } catch (e) {
      setErr(e.message || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100">
      <form onSubmit={submit} className="bg-white rounded-lg shadow p-8 w-96 space-y-4">
        <div className="text-2xl font-semibold text-center">💬 Sales AI</div>
        <p className="text-center text-sm text-slate-500">Control Panel — sign in</p>
        {err && <div className="bg-red-100 text-red-700 text-sm rounded px-3 py-2">{err}</div>}
        <div>
          <label className="text-sm text-slate-600">Email</label>
          <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div>
          <label className="text-sm text-slate-600">Password</label>
          <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </div>
        <Btn type="submit" disabled={busy} className="w-full py-2">
          {busy ? "Signing in…" : "Sign in"}
        </Btn>
      </form>
    </div>
  );
}
