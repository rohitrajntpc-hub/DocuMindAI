import { useState } from "react";

export function Matching({
  organization,
  document,
  token,
}: {
  organization: string;
  document: string;
  token: string;
}) {
  const [result, setResult] = useState<string[]>();
  const [state, setState] = useState<"idle" | "loading" | "error">("idle");

  async function match() {
    setState("loading");
    setResult(undefined);
    try {
      const response = await fetch(
        `/api/organizations/${organization}/purchasing/matches/${document}`,
        {
          headers: { Authorization: `Bearer ${token}` },
        },
      );
      if (!response.ok) throw new Error("Match report unavailable");
      const body = await response.json();
      setResult(body.discrepancies);
      setState("idle");
    } catch {
      setState("error");
    }
  }

  return (
    <section>
      <h3>Purchase order match</h3>
      <button onClick={match} disabled={state === "loading"}>
        {state === "loading" ? "Checking…" : "Check three-way match"}
      </button>
      {state === "error" && <p role="alert">Could not load the purchase order match.</p>}
      {result?.length === 0 && <p>No discrepancies found.</p>}
      {result && result.length > 0 && (
        <ul>
          {result.map((warning, index) => (
            <li key={index}>{warning}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
