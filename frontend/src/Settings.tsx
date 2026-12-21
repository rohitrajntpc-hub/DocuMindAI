import { type FormEvent, useCallback, useEffect, useState } from "react";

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
}: {
  organization: string;
  token: string;
  canAdminister: boolean;
  canReport: boolean;
}) {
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
    refresh().catch((problem: Error) => setError(problem.message));
  }, [refresh]);

  async function update(path: string, body: object, method?: string) {
    setMessage("");
    setError("");
    try {
      await send(path, body, method);
      setMessage("Saved.");
      await refresh();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Request failed.");
    }
  }

  function addMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void update(`${org}/members`, { email: form.get("email"), role: form.get("role") });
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

  return (
    <section>
      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}
      <h2>Notifications</h2>
      <label>
        <span>
          <input
            type="checkbox"
            checked={emailAlerts}
            onChange={(event) =>
              update("/auth/preferences", { email_notifications: event.currentTarget.checked })
            }
          />
          Email me when a document I uploaded is approved or rejected.
        </span>
      </label>
      {notifications.length > 0 && (
        <ul>
          {notifications.map((notice) => (
            <li key={notice.id}>
              Document {notice.action} · {new Date(notice.created_at).toLocaleString()}
              {!notice.read_at && (
                <button onClick={() => update(`/notifications/${notice.id}/read`, {}, "POST")}>
                  Mark read
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {canReport && (
        <>
          <h2>Invoice reports</h2>
          <nav aria-label="Report downloads">
            <button onClick={() => download("csv")}>Download CSV</button>
            <button onClick={() => download("pdf")}>Download PDF</button>
          </nav>
        </>
      )}
      {canAdminister && policy && (
        <div className="document-layout">
          <section>
            <h2>Organization settings</h2>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void update(`${org}/settings`, policy);
              }}
            >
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
              <label>
                <span>
                  <input
                    type="checkbox"
                    checked={policy.external_ai_enabled}
                    onChange={(event) =>
                      setPolicy({ ...policy, external_ai_enabled: event.currentTarget.checked })
                    }
                  />
                  Allow extracted page text to be sent to the configured Gemini provider.
                </span>
              </label>
              <label>
                Invoice approval threshold
                <input
                  type="text"
                  inputMode="decimal"
                  pattern="[0-9]{1,16}([.][0-9]{1,2})?"
                  value={policy.approval_threshold ?? ""}
                  onChange={(event) =>
                    setPolicy({ ...policy, approval_threshold: event.currentTarget.value || null })
                  }
                />
              </label>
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
              <button>Save settings</button>
            </form>
          </section>
          <section>
            <h2>Organization members</h2>
            <ul>
              {members.map((member) => (
                <li key={member.email}>
                  {member.email} · {member.role.replaceAll("_", " ")}
                </li>
              ))}
            </ul>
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
    </section>
  );
}
