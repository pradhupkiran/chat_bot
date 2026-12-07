import { useEffect, useState } from "react";
import { api } from "./api";

export function Page({ title, actions, children }) {
  return (
    <div>
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-2xl font-semibold text-slate-800">{title}</h1>
        <div className="flex gap-2">{actions}</div>
      </div>
      {children}
    </div>
  );
}

export function Card({ children, className = "" }) {
  return <div className={`bg-white rounded-lg shadow-sm border border-slate-200 ${className}`}>{children}</div>;
}

export function Btn({ children, variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-emerald-600 hover:bg-emerald-700 text-white",
    ghost: "bg-slate-100 hover:bg-slate-200 text-slate-700",
    danger: "bg-red-600 hover:bg-red-700 text-white",
  };
  return (
    <button className={`px-3 py-1.5 rounded text-sm font-medium disabled:opacity-50 ${styles[variant]} ${className}`} {...props}>
      {children}
    </button>
  );
}

export function Input(props) {
  return <input {...props} className={`border border-slate-300 rounded px-3 py-1.5 text-sm w-full ${props.className || ""}`} />;
}

export function Select({ children, ...props }) {
  return (
    <select {...props} className={`border border-slate-300 rounded px-3 py-1.5 text-sm w-full bg-white ${props.className || ""}`}>
      {children}
    </select>
  );
}

export function Textarea(props) {
  return <textarea {...props} className={`border border-slate-300 rounded px-3 py-1.5 text-sm w-full ${props.className || ""}`} />;
}

export function Badge({ children, color = "slate" }) {
  const map = {
    slate: "bg-slate-100 text-slate-700",
    green: "bg-emerald-100 text-emerald-700",
    red: "bg-red-100 text-red-700",
    amber: "bg-amber-100 text-amber-700",
    blue: "bg-blue-100 text-blue-700",
  };
  return <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${map[color]}`}>{children}</span>;
}

// ---- reply tags (editable in Settings; loaded once from /api/tags) ----
let tagCache = null;
let tagPromise = null;
const tagListeners = new Set();

export function reloadTags() {
  tagPromise = api.get("/tags").then((t) => {
    tagCache = t;
    tagListeners.forEach((fn) => fn(t));
    return t;
  });
  return tagPromise;
}

export function useTags() {
  const [tags, setTags] = useState(tagCache || []);
  useEffect(() => {
    tagListeners.add(setTags);
    if (!tagCache && !tagPromise) reloadTags().catch(() => {});
    else if (tagCache) setTags(tagCache);
    return () => tagListeners.delete(setTags);
  }, []);
  return tags;
}

export function tagInfo(tags, name) {
  return tags.find((t) => t.name === name) || { name, label: name, color: "slate" };
}

export function TagBadge({ tags, tag }) {
  if (!tag) return <span>—</span>;
  const t = tagInfo(tags, tag);
  return <Badge color={t.color}>{t.label || tag}</Badge>;
}
