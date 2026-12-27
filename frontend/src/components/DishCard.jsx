import { useApp } from "../context/AppContext.jsx";

const ICONS = { veg: "🥗", egg: "🍳", nonveg: "🍗" };

export default function DishCard({ dish }) {
  const { api, run, setCart, setPage } = useApp();
  return (
    <div className="card flex items-center gap-3">
      <span aria-hidden className="grid size-14 place-items-center rounded-xl bg-orange-100 text-3xl">{ICONS[dish.diet]}</span>
      <button className="mr-auto text-left" onClick={() => setPage({ name: "dish", id: dish.dish_id })}>
        <span className="font-semibold">{dish.name}</span>
        <span className="block text-sm text-ink/60">₹{dish.price} · spice {dish.spice}/5 · {dish.eta_minutes} min</span>
      </button>
      <button className="btn" onClick={() => run(async () => setCart(await api("/api/cart/items", "POST", { dish_id: dish.dish_id })))}>Add</button>
    </div>
  );
}
