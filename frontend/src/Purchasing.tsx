import { type FormEvent, useCallback, useEffect, useState } from "react";

import { z } from "zod";
import { amount, checked, currency, quantity, reference } from "./forms";
import { Empty, Feedback, Loading } from "./ui";

type Receipt = {
  id: string;
  item_id: string;
  reference: string;
  received_on: string;
  quantity: string;
};
const tabs = ["Vendors", "Purchase Orders", "Goods Receipts"] as const;
const PAGE_SIZE = 10;

type Vendor = { id: string; name: string; gstin: string | null };
type OrderItem = { id: string; line_number: number; description: string; quantity: string };
type Order = {
  id: string;
  number: string;
  currency: string;
  vendor_id: string;
  order_date: string;
  items: OrderItem[];
};

export function Purchasing({
  organization,
  token,
  canManage,
}: {
  organization: string;
  token: string;
  canManage: boolean;
}) {
  const [tab, setTab] = useState<(typeof tabs)[number]>("Vendors");
  const [loading, setLoading] = useState(true);
  const [receipts, setReceipts] = useState<Receipt[]>([]);
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState("date");
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);

  const request = useCallback(
    async <T,>(route: string, payload?: object | FormData): Promise<T> => {
      const headers = new Headers({ Authorization: `Bearer ${token}` });
      if (payload && !(payload instanceof FormData))
        headers.set("Content-Type", "application/json");
      const response = await fetch(`/api/organizations/${organization}/purchasing${route}`, {
        headers,
        method: payload ? "POST" : "GET",
        body: payload instanceof FormData ? payload : payload ? JSON.stringify(payload) : undefined,
      });
      const body = await response.json();
      if (!response.ok)
        throw new Error(
          typeof body.detail === "string" ? body.detail : "Check the supplied values.",
        );
      return body;
    },
    [organization, token],
  );

  const refresh = useCallback(async () => {
    const [vendorList, orderList] = await Promise.all([
      request<Vendor[]>("/vendors"),
      request<Order[]>("/orders"),
    ]);
    setVendors(vendorList);
    setOrders(orderList);
  }, [request]);

  useEffect(() => {
    refresh()
      .catch((problem: Error) => setError(problem.message))
      .finally(() => setLoading(false));
  }, [refresh]);

  async function submit(
    event: FormEvent<HTMLFormElement>,
    kind: "vendor" | "order" | "receipt" | "csv",
  ) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setStatus("");
    setError("");
    setWorking(true);
    try {
      const read = (name: string) => String(form.get(name) ?? "").trim();
      if (kind === "vendor") {
        const vendor = checked(
          z.object({
            name: z.string().trim().min(1, "Enter a vendor name.").max(160),
            gstin: z
              .string()
              .regex(/^[A-Z0-9]{15}$/, "Enter a 15-character GSTIN.")
              .nullable(),
          }),
          { name: read("name"), gstin: read("gstin").toUpperCase() || null },
        );
        await request("/vendors", vendor);
      } else if (kind === "order") {
        const items = read("items")
          .split(/\r?\n/)
          .filter(Boolean)
          .map((line) => {
            const [description, quantity, unit_price, tax] = line
              .split("|")
              .map((part) => part.trim());
            if (!description || !quantity || !unit_price)
              throw new Error("Each order line needs a description, quantity, and unit price.");
            return { description, quantity, unit_price, tax: tax || "0" };
          });
        const order = checked(
          z.object({
            number: reference,
            vendor_id: z.string().min(1, "Select a vendor."),
            currency,
            order_date: z.iso.date("Enter an order date."),
            items: z
              .array(
                z.object({
                  description: z.string().max(250),
                  quantity,
                  unit_price: amount,
                  tax: amount,
                }),
              )
              .min(1, "Add at least one line.")
              .max(250),
          }),
          {
            number: read("number"),
            vendor_id: read("vendor"),
            currency: read("currency").toUpperCase(),
            order_date: read("date"),
            items,
          },
        );
        await request("/orders", order);
      } else if (kind === "receipt") {
        const receipt = checked(
          z.object({
            item_id: z.string().min(1, "Select an order item."),
            reference,
            received_on: z.iso.date("Enter a receipt date."),
            quantity,
          }),
          {
            item_id: read("item"),
            reference: read("reference"),
            received_on: read("date"),
            quantity: read("quantity"),
          },
        );
        const saved = await request<Receipt[]>("/receipts", [receipt]);
        setReceipts((current) => [...saved, ...current]);
      } else {
        checked(
          z
            .file()
            .min(1, "Choose a non-empty CSV.")
            .refine((file) => /\.csv$/i.test(file.name), "Choose a CSV file."),
          form.get("file"),
        );
        const saved = await request<Receipt[]>("/receipts/import", form);
        setReceipts((current) => [...saved, ...current]);
      }
      setStatus("Saved.");
      formElement.reset();
      await refresh();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Purchasing request failed.");
    } finally {
      setWorking(false);
    }
  }

  const orderRows = [...orders].sort((left, right) =>
    sort === "number"
      ? left.number.localeCompare(right.number)
      : right.order_date.localeCompare(left.order_date),
  );
  const orderItems = orders.flatMap((order) =>
    order.items.map((item) => ({ id: item.id, label: order.number + " · " + item.description })),
  );
  const canOrder = canManage && vendors.length > 0;
  const canReceive = canManage && orderItems.length > 0;

  return (
    <section>
      <Feedback message={status} error={error} />
      <nav className="tab-strip" aria-label="Purchasing sections">
        {tabs.map((item) => (
          <button key={item} aria-current={tab === item} onClick={() => setTab(item)}>
            {item}
          </button>
        ))}
      </nav>
      {loading && <Loading label="Loading purchasing…" />}
      {tab === "Vendors" && (
        <div className="split-panels">
          <section className="panel stack">
            <h2>Vendors</h2>
            {!loading && !vendors.length && (
              <Empty icon="purchasing" title="No vendors yet">
                {canManage && (
                  <button
                    className="secondary"
                    onClick={() => document.getElementById("vendor-name")?.focus()}
                  >
                    Add your first vendor
                  </button>
                )}
              </Empty>
            )}
            {vendors.length > 0 && (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>GSTIN</th>
                    </tr>
                  </thead>
                  <tbody>
                    {vendors.map((vendor) => (
                      <tr key={vendor.id}>
                        <td>{vendor.name}</td>
                        <td>{vendor.gstin ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          {canManage ? (
            <section className="panel stack">
              <h2>New vendor</h2>
              <form onSubmit={(event) => submit(event, "vendor")}>
                <label>
                  Vendor name
                  <input name="name" id="vendor-name" required maxLength={160} />
                </label>
                <label>
                  GSTIN
                  <input name="gstin" minLength={15} maxLength={15} />
                </label>
                <button disabled={working}>Add vendor</button>
              </form>
            </section>
          ) : (
            <p className="muted" title="Your role has read-only access to purchasing.">
              Read-only access
            </p>
          )}
        </div>
      )}
      {tab === "Purchase Orders" && (
        <div className="split-panels">
          <section className="panel stack">
            <h2>Purchase orders</h2>
            <label>
              Sort purchase orders
              <select
                value={sort}
                onChange={(event) => {
                  setSort(event.currentTarget.value);
                  setPage(0);
                }}
              >
                <option value="date">Newest first</option>
                <option value="number">Order number</option>
              </select>
            </label>
            {!loading && !orders.length && (
              <Empty icon="purchasing" title="No purchase orders yet">
                {canOrder && (
                  <button
                    className="secondary"
                    onClick={() => document.getElementById("order-number")?.focus()}
                  >
                    Create an order
                  </button>
                )}
              </Empty>
            )}
            {orders.length > 0 && (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Order</th>
                      <th>Vendor</th>
                      <th>Date</th>
                      <th>Currency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {orderRows.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((order) => (
                      <tr key={order.id}>
                        <td>
                          {order.items.length ? (
                            <details>
                              <summary>{order.number}</summary>
                              <ul>
                                {order.items.map((item) => (
                                  <li key={item.id}>
                                    {item.description} · {item.quantity}
                                  </li>
                                ))}
                              </ul>
                            </details>
                          ) : (
                            order.number
                          )}
                        </td>
                        <td>
                          {vendors.find((vendor) => vendor.id === order.vendor_id)?.name ?? "—"}
                        </td>
                        <td>{order.order_date}</td>
                        <td>{order.currency}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {orders.length > PAGE_SIZE && (
              <nav aria-label="Order pages">
                <button disabled={!page} onClick={() => setPage(page - 1)}>
                  Previous
                </button>
                <button
                  disabled={(page + 1) * PAGE_SIZE >= orders.length}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </button>
              </nav>
            )}
          </section>
          {canOrder ? (
            <section className="panel stack">
              <h2>New purchase order</h2>
              <form onSubmit={(event) => submit(event, "order")}>
                <label>
                  Vendor
                  <select name="vendor" required>
                    {vendors.map((vendor) => (
                      <option key={vendor.id} value={vendor.id}>
                        {vendor.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Order number
                  <input id="order-number" name="number" required maxLength={64} />
                </label>
                <label>
                  Order date
                  <input name="date" type="date" required />
                </label>
                <label>
                  Currency
                  <input name="currency" defaultValue="INR" minLength={3} maxLength={3} required />
                </label>
                <label>
                  Order lines
                  <textarea
                    name="items"
                    rows={4}
                    required
                    placeholder="Description | quantity | unit price | tax"
                  />
                </label>
                <button disabled={working}>Create purchase order</button>
              </form>
            </section>
          ) : (
            canManage &&
            !loading && (
              <Empty title="Add a vendor to create an order.">
                <button className="secondary" onClick={() => setTab("Vendors")}>
                  Go to Vendors
                </button>
              </Empty>
            )
          )}
        </div>
      )}
      {tab === "Goods Receipts" && (
        <div className="split-panels">
          <section className="panel stack">
            <h2>Goods receipts</h2>
            <p className="muted">Receipts recorded or imported while this page is open.</p>
            {receipts.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Reference</th>
                      <th>Order item</th>
                      <th>Received on</th>
                      <th>Quantity</th>
                    </tr>
                  </thead>
                  <tbody>
                    {receipts.map((item) => (
                      <tr key={item.id}>
                        <td>{item.reference}</td>
                        <td>
                          {orderItems.find((order) => order.id === item.item_id)?.label ??
                            "Order item"}
                        </td>
                        <td>{item.received_on}</td>
                        <td>{item.quantity}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty title="No receipts recorded in this session." />
            )}
          </section>
          {canReceive ? (
            <div className="stack">
              <section className="panel stack">
                <h2>Record goods received</h2>
                <form onSubmit={(event) => submit(event, "receipt")}>
                  <label>
                    Order item
                    <select name="item" required>
                      {orderItems.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Reference
                    <input name="reference" required maxLength={64} />
                  </label>
                  <label>
                    Received on
                    <input name="date" type="date" required />
                  </label>
                  <label>
                    Received quantity
                    <input name="quantity" type="number" min="0.0001" step="0.0001" required />
                  </label>
                  <button disabled={working}>Record receipt</button>
                </form>
              </section>
              <section className="panel stack">
                <h2>CSV import</h2>
                <form onSubmit={(event) => submit(event, "csv")}>
                  <label>
                    Import receipt CSV
                    <input name="file" type="file" accept=".csv" required />
                  </label>
                  <small>Columns: item_id, reference, received_on, quantity.</small>
                  <button disabled={working}>Import receipts</button>
                </form>
              </section>
            </div>
          ) : (
            canManage &&
            !loading && (
              <Empty title="Create a purchase order before recording receipts.">
                <button className="secondary" onClick={() => setTab("Purchase Orders")}>
                  Go to Purchase Orders
                </button>
              </Empty>
            )
          )}
        </div>
      )}
    </section>
  );
}
