import { type ChangeEvent, type DragEvent, useCallback, useEffect, useRef, useState } from "react";

import { Review } from "./Review";
import { Metrics } from "./Metrics";
import { Purchasing } from "./Purchasing";
import { Matching } from "./Matching";
import { Invoices } from "./Invoices";
import { Settings } from "./Settings";
import { Dashboard, type DocumentRow as DocumentRecord } from "./Dashboard";
import {
  Badge,
  Brand,
  Empty,
  Feedback,
  Icon,
  Loading,
  ThemeControl,
  routes,
  type Route,
} from "./ui";

export type Organization = { id: string; name: string; role: string };
type Extracted = {
  status: string;
  provider: string | null;
  document_type: string | null;
  outcome: string | null;
  fields: Record<
    string,
    { value?: string; evidence?: { page: number; snippet: string; confidence?: number } } | null
  > | null;
};
type Version = { number: number; original_name: string; mime_type: string; size: number };
type Page = { items: DocumentRecord[]; total: number };

const PAGE_SIZE = 25;

export function Documents({
  organizations,
  token,
  email,
  userId,
  onSignOut,
  onOrganizationNameChange,
}: {
  organizations: Organization[];
  token: string;
  email?: string;
  userId?: string;
  onSignOut?: () => void;
  onOrganizationNameChange?: (id: string, name: string) => void;
}) {
  const [selected, setSelected] = useState(organizations[0]?.id ?? "");
  const organization = organizations.find((org) => org.id === selected);
  const [query, setQuery] = useState("");
  const [view, setView] = useState<Route>(email ? "dashboard" : "documents");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sort, setSort] = useState("newest");
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState<number>();
  const fileInput = useRef<HTMLInputElement>(null);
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

  function openDocumentView(next: Route) {
    setMobileOpen(false);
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
    if (!file || busy || !canUpload) return;
    if (!/\.(pdf|png|jpe?g)$/i.test(file.name) || file.size === 0 || file.size > 25 * 1024 * 1024) {
      setError("Choose a non-empty PDF, PNG, or JPEG up to 25 MB.");
      return;
    }
    setError("");
    setStatus("");
    setBusy(true);
    setProgress(undefined);
    const body = new FormData();
    body.set("file", file);
    const url = replace && active ? `${path}/${active.id}/versions` : path;
    try {
      const document = await new Promise<DocumentRecord>((resolve, reject) => {
        const request = new XMLHttpRequest();
        request.open("POST", url);
        request.setRequestHeader("Authorization", "Bearer " + token);
        request.responseType = "json";
        request.upload.onprogress = (event) => {
          if (event.lengthComputable) setProgress(Math.round((event.loaded / event.total) * 100));
        };
        request.onerror = () => reject(new Error("Upload interrupted. Try again."));
        request.onload = () => {
          if (request.status >= 200 && request.status < 300 && request.response?.id) {
            resolve(request.response);
          } else {
            reject(
              new Error(
                typeof request.response?.detail === "string"
                  ? request.response.detail
                  : "Upload failed.",
              ),
            );
          }
        };
        request.send(body);
      });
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
    setDragging(false);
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

  const isAdmin = ["org_admin", "super_admin"].includes(organization?.role ?? "");
  const visibleRoutes = (Object.keys(routes) as Route[]).filter((route) =>
    route === "approvals" ? canApprove : route === "audit" ? isAdmin : true,
  );
  const items = [...(results?.items ?? [])].sort((left, right) =>
    sort === "title"
      ? left.title.localeCompare(right.title)
      : sort === "status"
        ? left.status.localeCompare(right.status)
        : (right.created_at ?? "").localeCompare(left.created_at ?? ""),
  );
  const showRecord = (item: DocumentRecord) => {
    clearPreview();
    setActive(item);
  };
  return (
    <div className="workspace">
      <a className="skip-link" href="#workspace-content">
        Skip to content
      </a>
      <aside className={mobileOpen ? "sidebar sidebar-open" : "sidebar"} id="workspace-sidebar">
        <Brand />
        <nav aria-label="Workspace views">
          {visibleRoutes.map((route) => (
            <button
              key={route}
              aria-current={view === route ? "page" : undefined}
              onClick={() => openDocumentView(route)}
            >
              <Icon name={route} />
              {routes[route][0]}
            </button>
          ))}
        </nav>
      </aside>
      <div className="workspace-body">
        <header className="topbar">
          <button
            className="secondary mobile-menu"
            aria-label="Toggle navigation"
            aria-controls="workspace-sidebar"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen(!mobileOpen)}
          >
            <Icon name="menu" />
          </button>
          <label className="org-switch">
            <span className="org-avatar" aria-hidden="true">
              {organization?.name.slice(0, 1).toUpperCase() ?? "D"}
            </span>
            <select
              aria-label="Organization"
              value={selected}
              disabled={busy}
              onChange={(event) => {
                setSelected(event.currentTarget.value);
                openDocumentView(email ? "dashboard" : "documents");
                setActive(undefined);
                setQuery("");
                setStatusFilter("");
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
          <div className="header-actions">
            <ThemeControl />
            {email && (
              <details className="user-menu">
                <summary aria-label="Account menu">{email.slice(0, 1).toUpperCase()}</summary>
                <div className="user-popup">
                  <p>{email}</p>
                  <button className="secondary" onClick={onSignOut}>
                    Sign out
                  </button>
                </div>
              </details>
            )}
          </div>
        </header>
        <main id="workspace-content" className="workspace-content">
          <div className="page-heading">
            <div>
              <h1>{routes[view][0]}</h1>
              <p>{routes[view][1]}</p>
            </div>
            {view === "dashboard" && canUpload && (
              <button onClick={() => openDocumentView("documents")}>
                <Icon name="upload" />
                Upload document
              </button>
            )}
          </div>
          <Feedback message={status} error={error} />
          {!organization ? (
            <Empty title="Your account has no organization memberships." />
          ) : view === "dashboard" ? (
            <Dashboard
              key={selected}
              organization={selected}
              token={token}
              onDocuments={() => openDocumentView("documents")}
              onOpen={(item) => {
                openDocumentView("documents");
                showRecord(item);
              }}
            />
          ) : view === "invoices" ? (
            <Invoices
              key={selected}
              organization={selected}
              token={token}
              onEmpty={() => openDocumentView("documents")}
              onOpen={(invoice) => {
                openDocumentView("documents");
                setStatusFilter("");
                setActive({
                  id: invoice.document_id,
                  title: invoice.title,
                  status: invoice.status,
                });
              }}
            />
          ) : view === "settings" ? (
            <Settings
              onOrganizationNameChange={(name) => onOrganizationNameChange?.(selected, name)}
              key={selected}
              organization={selected}
              token={token}
              canAdminister={["org_admin", "super_admin"].includes(organization.role)}
              canReport={["org_admin", "finance_manager", "super_admin"].includes(
                organization.role,
              )}
            />
          ) : view === "purchasing" ? (
            <Purchasing
              key={selected}
              organization={selected}
              token={token}
              canManage={["org_admin", "finance_manager", "super_admin"].includes(
                organization.role,
              )}
            />
          ) : view === "analytics" || view === "audit" ? (
            <Metrics
              key={selected + view}
              section={view}
              organization={selected}
              token={token}
              organizationName={organization.name}
              user={email ? { id: userId, email } : undefined}
            />
          ) : (
            <>
              {canUpload && !approvalQueue && (
                <section
                  className={dragging ? "drop-zone drag-active" : "drop-zone"}
                  onDragOver={(event) => {
                    event.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={(event) => {
                    if (!event.currentTarget.contains(event.relatedTarget as Node))
                      setDragging(false);
                  }}
                  onDrop={drop}
                >
                  <span className="empty-icon">
                    <Icon name="upload" />
                  </span>
                  <div>
                    <h2>Upload a document</h2>
                    <p>Drag a file here or browse. PDF, PNG or JPEG · Up to 25 MB</p>
                  </div>
                  <input
                    ref={fileInput}
                    className="visually-hidden"
                    tabIndex={-1}
                    aria-label="Choose document file"
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    disabled={busy}
                    onChange={choose}
                  />
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => fileInput.current?.click()}
                  >
                    Browse files
                  </button>
                  {busy && <progress aria-label="Upload progress" max={100} value={progress} />}
                </section>
              )}
              <section className={active ? "document-layout document-split" : "document-layout"}>
                <div className="panel list-panel">
                  <div className="filters">
                    <label>
                      Search documents
                      <input
                        type="search"
                        placeholder="Search by filename"
                        maxLength={120}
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
                    <label>
                      Sort this page
                      <select value={sort} onChange={(event) => setSort(event.currentTarget.value)}>
                        <option value="newest">Newest first</option>
                        <option value="title">Name A–Z</option>
                        <option value="status">Status A–Z</option>
                      </select>
                    </label>
                  </div>
                  {!results && !listError && <Loading label="Loading documents…" />}
                  {listError && <p role="alert">{listError}</p>}
                  {results?.items.length === 0 && (
                    <Empty
                      title={
                        approvalQueue ? "No documents awaiting approval." : "No documents found."
                      }
                    >
                      {query || statusFilter ? (
                        <button
                          className="secondary"
                          onClick={() => {
                            setQuery("");
                            setStatusFilter("");
                            setOffset(0);
                          }}
                        >
                          Clear filters
                        </button>
                      ) : canUpload && !approvalQueue ? (
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => fileInput.current?.click()}
                        >
                          Upload a file
                        </button>
                      ) : null}
                    </Empty>
                  )}
                  {items.length > 0 && (
                    <div className="table-scroll">
                      <table aria-label="Documents">
                        <thead>
                          <tr>
                            <th scope="col">Document</th>
                            <th scope="col">Status</th>
                            <th scope="col">Risk</th>
                          </tr>
                        </thead>
                        <tbody>
                          {items.map((item) => (
                            <tr
                              key={item.id}
                              className={active?.id === item.id ? "selected-row" : undefined}
                            >
                              <td>
                                <button className="document-link" onClick={() => showRecord(item)}>
                                  {item.title}
                                </button>
                              </td>
                              <td>
                                <Badge value={item.status} />
                              </td>
                              <td>
                                <Badge value={item.risk_level} risk />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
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
                  <div className="panel detail-panel">
                    <div className="panel-heading">
                      <h2>{active.title}</h2>
                      <button
                        className="secondary"
                        onClick={() => {
                          clearPreview();
                          setActive(undefined);
                        }}
                      >
                        Close details
                      </button>
                    </div>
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
                                    {field.evidence.confidence != null && (
                                      <span className="badge">
                                        Confidence {Math.round(field.evidence.confidence * 100)}%
                                      </span>
                                    )}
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
            </>
          )}
        </main>
      </div>
    </div>
  );
}
