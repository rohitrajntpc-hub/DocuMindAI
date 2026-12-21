import { type ChangeEvent, type DragEvent, useCallback, useEffect, useRef, useState } from "react";

import { Review } from "./Review";
import { Metrics } from "./Metrics";
import { Purchasing } from "./Purchasing";
import { Matching } from "./Matching";
import { Invoices } from "./Invoices";
import { Settings } from "./Settings";

export type Organization = { id: string; name: string; role: string };
type DocumentRecord = {
  id: string;
  title: string;
  status: string;
  risk_level?: "low" | "medium" | "high" | null;
};
type Extracted = {
  status: string;
  provider: string | null;
  document_type: string | null;
  outcome: string | null;
  fields: Record<
    string,
    { value?: string; evidence?: { page: number; snippet: string } } | null
  > | null;
};
type Version = { number: number; original_name: string; mime_type: string; size: number };
type Page = { items: DocumentRecord[]; total: number };

const PAGE_SIZE = 25;

export function Documents({
  organizations,
  token,
}: {
  organizations: Organization[];
  token: string;
}) {
  const [selected, setSelected] = useState(organizations[0]?.id ?? "");
  const organization = organizations.find((org) => org.id === selected);
  const [query, setQuery] = useState("");
  const [view, setView] = useState<
    "documents" | "approvals" | "invoices" | "analytics" | "audit" | "purchasing" | "settings"
  >("documents");
  const [statusFilter, setStatusFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [results, setResults] = useState<Page>();
  const [listError, setListError] = useState("");
  const [active, setActive] = useState<DocumentRecord>();
  const [versions, setVersions] = useState<Version[]>([]);
  const [extraction, setExtraction] = useState<Extracted>();
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const preview = useRef<string>(undefined);
  const pendingPreview = useRef<AbortController>();
  const [imagePreview, setImagePreview] = useState<{ url: string; mime: string }>();
  const approvalQueue = view === "approvals";
  const showDocuments = approvalQueue || view === "documents";
  const canApprove = ["org_admin", "finance_manager", "super_admin"].includes(
    organization?.role ?? "",
  );
  const path = `/api/organizations/${selected}/documents`;
  const canUpload =
    organization && ["org_admin", "accountant", "super_admin"].includes(organization.role);
  const canDelete = organization && ["org_admin", "super_admin"].includes(organization.role);

  const call = useCallback(
    async (url: string, init?: RequestInit) => {
      const headers = new Headers(init?.headers);
      headers.set("Authorization", `Bearer ${token}`);
      const response = await fetch(url, { ...init, headers });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(typeof data.detail === "string" ? data.detail : "Document request failed.");
      }
      return response;
    },
    [token],
  );

  const clearPreview = useCallback(() => {
    pendingPreview.current?.abort();
    pendingPreview.current = undefined;
    if (preview.current) URL.revokeObjectURL(preview.current);
    preview.current = undefined;
    setImagePreview(undefined);
  }, []);

  useEffect(
    () => () => {
      pendingPreview.current?.abort();
      if (preview.current) URL.revokeObjectURL(preview.current);
    },
    [],
  );

  useEffect(() => {
    if (!selected || !showDocuments) return;
    const controller = new AbortController();
    setResults(undefined);
    setListError("");
    const params = new URLSearchParams({
      q: query,
      status: approvalQueue ? "confirmed" : statusFilter,
      limit: String(PAGE_SIZE),
      offset: String(offset),
    });
    call(`${path}?${params}`, { signal: controller.signal })
      .then((response) => response.json())
      .then((page: Page) => {
        if (!controller.signal.aborted) setResults(page);
      })
      .catch((problem: Error) => {
        if (!controller.signal.aborted) setListError(problem.message);
      });
    return () => controller.abort();
  }, [call, path, selected, query, statusFilter, offset, revision, approvalQueue, showDocuments]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setVersions([]);
    call(`${path}/${active.id}/versions`, { signal: controller.signal })
      .then((response) => response.json())
      .then((list: Version[]) => {
        if (!controller.signal.aborted) setVersions(list);
      })
      .catch((problem: Error) => {
        if (!controller.signal.aborted) setError(problem.message);
      });
    return () => controller.abort();
  }, [active, call, path, revision]);

  useEffect(() => setExtraction(undefined), [active?.id]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    let timer: number | undefined;
    const read = () => {
      call(`${path}/${active.id}/extraction`, { signal: controller.signal })
        .then((response) => response.json())
        .then((value: Extracted) => {
          if (controller.signal.aborted) return;
          setExtraction(value);
          if (value.status === "queued" || value.status === "processing") {
            timer = window.setTimeout(read, 4000);
          } else {
            setResults(
              (page) =>
                page && {
                  ...page,
                  items: page.items.map((item) =>
                    item.id === active.id ? { ...item, status: value.status } : item,
                  ),
                },
            );
          }
        })
        .catch((problem: Error) => {
          if (!controller.signal.aborted) setError(problem.message);
        });
    };
    read();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [active, call, path, revision]);

  function openDocumentView(next: "documents" | "approvals") {
    if (view === next) return;
    clearPreview();
    setActive(undefined);
    setError("");
    setStatus("");
    setQuery("");
    setOffset(0);
    setView(next);
  }

  function feedback(problem: unknown) {
    setError(problem instanceof Error ? problem.message : "Document request failed.");
  }

  async function upload(file?: File, replace = false) {
    if (!file || busy) return;
    setError("");
    setStatus("");
    setBusy(true);
    const body = new FormData();
    body.set("file", file);
    const url = replace && active ? `${path}/${active.id}/versions` : path;
    try {
      const response = await call(url, { method: "POST", body });
      const document: DocumentRecord = await response.json();
      clearPreview();
      setExtraction(undefined);
      setActive(document);
      setRevision((current) => current + 1);
      setStatus(replace ? "New version uploaded." : "Document uploaded.");
    } catch (problem) {
      feedback(problem);
    } finally {
      setBusy(false);
    }
  }

  function choose(event: ChangeEvent<HTMLInputElement>, replace = false) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    void upload(file, replace);
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    void upload(event.dataTransfer.files[0]);
  }

  async function openVersion(version: Version, inline: boolean) {
    if (!active) return;
    setError("");
    const controller = inline ? new AbortController() : undefined;
    if (controller) {
      pendingPreview.current?.abort();
      pendingPreview.current = controller;
    }
    try {
      const versionUrl = `${path}/${active.id}/versions/${version.number}`;
      const grant = await call(`${versionUrl}/download-ticket`, {
        method: "POST",
        signal: controller?.signal,
      });
      const { ticket } = (await grant.json()) as { ticket: string };
      const response = await call(`${versionUrl}/content?inline=${inline}`, {
        headers: { "X-Download-Ticket": ticket },
        signal: controller?.signal,
      });
      const blob = await response.blob();
      if (controller?.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      if (inline) {
        clearPreview();
        preview.current = url;
        setImagePreview({ url, mime: version.mime_type });
      } else {
        const link = document.createElement("a");
        link.href = url;
        link.download = version.original_name;
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
    } catch (problem) {
      if (!controller?.signal.aborted) feedback(problem);
    } finally {
      if (controller === pendingPreview.current) pendingPreview.current = undefined;
    }
  }

  async function remove() {
    if (!active || !window.confirm(`Delete "${active.title}" from this organization?`)) return;
    try {
      await call(`${path}/${active.id}`, { method: "DELETE" });
      setActive(undefined);
      clearPreview();
      setOffset(0);
      setRevision((current) => current + 1);
      setStatus("Document deleted.");
    } catch (problem) {
      feedback(problem);
    }
  }

  if (!organization) return <p>Your account has no organization memberships.</p>;
  return (
    <>
      <label>
        Organization
        <select
          value={selected}
          onChange={(event) => {
            setSelected(event.currentTarget.value);
            setView("documents");
            setActive(undefined);
            setOffset(0);
            setError("");
            setStatus("");
            clearPreview();
          }}
        >
          {organizations.map((org) => (
            <option key={org.id} value={org.id}>
              {org.name}
            </option>
          ))}
        </select>
      </label>
      <nav aria-label="Workspace views">
        <button onClick={() => openDocumentView("documents")}>Documents</button>
        {canApprove && (
          <button onClick={() => openDocumentView("approvals")}>Approval Center</button>
        )}
        <button onClick={() => setView("invoices")}>Invoices</button>
        <button onClick={() => setView("analytics")}>Analytics</button>
        <button onClick={() => setView("purchasing")}>Purchasing</button>
        <button onClick={() => setView("settings")}>Settings</button>
        {["org_admin", "super_admin"].includes(organization.role) && (
          <button onClick={() => setView("audit")}>Audit log</button>
        )}
      </nav>
      {view === "invoices" ? (
        <Invoices
          key={selected}
          organization={selected}
          token={token}
          onOpen={(invoice) => {
            openDocumentView("documents");
            setStatusFilter("");
            setActive({ id: invoice.document_id, title: invoice.title, status: invoice.status });
          }}
        />
      ) : view === "settings" ? (
        <Settings
          organization={selected}
          token={token}
          canAdminister={["org_admin", "super_admin"].includes(organization.role)}
          canReport={["org_admin", "finance_manager", "super_admin"].includes(organization.role)}
        />
      ) : view === "purchasing" ? (
        <Purchasing
          organization={selected}
          token={token}
          canManage={["org_admin", "finance_manager", "super_admin"].includes(organization.role)}
        />
      ) : view === "analytics" || view === "audit" ? (
        <Metrics section={view} organization={selected} token={token} />
      ) : (
        <>
          <section className="document-layout">
            <div>
              <h2>{approvalQueue ? "Approval Center" : "Documents"}</h2>
              {canUpload && !approvalQueue && (
                <label
                  className="drop-zone"
                  onDragOver={(event) => event.preventDefault()}
                  onDrop={drop}
                >
                  Drop a PDF, PNG, or JPEG here, or choose a file.
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    disabled={busy}
                    onChange={choose}
                  />
                </label>
              )}
              <label>
                Search documents
                <input
                  type="search"
                  value={query}
                  onChange={(event) => {
                    setQuery(event.currentTarget.value);
                    setOffset(0);
                  }}
                />
              </label>
              {!approvalQueue && (
                <label>
                  Queue
                  <select
                    value={statusFilter}
                    onChange={(event) => {
                      setStatusFilter(event.currentTarget.value);
                      setOffset(0);
                    }}
                  >
                    <option value="">All documents</option>
                    <option value="needs_review">Awaiting review</option>
                    <option value="confirmed">Awaiting approval</option>
                    <option value="approved">Approved</option>
                    <option value="rejected">Rejected</option>
                  </select>
                </label>
              )}
              {!results && !listError && <p>Loading documents…</p>}
              {listError && <p role="alert">{listError}</p>}
              {results?.items.length === 0 && (
                <p>{approvalQueue ? "No documents awaiting approval." : "No documents found."}</p>
              )}
              {results && results.items.length > 0 && (
                <ul className="document-list">
                  {results.items.map((item) => (
                    <li key={item.id}>
                      <button
                        className="document-link"
                        onClick={() => {
                          clearPreview();
                          setActive(item);
                        }}
                      >
                        {item.title}
                      </button>
                      <span>{item.status}</span>
                      {approvalQueue && item.risk_level && (
                        <strong className={`risk-badge risk-${item.risk_level}`}>
                          Risk: {item.risk_level}
                        </strong>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              {results && results.total > PAGE_SIZE && (
                <nav aria-label="Document pages">
                  <button onClick={() => setOffset(offset - PAGE_SIZE)} disabled={!offset}>
                    Previous
                  </button>
                  <button
                    onClick={() => setOffset(offset + PAGE_SIZE)}
                    disabled={offset + PAGE_SIZE >= results.total}
                  >
                    Next
                  </button>
                </nav>
              )}
            </div>
            {active && (
              <div>
                <h2>{active.title}</h2>
                {canUpload && !approvalQueue && (
                  <label>
                    Upload a new version
                    <input
                      type="file"
                      accept=".pdf,.png,.jpg,.jpeg"
                      disabled={busy}
                      onChange={(event) => choose(event, true)}
                    />
                  </label>
                )}
                <ul className="document-list">
                  {versions.map((version) => (
                    <li key={version.number}>
                      <span>
                        Version {version.number} · {Math.ceil(version.size / 1024)} KB
                      </span>
                      <button onClick={() => openVersion(version, true)}>Preview</button>
                      <button onClick={() => openVersion(version, false)}>Download</button>
                    </li>
                  ))}
                </ul>
                {imagePreview &&
                  (imagePreview.mime.startsWith("image/") ? (
                    <img className="preview" src={imagePreview.url} alt={active.title} />
                  ) : (
                    <iframe
                      className="preview"
                      title={active.title}
                      src={imagePreview.url}
                      sandbox=""
                    />
                  ))}
                {extraction && (
                  <section aria-label="Extraction">
                    <h3>Extraction</h3>
                    <p>
                      {extraction.status.replaceAll("_", " ")}
                      {extraction.document_type
                        ? ` · ${extraction.document_type.replaceAll("_", " ")}`
                        : ""}
                    </p>
                    {extraction.outcome && <p>{extraction.outcome.replaceAll("_", " ")}</p>}
                    {extraction.fields && (
                      <dl>
                        {Object.entries(extraction.fields).map(([name, field]) =>
                          field?.value && field.evidence ? (
                            <div key={name}>
                              <dt>{name.replaceAll("_", " ")}</dt>
                              <dd>
                                {field.value} · page {field.evidence.page}
                              </dd>
                              <dd>
                                <small>{field.evidence.snippet}</small>
                              </dd>
                            </div>
                          ) : null,
                        )}
                      </dl>
                    )}
                  </section>
                )}
                {extraction && !["queued", "processing"].includes(extraction.status) && (
                  <Review
                    key={active.id}
                    documentPath={`${path}/${active.id}`}
                    token={token}
                    canEdit={Boolean(canUpload)}
                    canApprove={canApprove}
                    actorRole={organization.role}
                    updated={() => setRevision((current) => current + 1)}
                  />
                )}
                <Matching
                  key={`matching-${active.id}`}
                  organization={selected}
                  document={active.id}
                  token={token}
                />
                {canDelete && !approvalQueue && (
                  <button className="delete-document" onClick={remove}>
                    Delete document
                  </button>
                )}
              </div>
            )}
          </section>
          {status && <p role="status">{status}</p>}
          {error && <p role="alert">{error}</p>}
        </>
      )}
    </>
  );
}
