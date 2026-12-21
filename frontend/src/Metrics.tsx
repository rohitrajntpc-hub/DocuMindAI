import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

type Series = { month: string; uploaded: number; approved: number };
type Analytics = {
  statuses: Record<string, number>;
  total_uploaded: number;
  processed: number;
  duplicate_warnings: number;
  total_by_currency: Record<string, string>;
  processing_seconds: number | null;
  monthly: Series[];
};
type AuditEntry = {
  actor_id: string;
  action: string;
  target_id: string | null;
  created_at: string;
};

export function Metrics({
  organization,
  token,
  section,
}: {
  organization: string;
  token: string;
  section: "analytics" | "audit";
}) {
  const [analytics, setAnalytics] = useState<Analytics>();
  const [events, setEvents] = useState<AuditEntry[]>();
  const [filter, setFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const parameters =
      section === "audit"
        ? new URLSearchParams({
            limit: "25",
            offset: String(offset),
            ...(filter ? { action: filter } : {}),
          })
        : undefined;
    setError("");
    setEvents(undefined);
    setAnalytics(undefined);
    fetch(`/api/organizations/${organization}/${section}${parameters ? `?${parameters}` : ""}`, {
      signal: controller.signal,
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Unable to load this view.");
        const result = await response.json();
        if (!controller.signal.aborted) {
          if (section === "audit") setEvents(result);
          else setAnalytics(result);
        }
      })
      .catch((problem: Error) => {
        if (!controller.signal.aborted) setError(problem.message);
      });
    return () => controller.abort();
  }, [organization, section, token, filter, offset]);

  if (error) return <p role="alert">{error}</p>;

  if (section === "audit")
    return (
      <section>
        <h2>Audit log</h2>
        <label>
          Action
          <input
            type="search"
            placeholder="review.approved"
            value={filter}
            onChange={(event) => {
              setFilter(event.currentTarget.value);
              setOffset(0);
            }}
          />
        </label>
        {!events && <p>Loading audit entries…</p>}
        {events?.length === 0 && <p>No audit entries found.</p>}
        {events && events.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Action</th>
                <th>Actor ID</th>
                <th>Target ID</th>
              </tr>
            </thead>
            <tbody>
              {events.map((event, index) => (
                <tr key={`${event.created_at}-${index}`}>
                  <td>{new Date(event.created_at).toLocaleString()}</td>
                  <td>{event.action}</td>
                  <td>{event.actor_id}</td>
                  <td>{event.target_id ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <nav aria-label="Audit pages">
          <button disabled={offset === 0} onClick={() => setOffset(offset - 25)}>
            Previous
          </button>
          <button disabled={events?.length !== 25} onClick={() => setOffset(offset + 25)}>
            Next
          </button>
        </nav>
      </section>
    );

  if (!analytics) return <p>Loading analytics…</p>;
  const status = analytics.statuses;
  const cards = [
    ["Uploaded", analytics.total_uploaded],
    ["Processed", analytics.processed],
    ["Awaiting review", status.needs_review ?? 0],
    ["Failed", status.failed ?? 0],
    ["Approved", status.approved ?? 0],
    ["Rejected", status.rejected ?? 0],
    ["Duplicate warnings", analytics.duplicate_warnings],
    [
      "Mean processing time",
      analytics.processing_seconds === null ? "—" : `${analytics.processing_seconds.toFixed(1)} s`,
    ],
  ] as const;
  return (
    <section>
      <h2>Document analytics</h2>
      <dl className="metrics-grid">
        {cards.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {Object.entries(analytics.total_by_currency).length > 0 && (
        <>
          <h3>Invoice value</h3>
          <dl>
            {Object.entries(analytics.total_by_currency).map(([currency, amount]) => (
              <div key={currency}>
                <dt>{currency}</dt>
                <dd>{amount}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <h3>Monthly activity</h3>
      <ResponsiveContainer width="100%" height={270}>
        <BarChart data={analytics.monthly} accessibilityLayer>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="month" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Legend />
          <Bar dataKey="uploaded" name="Uploaded" fill="#203a76" />
          <Bar dataKey="approved" name="Approved" fill="#21856f" />
        </BarChart>
      </ResponsiveContainer>
    </section>
  );
}
