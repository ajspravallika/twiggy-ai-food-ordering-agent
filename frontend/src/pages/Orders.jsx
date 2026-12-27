import { useCallback, useEffect, useState } from "react";
import { useApp } from "../context/AppContext.jsx";

export function Preview() {
  const { api, run, cart, setCart, setPage } = useApp();
  const [preview, setPreview] = useState(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  // A new preview is needed whenever the cart changes.
  const load = useCallback(() => run(async () => setPreview(await api("/api/orders/preview", "POST"))), [api, run]);
  useEffect(() => { setPreview(null); setNote(""); if (cart.items.length) load(); }, [cart, load]);

  const confirm = async () => {
    setBusy(true);
    await run(async () => {
      const result = await api("/api/orders", "POST", { confirmation_id: preview.confirmation_id });
      if (result.status === "needs_second_confirmation") {
        setNote(result.message);
        setPreview({ ...preview, confirmation_id: result.confirmation_id });
      } else {
        setPage({ name: "confirmation", order: result });
        setCart(await api("/api/cart"));
      }
    });
    setBusy(false);
  };

  if (!cart.items.length) return <p>Your cart is empty.</p>;
  if (!preview) return <button className="btn-light" onClick={load}>Load preview</button>;
  const { order } = preview;
  return (
    <div className="card space-y-2">
      <h2 className="text-xl font-bold">Check your order</h2>
      <p>{order.restaurant_name}</p>
      {order.items.map((i) => <p key={i.dish_id} className="flex justify-between"><span>{i.quantity} × {i.name}</span><span>₹{i.line_total}</span></p>)}
      <p className="flex justify-between"><span>Delivery</span><span>₹{order.delivery_fee}</span></p>
      <p className="flex justify-between text-lg font-bold"><span>Total</span><span>₹{order.total}</span></p>
      <p className="text-sm text-ink/60">About {order.eta_minutes} min. This preview lasts {preview.expires_in_seconds / 60} minutes.</p>
      {(note || preview.warning) && <p className="rounded-xl bg-amber-100 p-3 text-sm">{note || `Needs two confirmations: ${preview.warning}.`}</p>}
      <button className="btn" disabled={busy} onClick={confirm}>{note ? "Yes, confirm again" : "Confirm order"}</button>
    </div>
  );
}

export function Confirmation() {
  const { page, setPage } = useApp();
  return (
    <div className="card space-y-2 text-center">
      <h2 className="text-2xl font-black text-tomato">Order placed</h2>
      <p>Order ID: {page.order.order_id}</p>
      <p>Total: ₹{page.order.total}</p>
      <button className="btn" onClick={() => setPage({ name: "orders" })}>Track order</button>
    </div>
  );
}

export function Orders() {
  const { api, run } = useApp();
  const [orders, setOrders] = useState(null);
  const load = useCallback(() => run(async () => setOrders(await api("/api/orders"))), [api, run]);
  useEffect(() => {
    load();
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, [load]);
  const cancel = (id) => run(async () => { await api(`/api/orders/${id}/cancel`, "POST"); await load(); });

  if (!orders) return <p>Loading…</p>;
  if (!orders.length) return <p>No orders yet.</p>;
  return (
    <div className="space-y-3">
      {orders.map((o) => (
        <div key={o.order_id} className="card">
          <p className="flex justify-between font-bold"><span>{o.restaurant_name}</span><span>₹{o.total}</span></p>
          <p className="text-sm">{o.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}</p>
          <p className="mt-2 font-semibold text-tomato">{o.status.replaceAll("_", " ")}</p>
          <p className="text-xs text-ink/50">{o.order_id}</p>
          {["PLACED", "ACCEPTED"].includes(o.status) && <button className="btn-light mt-2" onClick={() => cancel(o.order_id)}>Cancel order</button>}
        </div>
      ))}
    </div>
  );
}
