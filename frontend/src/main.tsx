import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

function App() {
  const [status, setStatus] = useState("Checking connection…");
  useEffect(() => {
    const request = new AbortController();
    fetch("/api/health", { signal: request.signal })
      .then(async (response) => response.ok && (await response.json()).status === "ok")
      .then((online) => setStatus(online ? "API connected" : "API unavailable"))
      .catch(() => {
        if (!request.signal.aborted) setStatus("API unavailable");
      });
    return () => request.abort();
  }, []);

  return (
    <>
      <header>DocuMind AI</header>
      <main>
        <h1>Document processing</h1>
        <p role="status">{status}</p>
      </main>
    </>
  );
}

const root = document.getElementById("root");
if (root) createRoot(root).render(<App />);
