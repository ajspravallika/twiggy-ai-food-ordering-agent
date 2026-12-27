import { useEffect, useState } from "react";
import ProfileFields from "../components/ProfileFields.jsx";
import { useApp } from "../context/AppContext.jsx";

export default function Profile() {
  const { api, run } = useApp();
  const [form, setForm] = useState(null);
  const [saved, setSaved] = useState(false);
  useEffect(() => { run(async () => setForm(await api("/api/profile"))); }, [api, run]);
  if (!form) return <p>Loading…</p>;
  const save = (e) => {
    e.preventDefault();
    run(async () => {
      const { diet, allergens, city, budget, address } = form;
      setForm(await api("/api/profile", "PUT", { diet, allergens, city, budget: Number(budget), address }));
      setSaved(true);
    });
  };
  return (
    <form onSubmit={save} className="card space-y-3">
      <h2 className="text-lg font-bold">Profile and preferences</h2>
      <ProfileFields form={form} setForm={(f) => { setSaved(false); setForm(f); }} />
      <button className="btn">Save</button>
      {saved && <span className="ml-3 text-sm text-green-700">Saved</span>}
    </form>
  );
}
