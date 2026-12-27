import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { request } from "../services/api.js";

const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);
const EMPTY = { items: [], subtotal: 0, delivery_fee: 0, total: 0 };

export function AppProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("token"));
  const [cart, setCart] = useState(EMPTY);
  const [page, setPage] = useState({ name: "chat" });
  const [messages, setMessages] = useState([]);
  const [error, setError] = useState("");
  const [sessionId] = useState(() => crypto.randomUUID());

  const signIn = (value) => {
    localStorage.setItem("token", value);
    setToken(value);
  };
  const signOut = useCallback(() => {
    localStorage.removeItem("token");
    setToken(null);
    setCart(EMPTY);
    setMessages([]);
    setPage({ name: "chat" });
  }, []);

  const api = useCallback(
    async (path, method, body) => {
      try {
        return await request(path, token, method, body);
      } catch (e) {
        if (e.status === 401) signOut();
        throw e;
      }
    },
    [token, signOut]
  );

  // Runs an action and shows any error in the banner.
  const run = useCallback(async (action) => {
    setError("");
    try {
      return await action();
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    if (token) run(async () => setCart(await api("/api/cart")));
  }, [token, api, run]);

  const value = { token, signIn, signOut, api, run, cart, setCart, page, setPage, messages, setMessages, error, setError, sessionId };
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
