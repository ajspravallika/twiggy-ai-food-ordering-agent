import { useCallback, useEffect, useState } from "react";
import DishCard from "../components/DishCard.jsx";
import { useApp } from "../context/AppContext.jsx";

const ICONS = { "South Indian": "🥞", Chinese: "🥡", "Street Food": "🌮", Healthy: "🥗", "North Indian": "🍛", Seafood: "🦐", Biryani: "🍚", Desserts: "🍨" };

function useLoad(path) {
  const { api, run } = useApp();
  const [data, setData] = useState(null);
  const load = useCallback(() => run(async () => setData(await api(path))), [api, run, path]);
  useEffect(() => { load(); }, [load]);
  return data;
}

export function Restaurants() {
  const { setPage } = useApp();
  const [cuisine, setCuisine] = useState("");
  const list = useLoad(`/api/restaurants${cuisine ? `?cuisine=${encodeURIComponent(cuisine)}` : ""}`);
  return (
    <div className="space-y-3">
      <select className="field" aria-label="Cuisine" value={cuisine} onChange={(e) => setCuisine(e.target.value)}>
        <option value="">All cuisines</option>
        {Object.keys(ICONS).map((c) => <option key={c}>{c}</option>)}
      </select>
      {!list && <p>Loading…</p>}
      {list?.length === 0 && <p>No open restaurant matches.</p>}
      <div className="grid gap-3 sm:grid-cols-2">
        {list?.map((r) => (
          <button key={r.restaurant_id} className="card text-left" onClick={() => setPage({ name: "menu", id: r.restaurant_id, title: r.name })}>
            <span aria-hidden className="mb-2 grid h-24 place-items-center rounded-xl bg-orange-100 text-5xl">{ICONS[r.cuisines[0]] || "🍽️"}</span>
            <span className="font-bold">{r.name}</span>
            <span className="block text-sm text-ink/60">{r.cuisines.join(", ")} · ★ {r.rating} · {r.eta_minutes} min</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function Menu() {
  const { page } = useApp();
  const dishes = useLoad(`/api/restaurants/${page.id}/menu`);
  return (
    <div className="space-y-2">
      <h2 className="text-xl font-bold">{page.title}</h2>
      <p className="text-sm text-ink/60">Only dishes that fit your diet and allergies are shown.</p>
      {!dishes && <p>Loading…</p>}
      {dishes?.map((d) => <DishCard key={d.dish_id} dish={d} />)}
    </div>
  );
}

export function Dish() {
  const { page, setPage, api, run, setCart } = useApp();
  const dish = useLoad(`/api/dishes/${page.id}`);
  if (!dish) return <p>Loading…</p>;
  return (
    <div className="card space-y-2">
      <h2 className="text-2xl font-bold">{dish.name}</h2>
      <p>{dish.restaurant_name}</p>
      <p>₹{dish.price} · ★ {dish.rating} · spice {dish.spice}/5 · {dish.eta_minutes} min</p>
      <p>Diet: {dish.diet} · Allergens: {dish.allergens?.join(", ") || "none listed"}</p>
      {!dish.safe_for_you && <p className="text-tomato">This dish does not fit your profile.</p>}
      <button className="btn" disabled={!dish.safe_for_you || !dish.is_open}
        onClick={() => run(async () => setCart(await api("/api/cart/items", "POST", { dish_id: dish.dish_id })))}>
        {dish.is_open ? "Add to cart" : "Restaurant closed"}
      </button>
      <button className="btn-light ml-2" onClick={() => setPage({ name: "menu", id: dish.restaurant_id, title: dish.restaurant_name })}>Full menu</button>
    </div>
  );
}
