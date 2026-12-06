"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { uid } from "@/lib/format";
import type { Cart, ChatMessage } from "@/lib/types";
import { CUSTOMER } from "@/lib/mock-data";

/* ---------- Cart ---------- */
interface CartCtx {
  cart: Cart | null;
  count: number;
  setCart: (c: Cart) => void;
  refresh: () => Promise<void>;
}
const CartContext = createContext<CartCtx | null>(null);

/* ---------- Chat ---------- */
interface ChatCtx {
  conversationId: string;
  messages: ChatMessage[];
  pending: boolean;
  error: string | null;
  send: (text: string) => Promise<void>;
  push: (m: Omit<ChatMessage, "id" | "at">) => void;
  reset: () => void;
  drawerOpen: boolean;
  setDrawerOpen: (v: boolean) => void;
}
const ChatContext = createContext<ChatCtx | null>(null);

const greeting = (): ChatMessage => ({
  id: "welcome",
  role: "assistant",
  agent: "managing",
  tool: "router",
  at: new Date().toISOString(),
  text: `Hi ${CUSTOMER.name}! I'm Nova, your shopping support assistant. I can track orders, manage your cart, answer questions, or connect you with our team.`,
  suggestions: ["Is my order on the way?", "Show my cart", "How do returns work?", "Talk to a human"],
});

export function Providers({ children }: { children: React.ReactNode }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const refresh = useCallback(async () => setCart(await api.getCart()), []);
  useEffect(() => { api.getCart().then(setCart).catch(() => {}); }, []); // offline: banner in the app shell
  const count = cart?.items.reduce((s, i) => s + i.quantity, 0) ?? 0;

  const [conversationId, setConversationId] = useState(() => "conv_" + uid());
  const [messages, setMessages] = useState<ChatMessage[]>(() => [greeting()]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const busy = useRef(false);

  const push = useCallback((m: Omit<ChatMessage, "id" | "at">) => {
    setMessages((prev) => [...prev, { ...m, id: uid(), at: new Date().toISOString() }]);
  }, []);

  const send = useCallback(async (text: string) => {
    const t = text.trim();
    if (!t || busy.current) return;
    busy.current = true;
    setError(null);
    push({ role: "user", text: t });
    setPending(true);
    try {
      const res = await api.sendMessage({ conversation_id: conversationId, message: t });
      push({ role: "assistant", text: res.reply, agent: res.agent, tool: res.tool, attachments: res.attachments, suggestions: res.suggestions });
      if (res.tool === "cart") refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong. Please try again.");
    } finally {
      setPending(false);
      busy.current = false;
    }
  }, [conversationId, push, refresh]);

  const reset = useCallback(() => {
    setConversationId("conv_" + uid());
    setMessages([greeting()]);
    setError(null);
  }, []);

  const chat = useMemo(() => ({ conversationId, messages, pending, error, send, push, reset, drawerOpen, setDrawerOpen }),
    [conversationId, messages, pending, error, send, push, reset, drawerOpen]);

  return (
    <CartContext.Provider value={{ cart, count, setCart, refresh }}>
      <ChatContext.Provider value={chat}>{children}</ChatContext.Provider>
    </CartContext.Provider>
  );
}

export const useCart = () => {
  const c = useContext(CartContext);
  if (!c) throw new Error("useCart outside Providers");
  return c;
};
export const useChat = () => {
  const c = useContext(ChatContext);
  if (!c) throw new Error("useChat outside Providers");
  return c;
};
