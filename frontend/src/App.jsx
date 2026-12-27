import Cart from "./components/Cart.jsx";
import { useApp } from "./context/AppContext.jsx";
import Auth from "./pages/Auth.jsx";
import Chat from "./pages/Chat.jsx";
import { Dish, Menu, Restaurants } from "./pages/Browse.jsx";
import { Confirmation, Orders, Preview } from "./pages/Orders.jsx";
import Profile from "./pages/Profile.jsx";

const PAGES = { chat: Chat, restaurants: Restaurants, menu: Menu, dish: Dish, preview: Preview, confirmation: Confirmation, orders: Orders, profile: Profile };
const NAV = [["chat", "Genie"], ["restaurants", "Restaurants"], ["orders", "Orders"], ["profile", "Profile"]];

export default function App() {
  const { token, page, setPage, signOut, error, setError } = useApp();
  if (!token) return <Auth />;
  const Page = PAGES[page.name];
  return (
    <div className="mx-auto max-w-6xl p-4">
      <header className="mb-4 flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-2xl font-black text-tomato">Twiggy</h1>
        {NAV.map(([name, label]) => (
          <button key={name} onClick={() => { setError(""); setPage({ name }); }} className={page.name === name ? "btn" : "btn-light"}>
            {label}
          </button>
        ))}
        <button className="btn-light" onClick={signOut}>Log out</button>
      </header>
      {error && <p role="alert" className="mb-3 rounded-xl bg-red-100 p-3 text-sm text-red-800">{error}</p>}
      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <main><Page key={JSON.stringify(page)} /></main>
        <Cart />
      </div>
    </div>
  );
}
