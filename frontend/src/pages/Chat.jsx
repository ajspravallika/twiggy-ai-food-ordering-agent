import { useState } from "react";
import { useApp } from "../context/AppContext.jsx";
import { streamChat } from "../services/api.js";

function Recommendations({ list }) {
  const { setPage } = useApp();
  return (
    <div className="flex gap-2 overflow-x-auto">
      {list.slice(0, 5).map((r) => (
        <button key={r.restaurant_id} className="card min-w-44 text-left text-sm" onClick={() => setPage({ name: "menu", id: r.restaurant_id, title: r.name })}>
          <b>{r.name}</b>
          <span className="block text-ink/60">★ {r.rating} · {r.eta_minutes} min</span>
          {r.matches.slice(0, 2).map((d) => <span key={d.dish_id} className="block">{d.name} ₹{d.price}</span>)}
        </button>
      ))}
    </div>
  );
}

export default function Chat() {
  const { token, sessionId, messages, setMessages, setCart, api, run } = useApp();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const add = (message) => setMessages((all) => [...all, message]);

  const send = async (message) => {
    if (!message.trim() || busy) return;
    setText("");
    setBusy(true);
    add({ role: "user", text: message });
    await run(async () => {
      let confirmable = false;
      await streamChat(token, { message, session_id: sessionId }, (event) => {
        if (event.type === "cart") setCart(event.cart);
        if (event.type === "tool") add({ role: "tool", ...event });
        if (event.type === "preview" || event.result?.status === "needs_second_confirmation") confirmable = true;
        if (event.type === "reply") add({ role: "genie", text: event.text, confirmable });
      });
      setCart(await api("/api/cart"));
    });
    setBusy(false);
  };

  return (
    <div className="card flex h-[75vh] flex-col">
      <div className="flex-1 space-y-2 overflow-y-auto" aria-live="polite">
        {!messages.length && <p className="text-ink/60">Try: “spicy vegetarian food under ₹300, no peanuts”.</p>}
        {messages.map((m, i) => {
          if (m.role === "tool") {
            const found = m.name === "search_restaurants" && m.ok ? m.result.result : null;
            return (
              <div key={i} className="space-y-2">
                <details className="text-xs text-ink/60">
                  <summary>{m.ok ? "✓" : "✗"} {m.name}</summary>
                  <pre className="max-h-40 overflow-auto">{JSON.stringify({ args: m.args, result: m.result }, null, 1)}</pre>
                </details>
                {found && <Recommendations list={found} />}
              </div>
            );
          }
          return (
            <div key={i} className={`max-w-[85%] rounded-2xl p-3 text-sm whitespace-pre-wrap ${m.role === "user" ? "ml-auto bg-tomato text-white" : "bg-orange-50"}`}>
              {m.text}
              {m.confirmable && i === messages.length - 1 && (
                <div className="mt-2 flex gap-2">
                  <button className="btn" onClick={() => send("yes")}>Yes, place it</button>
                  <button className="btn-light" onClick={() => send("no")}>No</button>
                </div>
              )}
            </div>
          );
        })}
        {busy && <p className="text-sm text-ink/60">Genie is working…</p>}
      </div>
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <input className="field" aria-label="Message Genie" placeholder="What would you like to eat?" value={text} onChange={(e) => setText(e.target.value)} />
        <button className="btn" disabled={busy}>Send</button>
      </form>
    </div>
  );
}
