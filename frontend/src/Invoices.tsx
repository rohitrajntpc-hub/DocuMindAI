import { useEffect, useState } from "react";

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
}: {
  organization: string;
  token: string;
  onOpen: (invoice: Invoice) => void;
}) {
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
    return () => controller.abort();
  }, [organization, token, offset]);

  return (
    <section>
      <h2>Invoices</h2>
      {failed && <p role="alert">Could not load invoices.</p>}
      {!page && !failed && <p role="status">Loading invoices…</p>}
      {page?.items.length === 0 && <p>No invoices found.</p>}
      {page && page.items.length > 0 && (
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
            {page.items.map((invoice) => (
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
                <td>{invoice.status.replaceAll("_", " ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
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
