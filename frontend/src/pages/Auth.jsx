import { useState } from "react";
import ProfileFields from "../components/ProfileFields.jsx";
import { useApp } from "../context/AppContext.jsx";
import { request } from "../services/api.js";

export default function Auth() {
  const { signIn, run, error } = useApp();
  const [mode, setMode] = useState("login");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ email: "", password: "", diet: "veg", allergens: [], city: "Hyderabad", budget: 500, address: "" });
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    await run(async () => {
      const body = mode === "login" ? { email: form.email, password: form.password } : { ...form, budget: Number(form.budget) };
      signIn((await request(`/api/auth/${mode}`, null, "POST", body)).token);
    });
    setBusy(false);
  };

  return (
    <form onSubmit={submit} className="card mx-auto mt-10 max-w-md space-y-3">
      <h1 className="text-3xl font-black text-tomato">Twiggy</h1>
      <p className="text-ink/60">Just tell Genie what you want to eat.</p>
      {error && <p role="alert" className="rounded-xl bg-red-100 p-3 text-sm text-red-800">{error}</p>}
      <input className="field" type="email" placeholder="Email" required value={form.email} onChange={set("email")} />
      <input className="field" type="password" placeholder="Password (8+ characters)" required minLength={8} value={form.password} onChange={set("password")} />
      {mode === "register" && <ProfileFields form={form} setForm={setForm} />}
      <button className="btn w-full" disabled={busy}>{mode === "login" ? "Log in" : "Create account"}</button>
      <button type="button" className="w-full text-sm underline" onClick={() => setMode(mode === "login" ? "register" : "login")}>
        {mode === "login" ? "New here? Create an account" : "I already have an account"}
      </button>
    </form>
  );
}
