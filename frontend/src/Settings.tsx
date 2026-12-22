import { type FormEvent, useCallback, useEffect, useState } from "react";

import { z } from "zod";
import { amount, checked, currency, emailAddress, role } from "./forms";
import { Empty, Feedback, Loading } from "./ui";

const tabs = ["Organization", "Members", "Approvals", "Privacy", "Reports"] as const;

type Policy = {
  name: string;
  external_ai_enabled: boolean;
  validation_locale: "IN" | "US";
  approval_threshold?: string | null;
  approval_currency?: string;
};
type Member = { email: string; role: string };
type Notice = { id: string; action: string; created_at: string; read_at: string | null };

export function Settings({
  organization,
  token,
  canAdminister,
  canReport,
  onOrganizationNameChange,
}: {
  organization: string;
  token: string;
  canAdminister: boolean;
  canReport: boolean;
  onOrganizationNameChange?: (name: string) => void;
}) {
  const [tab, setTab] = useState<(typeof tabs)[number]>("Organization");
  const [thresholdError, setThresholdError] = useState("");
  const [loading, setLoading] = useState(true);
  const [policy, setPolicy] = useState<Policy>();
  const [members, setMembers] = useState<Member[]>([]);
  const [notifications, setNotifications] = useState<Notice[]>([]);
  const [emailAlerts, setEmailAlerts] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const send = useCallback(
    async (path: string, body?: object, method = "PUT") => {
      const headers = new Headers({ Authorization: `Bearer ${token}` });
      if (body) headers.set("Content-Type", "application/json");
      const response = await fetch(`/api${path}`, {
        method: body ? method : "GET",
        headers,
        body: body ? JSON.stringify(body) : undefined,
      });
      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        throw new Error(typeof result.detail === "string" ? result.detail : "Request failed.");
      }
      return response;
    },
    [token],
  );

  const org = `/organizations/${organization}`;
  const refresh = useCallback(async () => {
    const [preferences, notices] = await Promise.all([
      send("/auth/preferences"),
      send("/notifications"),
    ]);
    setEmailAlerts((await preferences.json()).email_notifications);
    setNotifications(await notices.json());
    if (canAdminister) {
      const [settings, users] = await Promise.all([
        send(`${org}/settings`),
        send(`${org}/members`),
      ]);
      setPolicy(await settings.json());
      setMembers(await users.json());
    }
  }, [canAdminister, org, send]);

  useEffect(() => {
    refresh()
      .catch((problem: Error) => setError(problem.message))
      .finally(() => setLoading(false));
  }, [refresh]);

  async function update(path: string, body: object, method?: string) {
    setMessage("");
    setError("");
    try {
      const response = await send(path, body, method);
      if (path === org + "/settings") {
        const saved = (await response.json()) as Policy;
        onOrganizationNameChange?.(saved.name);
      }
      setMessage("Saved.");
      await refresh();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Request failed.");
    }
  }

  function addMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    try {
      const member = checked(z.object({ email: emailAddress, role }), Object.fromEntries(form));
      void update(org + "/members", member);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Check the membership details.");
    }
  }

  async function download(format: "csv" | "pdf") {
    try {
      const response = await send(`${org}/reports/invoices/${format}`);
      const url = URL.createObjectURL(await response.blob());
      const file = document.createElement("a");
      file.href = url;
      file.download = `invoices.${format}`;
      file.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Report unavailable.");
    }
  }

  function savePolicy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!policy) return;
    const threshold = amount.nullish().safeParse(policy.approval_threshold);
    setThresholdError(threshold.success ? "" : threshold.error.issues[0].message);
    if (!threshold.success) return;
    try {
      const valid = checked(
        z.object({
          name: z.string().trim().min(1, "Enter an organization name.").max(120),
          external_ai_enabled: z.boolean(),
          validation_locale: z.enum(["IN", "US"]),
          approval_threshold: amount.nullish(),
          approval_currency: currency.optional(),
        }),
        policy,
      );
      void update(org + "/settings", valid);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Check the organization settings.");
    }
  }

  return (
    <section>
      <Feedback message={message} error={error} />
      <nav className="tab-strip" aria-label="Settings sections">
        {tabs.map((item) => {
          const blocked =
            item === "Reports" ? !canReport : item !== "Organization" && !canAdminister;
          return (
            <span key={item} title={blocked ? "Your role cannot access this section." : undefined}>
              <button
                disabled={blocked}
                aria-current={tab === item}
                onClick={() => {
                  setTab(item);
                  setError("");
                }}
              >
                {item}
              </button>
            </span>
          );
        })}
      </nav>
      {loading && <Loading label="Loading settings…" />}
      {tab === "Organization" && (
        <div className="split-panels">
          <section className="panel stack">
            <h2>Notifications</h2>
            <label>
              <span>
                <input
                  type="checkbox"
                  checked={emailAlerts}
                  onChange={(event) =>
                    update("/auth/preferences", {
                      email_notifications: event.currentTarget.checked,
                    })
                  }
                />{" "}
                Email me when a document I uploaded is approved or rejected.
              </span>
            </label>
            {notifications.length > 0 && (
              <ul className="document-list">
                {notifications.map((item) => (
                  <li key={item.id}>
                    Document {item.action} · {new Date(item.created_at).toLocaleString()}
                    {!item.read_at && (
                      <button
                        className="secondary"
                        onClick={() => update("/notifications/" + item.id + "/read", {}, "POST")}
                      >
                        Mark read
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {canAdminister && policy && (
            <section className="panel stack">
              <h2>Organization settings</h2>
              <form onSubmit={savePolicy}>
                <label>
                  Name
                  <input
                    value={policy.name}
                    maxLength={120}
                    required
                    onChange={(event) => setPolicy({ ...policy, name: event.currentTarget.value })}
                  />
                </label>
                <label>
                  Invoice date locale
                  <select
                    value={policy.validation_locale}
                    onChange={(event) =>
                      setPolicy({
                        ...policy,
                        validation_locale: event.currentTarget.value as Policy["validation_locale"],
                      })
                    }
                  >
                    <option value="IN">India</option>
                    <option value="US">United States</option>
                  </select>
                </label>
                <button>Save settings</button>
              </form>
            </section>
          )}
        </div>
      )}
      {tab === "Members" && canAdminister && (
        <div className="split-panels">
          <section className="panel stack">
            <h2>Organization members</h2>
            {members.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Email</th>
                      <th>Role</th>
                    </tr>
                  </thead>
                  <tbody>
                    {members.map((member) => (
                      <tr key={member.email}>
                        <td>{member.email}</td>
                        <td>{member.role.replaceAll("_", " ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty title="No members found" />
            )}
          </section>
          <section className="panel stack">
            <h2>Assign a role</h2>
            <form onSubmit={addMember}>
              <label>
                Verified account email
                <input name="email" type="email" required />
              </label>
              <label>
                Role
                <select name="role">
                  <option value="viewer">Viewer</option>
                  <option value="accountant">Accountant</option>
                  <option value="finance_manager">Finance manager</option>
                  <option value="org_admin">Organization administrator</option>
                </select>
              </label>
              <button>Save membership</button>
            </form>
          </section>
        </div>
      )}
      {tab === "Approvals" && policy && (
        <section className="panel stack">
          <h2>Approval policy</h2>
          <form onSubmit={savePolicy}>
            <div className="threshold-field">
              <label htmlFor="approval-threshold">Invoice approval threshold</label>
              <span className="currency-input">
                <span aria-hidden="true">{policy.approval_currency || "INR"}</span>
                <input
                  id="approval-threshold"
                  type="text"
                  inputMode="decimal"
                  pattern="[0-9]{1,16}([.][0-9]{1,2})?"
                  value={policy.approval_threshold ?? ""}
                  aria-invalid={Boolean(thresholdError)}
                  aria-describedby={
                    thresholdError ? "threshold-help threshold-error" : "threshold-help"
                  }
                  onChange={(event) => {
                    setThresholdError("");
                    setPolicy({ ...policy, approval_threshold: event.currentTarget.value || null });
                  }}
                  onBlur={(event) => {
                    const result = amount.nullish().safeParse(event.currentTarget.value || null);
                    setThresholdError(result.success ? "" : result.error.issues[0].message);
                  }}
                />
              </span>
              <small id="threshold-help">
                Invoices above this amount require Finance Manager approval. Leave blank to disable
                the threshold.
              </small>
              {thresholdError && (
                <small id="threshold-error" role="alert">
                  {thresholdError}
                </small>
              )}
            </div>
            {policy.approval_threshold != null && (
              <label>
                Threshold currency
                <input
                  pattern="[A-Z]{3}"
                  maxLength={3}
                  required
                  value={policy.approval_currency ?? "INR"}
                  onChange={(event) =>
                    setPolicy({
                      ...policy,
                      approval_currency: event.currentTarget.value.toUpperCase(),
                    })
                  }
                />
              </label>
            )}
            <button>Save approval policy</button>
          </form>
        </section>
      )}
      {tab === "Privacy" && policy && (
        <section className="panel stack">
          <h2>External AI processing</h2>
          <form onSubmit={savePolicy}>
            <label>
              <span>
                <input
                  type="checkbox"
                  checked={policy.external_ai_enabled}
                  onChange={(event) =>
                    setPolicy({ ...policy, external_ai_enabled: event.currentTarget.checked })
                  }
                />{" "}
                Allow extracted page text to be sent to the configured Gemini provider.
              </span>
            </label>
            <button>Save privacy settings</button>
          </form>
        </section>
      )}
      {tab === "Reports" && canReport && (
        <section className="panel stack">
          <h2>Invoice reports</h2>
          <nav aria-label="Report downloads">
            <button className="secondary" onClick={() => download("csv")}>
              Download CSV
            </button>
            <button className="secondary" onClick={() => download("pdf")}>
              Download PDF
            </button>
          </nav>
        </section>
      )}
    </section>
  );
}
