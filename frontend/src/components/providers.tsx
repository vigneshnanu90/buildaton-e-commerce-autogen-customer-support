"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { api } from "@/lib/api";
import { uid } from "@/lib/format";
import type { Cart, ChatMessage, ChatStreamEvent, Profile, UploadedFile } from "@/lib/types";
import { liveRouteOf, PENDING_ROUTE, type RouteNode } from "@/lib/route";
import { PROFILES } from "@/lib/mock-data";
import { DEFAULT_USER_ID, getUserId, setUserId, subscribeUser } from "@/lib/session";

/* ---------- User (test profile) ---------- */
interface UserCtx {
  user: Profile;
  users: Profile[];
  switchUser: (id: string) => void;
}
const UserContext = createContext<UserCtx | null>(null);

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
  draft: string;             // the reply text streamed so far (while pending)
  liveRoute: RouteNode[];    // how far the message in flight has got (while pending)
  error: string | null;
  send: (text: string, files?: UploadedFile[]) => Promise<void>;
  files: UploadedFile[]; // everything attached in this conversation (goes with an escalation)
  push: (m: Omit<ChatMessage, "id" | "at">) => void;
  reset: () => void;
  drawerOpen: boolean;
  setDrawerOpen: (v: boolean) => void;
}
const ChatContext = createContext<ChatCtx | null>(null);

const greeting = (name: string): ChatMessage => ({
  id: "welcome",
  role: "assistant",
  agent: "managing",
  tool: "router",
  at: new Date().toISOString(),
  text: `Hi ${name}! I'm Nova, your shopping support assistant. I can track orders, manage your cart, answer questions, or connect you with our team.`,
  suggestions: ["Is my order on the way?", "Show my cart", "How do returns work?", "Talk to a human"],
});

/**
 * The chosen test profile. Switching profile remounts everything below (cart, chat, pages), so each
 * profile starts with its own cart, orders and a fresh conversation, and nothing leaks across.
 */
export function Providers({ children }: { children: React.ReactNode }) {
  const [users, setUsers] = useState<Profile[]>(PROFILES);
  // the profile picked last time (localStorage); the server render uses the default profile
  const userId = useSyncExternalStore(subscribeUser, getUserId, () => DEFAULT_USER_ID);
  useEffect(() => { api.listUsers().then(setUsers).catch(() => {}); }, []);
  const switchUser = useCallback((id: string) => setUserId(id), []);
  const user = users.find((u) => u.user_id === userId) ?? users[0];
  const value = useMemo(() => ({ user, users, switchUser }), [user, users, switchUser]);
  return (
    <UserContext.Provider value={value}>
      <UserScope key={user.user_id} user={user}>{children}</UserScope>
    </UserContext.Provider>
  );
}

function UserScope({ user, children }: { user: Profile; children: React.ReactNode }) {
  const [cart, setCart] = useState<Cart | null>(null);
  const refresh = useCallback(async () => setCart(await api.getCart()), []);
  useEffect(() => { api.getCart().then(setCart).catch(() => {}); }, []); // offline: banner in the app shell
  const count = cart?.items.reduce((s, i) => s + i.quantity, 0) ?? 0;

  const [conversationId, setConversationId] = useState(() => "conv_" + uid());
  const firstName = user.name.split(" ")[0];
  const [messages, setMessages] = useState<ChatMessage[]>(() => [greeting(firstName)]);
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [pending, setPending] = useState(false);
  const [draft, setDraft] = useState("");
  const [steps, setSteps] = useState<ChatStreamEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const busy = useRef(false);

  const push = useCallback((m: Omit<ChatMessage, "id" | "at">) => {
    setMessages((prev) => [...prev, { ...m, id: uid(), at: new Date().toISOString() }]);
  }, []);

  const send = useCallback(async (text: string, attached: UploadedFile[] = []) => {
    const t = text.trim() || (attached.length ? `Attached: ${attached.map((f) => f.filename).join(", ")}` : "");
    if (!t || busy.current) return;
    busy.current = true;
    setError(null);
    push({ role: "user", text: t, files: attached.length ? attached : undefined });
    setPending(true);
    setDraft("");
    setSteps([]);
    try {
      const res = await api.streamMessage({ conversation_id: conversationId, message: t,
        ...(attached.length ? { attachment_ids: attached.map((f) => f.attachment_id) } : {}) },
        (e) => {
          if (e.type === "delta") setDraft((d) => d + e.text);
          else {
            setSteps((s) => [...s, e]);
            setDraft(""); // text written before a tool call or handoff wasn't the reply
          }
        });
      if (attached.length) setFiles((prev) => [...prev, ...attached]);
      push({ role: "assistant", text: res.reply, agent: res.agent, tool: res.tool, attachments: res.attachments,
        suggestions: res.suggestions, safety: res.safety, usage: res.usage });
      if (res.tool === "cart") refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong. Please try again.");
    } finally {
      setPending(false);
      setDraft("");
      setSteps([]);
      busy.current = false;
    }
  }, [conversationId, push, refresh]);

  const reset = useCallback(() => {
    setConversationId("conv_" + uid());
    setMessages([greeting(firstName)]);
    setFiles([]);
    setError(null);
  }, [firstName]);

  // stable while only text streams in, so the route animation isn't restarted by every chunk
  const liveRoute = useMemo(() => (steps.length ? liveRouteOf(steps) : PENDING_ROUTE), [steps]);
  const chat = useMemo(() => ({ conversationId, messages, pending, draft, liveRoute, error, send, files, push, reset, drawerOpen, setDrawerOpen }),
    [conversationId, messages, pending, draft, liveRoute, error, send, files, push, reset, drawerOpen]);

  return (
    <CartContext.Provider value={{ cart, count, setCart, refresh }}>
      <ChatContext.Provider value={chat}>{children}</ChatContext.Provider>
    </CartContext.Provider>
  );
}

export const useUser = () => {
  const c = useContext(UserContext);
  if (!c) throw new Error("useUser outside Providers");
  return c;
};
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
