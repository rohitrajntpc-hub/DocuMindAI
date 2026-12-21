import { useEffect, useState, type ReactNode } from "react";

export const routes = {
  dashboard: [
    "Dashboard",
    "Track document intake, approvals, and invoice risk across your workspace.",
  ],
  documents: ["Documents", "Upload invoices and track them from extraction through review."],
  approvals: ["Approval Center", "Review confirmed invoices and record an approval or rejection."],
  invoices: ["Invoices", "Browse extracted invoice records and open the source documents."],
  purchasing: ["Purchasing", "Manage vendors, purchase orders, and goods receipts."],
  analytics: ["Analytics", "Monitor processing activity, invoice value, and monthly trends."],
  audit: ["Audit Log", "Browse recorded activity for this organization."],
  settings: ["Settings", "Manage workspace policies, access, and personal preferences."],
} as const;
export type Route = keyof typeof routes;

const icons: Record<string, string> = {
  dashboard: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  documents: "M6 3h8l4 4v14H6z M14 3v5h5 M9 12h6 M9 16h6",
  approvals: "M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z M8 12l3 3 5-6",
  invoices: "M5 3h14v18l-3-2-4 2-4-2-3 2z M8 8h8 M8 12h8 M8 16h4",
  purchasing: "M4 7h16v13H4z M3 4h18v3H3z M9 11h6",
  analytics: "M4 4v16h16 M8 16v-4 M12 16V7 M16 16v-7 M20 16V5",
  audit: "M8 4h12v16H4V8z M8 4v4H4 M8 12h8 M8 16h8",
  settings: "M4 6h16 M4 12h16 M4 18h16 M8 4v4 M16 10v4 M10 16v4",
  upload: "M12 16V4 M8 8l4-4 4 4 M4 16v4h16v-4",
  menu: "M4 6h16 M4 12h16 M4 18h16",
  brand: "M4 7l8-4 8 4-8 4z M4 12l8 4 8-4 M4 17l8 4 8-4",
  theme:
    "M12 4v2 M12 18v2 M4 12h2 M18 12h2 M6 6l1 1 M17 17l1 1 M6 18l1-1 M17 7l1-1 M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
};

export function Icon({ name }: { name: string }) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={icons[name] ?? icons.documents} />
    </svg>
  );
}

export function Brand() {
  return (
    <a className="brand" href="/">
      <span className="brand-icon">
        <Icon name="brand" />
      </span>
      DocuMind <span className="brand-ai">AI</span>
    </a>
  );
}

export function Badge({ value, risk = false }: { value?: string | null; risk?: boolean }) {
  if (!value)
    return (
      <span className="muted" aria-label="Unavailable">
        —
      </span>
    );
  return (
    <span className={risk ? "risk-badge risk-" + value : "badge badge-" + value}>
      {risk ? "Risk: " : ""}
      {value.replaceAll("_", " ")}
    </span>
  );
}

export function Empty({
  icon = "documents",
  title,
  children,
}: {
  icon?: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <span className="empty-icon">
        <Icon name={icon} />
      </span>
      <p>{title}</p>
      {children}
    </div>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <div role="status" className="loading">
      <span>{label}</span>
      <div aria-hidden="true" className="skeleton" />
      <div aria-hidden="true" className="skeleton" />
    </div>
  );
}

export function Feedback({ message, error }: { message?: string; error?: string }) {
  return (
    <div className="toast-stack">
      {message && (
        <p className="toast" role="status">
          {message}
        </p>
      )}
      {error && (
        <p className="toast toast-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export function ThemeControl() {
  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem("documind.theme");
    return saved === "light" || saved === "dark" ? saved : "system";
  });
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("documind.theme", theme);
  }, [theme]);
  return (
    <label className="theme-control">
      <Icon name="theme" />
      <select
        aria-label="Color theme"
        value={theme}
        onChange={(event) => setTheme(event.currentTarget.value)}
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </label>
  );
}
