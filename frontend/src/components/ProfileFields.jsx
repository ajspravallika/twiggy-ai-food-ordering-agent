const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const ALLERGENS = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"];

export default function ProfileFields({ form, setForm }) {
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const toggle = (a) =>
    setForm({ ...form, allergens: form.allergens.includes(a) ? form.allergens.filter((x) => x !== a) : [...form.allergens, a] });
  return (
    <div className="space-y-3 text-sm">
      <label className="block">Diet
        <select className="field" value={form.diet} onChange={set("diet")}>
          <option value="veg">Vegetarian</option>
          <option value="jain">Jain</option>
          <option value="eggetarian">Eggetarian</option>
          <option value="nonveg">Non-vegetarian</option>
        </select>
      </label>
      <fieldset>
        <legend>Allergies</legend>
        {ALLERGENS.map((a) => (
          <label key={a} className="mr-3 inline-block">
            <input type="checkbox" checked={form.allergens.includes(a)} onChange={() => toggle(a)} /> {a.replace("_", " ")}
          </label>
        ))}
      </fieldset>
      <label className="block">City
        <select className="field" value={form.city} onChange={set("city")}>
          {CITIES.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="block">Default budget (₹)
        <input className="field" type="number" min="1" required value={form.budget} onChange={set("budget")} />
      </label>
      <label className="block">Address
        <input className="field" value={form.address} onChange={set("address")} />
      </label>
    </div>
  );
}
