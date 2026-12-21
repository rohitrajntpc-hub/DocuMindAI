import { type FormEvent, useCallback, useEffect, useState } from "react";

import { z } from "zod";
import { checked } from "./forms";
import { Feedback, Loading } from "./ui";

type Evidence = { page: number; snippet: string; confidence: number };
type Field = { value?: string; evidence?: Evidence };
type History = { actor_id: string; action: string; message: string | null; created_at: string };
type Result = {
  status: string;
  fields: Record<string, Field | null>;
  history: History[];
  requires_accountant_submission?: boolean;
  requires_finance_approval?: boolean;
};
type Issue = { code: string; field: string; reason: string; severity: string };
type Findings = {
  issues: Issue[];
  duplicates: { reason: string; confidence: string }[];
  risk?: { level: "low" | "medium" | "high"; reasons: string[] } | null;
};

export function Review({
  documentPath,
  token,
  canEdit,
  canApprove,
  actorRole,
  updated,
}: {
  documentPath: string;
  token: string;
  canEdit: boolean;
  canApprove: boolean;
  actorRole: string;
  updated: () => void;
}) {
  const [result, setResult] = useState<Result>();
  const [findings, setFindings] = useState<Findings>();
  const [changes, setChanges] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("");
  const [working, setWorking] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const api = useCallback(
    async <T,>(path: string, method = "GET", data?: object): Promise<T> => {
      const headers = new Headers({ Authorization: `Bearer ${token}` });
      if (data) headers.set("Content-Type", "application/json");
      const response = await fetch(`${documentPath}${path}`, {
        method,
        headers,
        body: data ? JSON.stringify(data) : undefined,
      });
      const json = await response.json();
      if (!response.ok)
        throw new Error(typeof json.detail === "string" ? json.detail : "Review request failed.");
      return json;
    },
    [documentPath, token],
  );

  const refresh = useCallback(
    async (active: () => boolean) => {
      try {
        const [review, checks] = await Promise.all([
          api<Result>("/review"),
          api<Findings>("/findings"),
        ]);
        if (active()) {
          setResult(review);
          setFindings(checks);
        }
      } catch (problem) {
        if (active()) setError(problem instanceof Error ? problem.message : "Review unavailable.");
      }
    },
    [api],
  );

  useEffect(() => {
    let active = true;
    setResult(undefined);
    setChanges({});
    setMessage("");
    setError("");
    void refresh(() => active);
    return () => {
      active = false;
    };
  }, [refresh]);

  async function act(path: string, data?: object, method = "POST") {
    setWorking(true);
    setNotice("");
    setError("");
    try {
      const response = await api<Result>(`/review${path}`, method, data);
      setResult(response);
      setChanges({});
      setMessage("");
      setFindings(await api<Findings>("/findings"));
      updated();
      setNotice("Review updated.");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Review request failed.");
    } finally {
      setWorking(false);
    }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(
      Object.entries(changes).map(([name, value]) => [name, value.trim() || null]),
    );
    try {
      void act(
        "/fields",
        { fields: checked(z.record(z.string(), z.string().max(250).nullable()), fields) },
        "PUT",
      );
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Check the corrected fields.");
    }
  }

  const editable = canEdit && (result?.status === "needs_review" || result?.status === "confirmed");
  const canSubmit = !result?.requires_accountant_submission || actorRole === "accountant";
  const canFinalize =
    canApprove && (!result?.requires_finance_approval || actorRole === "finance_manager");
  return (
    <section aria-label="Document review">
      <h3>Review</h3>
      {findings?.risk && (
        <>
          <strong className={`risk-badge risk-${findings.risk.level}`}>
            Risk: {findings.risk.level}
          </strong>
          {findings.risk.reasons.length > 0 && (
            <ul aria-label="Risk reasons">
              {findings.risk.reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          )}
        </>
      )}
      <Feedback message={notice} error={error} />
      {!result && !error && <Loading label="Loading review…" />}
      {findings?.issues.length ? (
        <ul>
          {findings.issues.map((issue, index) => (
            <li key={`${issue.code}-${index}`}>
              <strong>{issue.field.replaceAll("_", " ")}</strong> · {issue.reason}
            </li>
          ))}
        </ul>
      ) : null}
      {findings?.duplicates.length ? (
        <ul>
          {findings.duplicates.map((match, index) => (
            <li key={index}>
              Duplicate warning · {match.reason} ({Math.round(Number(match.confidence) * 100)}%)
            </li>
          ))}
        </ul>
      ) : null}
      {result && (
        <>
          <p>Status · {result.status.replaceAll("_", " ")}</p>
          {result.status === "needs_review" && !canSubmit && (
            <p>An Accountant must submit this invoice.</p>
          )}
          {result.status === "confirmed" && result.requires_finance_approval && (
            <p>Finance Manager approval required.</p>
          )}
          <form onSubmit={save}>
            {Object.entries(result.fields)
              .filter(([key]) => key !== "line_items")
              .map(([key, value]) => (
                <label key={key}>
                  {key.replaceAll("_", " ")}
                  <input
                    readOnly={!editable}
                    maxLength={250}
                    value={changes[key] ?? value?.value ?? ""}
                    onChange={(event) => {
                      const next = event.currentTarget.value;
                      setChanges((state) => ({ ...state, [key]: next }));
                    }}
                  />
                  {value?.evidence && (
                    <small>
                      {value.evidence.snippet} · page {value.evidence.page}
                      <span className="badge">
                        Confidence {Math.round(value.evidence.confidence * 100)}%
                      </span>
                    </small>
                  )}
                </label>
              ))}
            {editable && (
              <button disabled={working || !Object.keys(changes).length}>Save corrections</button>
            )}
          </form>
          {(canEdit || canApprove) && (
            <>
              <label>
                Comment or decision reason
                <textarea
                  value={message}
                  maxLength={2000}
                  onChange={(event) => setMessage(event.currentTarget.value)}
                />
              </label>
              <nav aria-label="Review actions">
                {canEdit && (
                  <button
                    title={!message.trim() ? "Enter a comment or reason first." : undefined}
                    disabled={working || !message.trim()}
                    onClick={() => act("/comments", { message })}
                  >
                    Comment
                  </button>
                )}
                {editable && canSubmit && result.status === "needs_review" && (
                  <button
                    key="confirm"
                    title={
                      Object.keys(changes).length ? "Save changes before confirming." : undefined
                    }
                    disabled={working || !!Object.keys(changes).length}
                    onClick={() => act("/confirm")}
                  >
                    Confirm
                  </button>
                )}
                {canFinalize && result.status === "confirmed" && (
                  <button
                    key="approve"
                    disabled={working}
                    onClick={() =>
                      act("/decision", { action: "approve", message: message.trim() || null })
                    }
                  >
                    Approve
                  </button>
                )}
                {canApprove && ["needs_review", "confirmed", "failed"].includes(result.status) && (
                  <button
                    title={!message.trim() ? "Enter a comment or reason first." : undefined}
                    disabled={working || !message.trim()}
                    onClick={() => act("/decision", { action: "reject", message })}
                  >
                    Reject
                  </button>
                )}
                {canEdit && !["queued", "processing", "approved"].includes(result.status) && (
                  <button disabled={working} onClick={() => act("/reprocess")}>
                    Reprocess
                  </button>
                )}
              </nav>
            </>
          )}
          {result.history.length > 0 && (
            <>
              <h4>Review history</h4>
              <ul>
                {result.history.map((entry, index) => (
                  <li key={index}>
                    {entry.action} · {new Date(entry.created_at).toLocaleString()}
                    {entry.message && <> · {entry.message}</>}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </section>
  );
}
