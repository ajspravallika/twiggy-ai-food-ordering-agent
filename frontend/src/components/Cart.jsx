import { useApp } from "../context/AppContext.jsx";

export default function Cart() {
  const { cart, setCart, api, run, setPage } = useApp();
  const setQuantity = (id, quantity) =>
    run(async () => setCart(await api(`/api/cart/items/${id}`, "PUT", { quantity })));

  return (
    <aside className="card h-fit">
      <h2 className="text-lg font-bold">Your cart</h2>
      {!cart.items.length && <p className="mt-2 text-sm text-ink/60">Nothing here yet.</p>}
      {cart.restaurant_name && <p className="text-sm text-ink/60">{cart.restaurant_name}</p>}
      {cart.items.map((item) => (
        <div key={item.dish_id} className="mt-3 flex items-center gap-2 text-sm">
          <span className="mr-auto">{item.name}<br /><span className="text-ink/60">₹{item.line_total}</span></span>
          <button className="btn-light" aria-label={`Less ${item.name}`} onClick={() => setQuantity(item.dish_id, item.quantity - 1)}>−</button>
          <span>{item.quantity}</span>
          <button className="btn-light" aria-label={`More ${item.name}`} onClick={() => setQuantity(item.dish_id, item.quantity + 1)}>+</button>
          <button className="text-tomato" onClick={() => setQuantity(item.dish_id, 0)}>Remove</button>
        </div>
      ))}
      {cart.items.length > 0 && (
        <div className="mt-4 border-t pt-3 text-sm">
          <p className="flex justify-between"><span>Subtotal</span><span>₹{cart.subtotal}</span></p>
          <p className="flex justify-between"><span>Delivery</span><span>₹{cart.delivery_fee}</span></p>
          <p className="flex justify-between text-base font-bold"><span>Total</span><span>₹{cart.total}</span></p>
          <button className="btn mt-3 w-full" onClick={() => setPage({ name: "preview" })}>Review order</button>
        </div>
      )}
    </aside>
  );
}
