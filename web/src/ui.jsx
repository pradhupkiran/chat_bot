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

export const TAG_LABELS = {
  interested: "🔥 Interested",
  demo_requested: "📅 Demo requested",
  call_back_later: "⏰ Call back later",
  not_interested: "🚫 Not interested",
  complaint: "⚠️ Complaint",
};

export function tagColor(tag) {
  return (
    { interested: "green", demo_requested: "blue", call_back_later: "amber", not_interested: "slate", complaint: "red" }[tag] ||
    "slate"
  );
}
