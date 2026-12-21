import { type FormEvent, useCallback, useEffect, useState } from "react";

type Vendor = { id: string; name: string; gstin: string | null };
type OrderItem = { id: string; line_number: number; description: string; quantity: string };
type Order = {
  id: string;
  number: string;
  currency: string;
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
    refresh().catch((problem: Error) => setError(problem.message));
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
        await request("/vendors", { name: read("name"), gstin: read("gstin") || null });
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
        await request("/orders", {
          number: read("number"),
          vendor_id: read("vendor"),
          currency: read("currency").toUpperCase(),
          order_date: read("date"),
          items,
        });
      } else if (kind === "receipt") {
        await request("/receipts", [
          {
            item_id: read("item"),
            reference: read("reference"),
            received_on: read("date"),
            quantity: read("quantity"),
          },
        ]);
      } else {
        await request("/receipts/import", form);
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

  return (
    <section>
      {error && <p role="alert">{error}</p>}
      {status && <p role="status">{status}</p>}
      <div className="document-layout">
        <section>
          <h2>Vendors</h2>
          <ul>
            {vendors.map((vendor) => (
              <li key={vendor.id}>
                {vendor.name}
                {vendor.gstin && ` · ${vendor.gstin}`}
              </li>
            ))}
          </ul>
          {canManage && (
            <form onSubmit={(event) => submit(event, "vendor")}>
              <label>
                Vendor name
                <input name="name" required maxLength={160} />
              </label>
              <label>
                GSTIN
                <input name="gstin" minLength={15} maxLength={15} />
              </label>
              <button disabled={working}>Add vendor</button>
            </form>
          )}
        </section>
        <section>
          <h2>Purchase orders</h2>
          <ul>
            {orders.map((order) => (
              <li key={order.id}>
                {order.number} · {order.order_date} · {order.currency}
                <ul>
                  {order.items.map((item) => (
                    <li key={item.id}>
                      {item.description} · {item.quantity}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
          {canManage && vendors.length > 0 && (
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
                <input name="number" required maxLength={64} />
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
          )}
        </section>
      </div>
      <h2>Goods receipts</h2>
      {canManage && orders.length > 0 && (
        <div className="document-layout">
          <form onSubmit={(event) => submit(event, "receipt")}>
            <label>
              Order item
              <select name="item" required>
                {orders.flatMap((order) =>
                  order.items.map((item) => (
                    <option key={item.id} value={item.id}>
                      {order.number} · {item.description}
                    </option>
                  )),
                )}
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
          <form onSubmit={(event) => submit(event, "csv")}>
            <label>
              Import receipt CSV
              <input name="file" type="file" accept=".csv" required />
            </label>
            <p>Columns: item_id, reference, received_on, quantity.</p>
            <button disabled={working}>Import receipts</button>
          </form>
        </div>
      )}
    </section>
  );
}
