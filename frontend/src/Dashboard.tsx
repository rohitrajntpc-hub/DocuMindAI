import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge, Empty, Icon, Loading } from "./ui";

type Month = { month: string; uploaded: number; approved: number };
export type AnalyticsData = {
  statuses: Record<string, number>;
  total_uploaded: number;
  processed: number;
  duplicate_warnings: number;
  provider_fallbacks?: Record<string, number>;
  monthly: Month[];
};
export type DocumentRow = {
  id: string;
  title: string;
  status: string;
  created_at?: string;
  risk_level?: "low" | "medium" | "high" | null;
};

export function Activity({ data }: { data: Month[] }) {
  if (!data.some(({ uploaded, approved }) => uploaded || approved))
    return (
      <Empty icon="analytics" title="No data yet">
        <small>Activity appears after the first upload.</small>
      </Empty>
    );
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height={230}>
        <AreaChart data={data} accessibilityLayer margin={{ right: 8, bottom: 26, left: 4 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis
            dataKey="month"
            tick={{ fill: "var(--muted)", fontSize: 11 }}
            label={{ value: "Month", position: "insideBottom", offset: -16, fill: "var(--muted)" }}
          />
          <YAxis
            allowDecimals={false}
            width={48}
            tick={{ fill: "var(--muted)", fontSize: 11 }}
            label={{ value: "Documents", angle: -90, position: "insideLeft", fill: "var(--muted)" }}
          />
          <Tooltip
            contentStyle={{
              background: "var(--panel)",
              border: "1px solid var(--line)",
              color: "var(--text)",
            }}
          />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="uploaded"
            name="Uploaded"
            stroke="var(--accent)"
            fill="var(--accent-soft)"
          />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="approved"
            name="Approved"
            stroke="var(--good)"
            fill="transparent"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Dashboard({
  organization,
  token,
  onOpen,
  onDocuments,
}: {
  organization: string;
  token: string;
  onOpen: (document: DocumentRow) => void;
  onDocuments: () => void;
}) {
  const [data, setData] = useState<{ analytics: AnalyticsData; documents: DocumentRow[] }>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    const get = async (path: string) => {
      const response = await fetch("/api/organizations/" + organization + path, {
        headers: { Authorization: "Bearer " + token },
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Could not load the dashboard.");
      return response.json();
    };
    Promise.all([get("/analytics"), get("/documents?limit=100")])
      .then(([analytics, page]) => {
        if (!controller.signal.aborted) setData({ analytics, documents: page.items });
      })
      .catch((problem: Error) => {
        if (!controller.signal.aborted) setError(problem.message);
      });
    return () => controller.abort();
  }, [organization, token]);

  if (error) return <p role="alert">{error}</p>;
  if (!data) return <Loading label="Loading dashboard…" />;
  const { analytics, documents } = data;
  const tally = documents.reduce(
    (counts, document) => {
      if (document.risk_level) counts[document.risk_level]++;
      return counts;
    },
    { low: 0, medium: 0, high: 0 },
  );
  const cards = [
    ["Total documents", analytics.total_uploaded, "documents"],
    ["Processed", analytics.processed, "analytics"],
    ["Awaiting approval", analytics.statuses.confirmed ?? 0, "approvals"],
    ["Duplicate warnings", analytics.duplicate_warnings, "audit"],
  ] as const;

  return (
    <div className="dashboard-flow">
      <dl className="metrics-grid">
        {cards.map(([label, value, icon]) => (
          <div key={label}>
            <dt>
              {label}
              <span className="metric-icon">
                <Icon name={icon} />
              </span>
            </dt>
            <dd>{value.toLocaleString()}</dd>
          </div>
        ))}
      </dl>
      <div className="dashboard-grid">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Document activity</h2>
              <p>Uploads and approvals over the last six months</p>
            </div>
            <span className="period">Last 6 months</span>
          </div>
          <Activity data={analytics.monthly} />
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Risk summary</h2>
              <p>Up to 100 most recent documents</p>
            </div>
            <Icon name="approvals" />
          </div>
          <dl className="risk-summary">
            {Object.entries(tally)
              .reverse()
              .map(([risk, count]) => (
                <div key={risk}>
                  <dt>
                    <Badge value={risk} risk />
                  </dt>
                  <dd>{count}</dd>
                </div>
              ))}
          </dl>
        </section>
      </div>
      {analytics.provider_fallbacks && Object.keys(analytics.provider_fallbacks).length > 0 && (
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Local extraction reasons</h2>
              <p>Latest processed version per document</p>
            </div>
          </div>
          <dl className="risk-summary">
            {Object.entries(analytics.provider_fallbacks).sort().map(([reason, count]) => (
              <div key={reason}>
                <dt>{reason.replace(/^provider_/, "").replaceAll("_", " ")}</dt>
                <dd>{count}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Recent documents</h2>
            <p>Latest uploads in this workspace</p>
          </div>
          <button className="secondary" onClick={onDocuments}>
            View all
          </button>
        </div>
        {documents.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Status</th>
                  <th>Risk</th>
                </tr>
              </thead>
              <tbody>
                {documents.slice(0, 5).map((document) => (
                  <tr key={document.id}>
                    <td>
                      <button className="document-link" onClick={() => onOpen(document)}>
                        {document.title}
                      </button>
                    </td>
                    <td>
                      <Badge value={document.status} />
                    </td>
                    <td>
                      <Badge value={document.risk_level} risk />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty title="No documents uploaded">
            <button className="secondary" onClick={onDocuments}>
              Go to Documents
            </button>
          </Empty>
        )}
      </section>
    </div>
  );
}
