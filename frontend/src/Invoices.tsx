import { useEffect, useState } from "react";
import { Badge, Empty, Loading } from "./ui";

type Invoice = {
  document_id: string;
  title: string;
  status: string;
  number: string | null;
  vendor: string | null;
  invoice_date: string | null;
  total: string | null;
  currency: string;
};

type InvoicePage = { items: Invoice[]; has_more: boolean };
const PAGE_SIZE = 25;

export function Invoices({
  organization,
  token,
  onOpen,
  onEmpty,
}: {
  organization: string;
  token: string;
  onOpen: (invoice: Invoice) => void;
  onEmpty?: () => void;
}) {
  const [sort, setSort] = useState<"server" | "number" | "vendor">("server");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<InvoicePage>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setPage(undefined);
    setFailed(false);
    fetch(`/api/organizations/${organization}/invoices?limit=${PAGE_SIZE}&offset=${offset}`, {
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error("Invoice list unavailable");
        return response.json();
      })
      .then((result: InvoicePage) => {
        if (!controller.signal.aborted) setPage(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    const rows = [...(page?.items ?? [])];
    if (sort !== "server") rows.sort((a, b) => (a[sort] ?? "").localeCompare(b[sort] ?? ""));
    return () => controller.abort();
  }, [organization, token, offset]);

  const rows = [...(page?.items ?? [])];
  if (sort !== "server") rows.sort((a, b) => (a[sort] ?? "").localeCompare(b[sort] ?? ""));
  return (
    <section className="panel">
      <div className="filters">
        <label>
          Sort this page
          <select
            value={sort}
            onChange={(event) => setSort(event.currentTarget.value as typeof sort)}
          >
            <option value="server">Newest first</option>
            <option value="number">Invoice number</option>
            <option value="vendor">Vendor</option>
          </select>
        </label>
      </div>
      {failed && <p role="alert">Could not load invoices.</p>}
      {!page && !failed && <Loading label="Loading invoices…" />}
      {page?.items.length === 0 && (
        <Empty icon="invoices" title="No invoices found.">
          {onEmpty && (
            <button className="secondary" onClick={onEmpty}>
              Go to Documents
            </button>
          )}
        </Empty>
      )}
      {page && page.items.length > 0 && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Document</th>
                <th scope="col">Invoice number</th>
                <th scope="col">Vendor</th>
                <th scope="col">Invoice date</th>
                <th scope="col">Total</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((invoice) => (
                <tr key={invoice.document_id}>
                  <td>
                    <button className="document-link" onClick={() => onOpen(invoice)}>
                      {invoice.title}
                    </button>
                  </td>
                  <td>{invoice.number ?? "—"}</td>
                  <td>{invoice.vendor ?? "—"}</td>
                  <td>{invoice.invoice_date ?? "—"}</td>
                  <td>
                    {invoice.total === null ? "—" : `${invoice.currency} ${invoice.total}`.trim()}
                  </td>
                  <td>
                    <Badge value={invoice.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {(offset > 0 || page?.has_more) && (
        <nav aria-label="Invoice pages">
          <button disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>
            Previous
          </button>
          <button disabled={!page?.has_more} onClick={() => setOffset(offset + PAGE_SIZE)}>
            Next
          </button>
        </nav>
      )}
    </section>
  );
}
