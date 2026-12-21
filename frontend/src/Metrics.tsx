import { useEffect, useState } from "react";
import { Activity, type AnalyticsData } from "./Dashboard";
import { Empty, Loading } from "./ui";

type Analytics = AnalyticsData & {
  total_by_currency: Record<string, string>;
  processing_seconds: number | null;
};
type AuditEntry = {
  actor_id: string;
  action: string;
  target_id: string | null;
  created_at: string;
};
const knownActions = [
  "organization.created",
  "organization.updated",
  "membership.changed",
  "document.uploaded",
  "document.deleted",
  "review.edited",
  "review.confirmed",
  "review.approved",
  "review.rejected",
  "goods_receipts.imported",
];
const PAGE_SIZE = 25;

export function Metrics({
  organization,
  token,
  section,
  organizationName,
  user,
}: {
  organization: string;
  token: string;
  section: "analytics" | "audit";
  organizationName?: string;
  user?: { id?: string; email: string };
}) {
  const [analytics, setAnalytics] = useState<Analytics>();
  const [hasMore, setHasMore] = useState(false);
  const [events, setEvents] = useState<AuditEntry[]>();
  const [targets, setTargets] = useState<Record<string, string>>({});
  const [actions, setActions] = useState(knownActions);
  const [filter, setFilter] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const get = async (path: string) => {
      const response = await fetch("/api/organizations/" + organization + path, {
        headers: { Authorization: "Bearer " + token },
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Unable to load this view.");
      return response.json();
    };
    setError("");
    setEvents(undefined);
    setAnalytics(undefined);
    async function load() {
      if (section === "analytics") {
        const data = await get("/analytics");
        if (!controller.signal.aborted) setAnalytics(data);
        return;
      }
      const readPage = (limit: number, start: number): Promise<AuditEntry[]> => {
        const params = new URLSearchParams({ limit: String(limit), offset: String(start) });
        if (filter) params.set("action", filter);
        return get("/audit?" + params);
      };
      let data: AuditEntry[];
      if (!from && !to) {
        data = await readPage(PAGE_SIZE + 1, offset);
      } else {
        const filtered: AuditEntry[] = [];
        const batchSize = 100;
        for (let start = 0; !controller.signal.aborted; start += batchSize) {
          const batch = await readPage(batchSize, start);
          filtered.push(
            ...batch.filter((event) => {
              const date = event.created_at.slice(0, 10);
              return (!from || date >= from) && (!to || date <= to);
            }),
          );
          if (
            filtered.length > offset + PAGE_SIZE ||
            batch.length < batchSize ||
            (from && batch[batch.length - 1].created_at.slice(0, 10) < from)
          )
            break;
        }
        data = filtered.slice(offset);
      }
      if (controller.signal.aborted) return;
      setHasMore(data.length > PAGE_SIZE);
      data = data.slice(0, PAGE_SIZE);
      setEvents(data);
      setActions((current) =>
        [...new Set([...current, ...data.map((event) => event.action)])].sort(),
      );
      const ids = new Set(
        data
          .filter((entry) => /^(review|document)\./.test(entry.action))
          .map((entry) => entry.target_id),
      );
      const titles = await Promise.all(
        [...ids].filter(Boolean).map(async (id) => {
          try {
            const document = await get("/documents/" + id);
            return [id, document.title] as const;
          } catch {
            return [id, undefined] as const;
          }
        }),
      );
      if (!controller.signal.aborted)
        setTargets(Object.fromEntries(titles.filter((entry) => typeof entry[1] === "string")));
    }
    load().catch((problem: Error) => {
      if (!controller.signal.aborted) setError(problem.message);
    });
    return () => controller.abort();
  }, [organization, section, token, filter, offset, from, to]);

  if (error) return <p role="alert">{error}</p>;
  if (section === "audit") {
    const visible = events;
    return (
      <section className="panel">
        <div className="filters">
          <label>
            Action
            <select
              value={filter}
              onChange={(event) => {
                setFilter(event.currentTarget.value);
                setOffset(0);
              }}
            >
              <option value="">All actions</option>
              {actions.map((action) => (
                <option key={action} value={action}>
                  {action.replaceAll(".", " ").replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
          <label>
            From (UTC)
            <input
              type="date"
              value={from}
              max={to || undefined}
              onChange={(event) => {
                setFrom(event.currentTarget.value);
                setOffset(0);
              }}
            />
          </label>
          <label>
            To (UTC)
            <input
              type="date"
              value={to}
              min={from || undefined}
              onChange={(event) => {
                setTo(event.currentTarget.value);
                setOffset(0);
              }}
            />
          </label>
          {(from || to) && (
            <button
              className="secondary"
              onClick={() => {
                setFrom("");
                setTo("");
                setOffset(0);
              }}
            >
              Clear dates
            </button>
          )}
        </div>
        {!events && <Loading label="Loading audit entries…" />}
        {visible?.length === 0 && <Empty icon="audit" title="No audit entries found." />}
        {!!visible?.length && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Action</th>
                  <th>Actor</th>
                  <th>Target</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((event, index) => (
                  <tr key={event.created_at + index}>
                    <td>{new Date(event.created_at).toLocaleString()}</td>
                    <td>{event.action}</td>
                    <td>
                      {user && event.actor_id === user.id ? user.email : "Identity unavailable"}
                    </td>
                    <td>
                      {event.target_id === organization
                        ? (organizationName ?? "Organization")
                        : event.target_id
                          ? (targets[event.target_id] ?? "Record unavailable")
                          : "—"}
                    </td>
                    <td>
                      <details>
                        <summary>View event</summary>
                        <small>
                          Recorded at {new Date(event.created_at).toISOString()}. Field changes are
                          unavailable.
                        </small>
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <nav aria-label="Audit pages">
          <button disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>
            Previous
          </button>
          <button disabled={!events || !hasMore} onClick={() => setOffset(offset + PAGE_SIZE)}>
            Next
          </button>
        </nav>
      </section>
    );
  }
  if (!analytics) return <Loading label="Loading analytics…" />;
  const cards = [
    ["Uploaded", analytics.total_uploaded],
    ["Processed", analytics.processed],
    ["Awaiting review", analytics.statuses.needs_review ?? 0],
    ["Failed", analytics.statuses.failed ?? 0],
    ["Approved", analytics.statuses.approved ?? 0],
    ["Rejected", analytics.statuses.rejected ?? 0],
    ["Duplicate warnings", analytics.duplicate_warnings],
    [
      "Mean processing time",
      analytics.processing_seconds === null ? "—" : analytics.processing_seconds.toFixed(1) + " s",
    ],
  ] as const;
  return (
    <section className="stack">
      <div className="panel">
        <h2>Document analytics</h2>
        <dl className="metrics-grid">
          {cards.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      </div>
      {Object.entries(analytics.total_by_currency).length > 0 && (
        <div className="panel">
          <h2>Invoice value</h2>
          <dl className="risk-summary">
            {Object.entries(analytics.total_by_currency).map(([currency, amount]) => (
              <div key={currency}>
                <dt>{currency}</dt>
                <dd>{amount}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      <div className="panel">
        <h2>Monthly activity</h2>
        <Activity data={analytics.monthly} />
      </div>
    </section>
  );
}
