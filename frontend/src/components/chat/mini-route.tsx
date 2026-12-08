"use client";

import { useMemo } from "react";
import { BookOpen, Bot, Database, Mail, Package, ShieldCheck, ShieldAlert, ShoppingCart, User, Workflow } from "lucide-react";
import { useChat } from "@/components/providers";
import { HOP_MS, routeOf, type RouteNode } from "@/lib/route";
import { routeRunKey, useRouteHops } from "@/lib/use-route-hops";

type Slot = { key: string; label: string; icon: React.ComponentType<{ className?: string }>; node?: RouteNode; tone: string };

const SPECIALIST: Partial<Record<RouteNode, Omit<Slot, "key">>> = {
  order: { label: "Order", icon: Package, node: "order", tone: "lilac" },
  support: { label: "Support", icon: Bot, node: "support", tone: "lilac" },
};
const DATA: Partial<Record<RouteNode, Omit<Slot, "key">>> = {
  orders: { label: "orders.xlsx", icon: Database, node: "orders", tone: "aqua" },
  cart: { label: "cart.xlsx", icon: ShoppingCart, node: "cart", tone: "aqua" },
  faq: { label: "FAQ RAG", icon: BookOpen, node: "faq", tone: "aqua" },
  gmail: { label: "Gmail", icon: Mail, node: "gmail", tone: "aqua" },
};
const TONE: Record<string, string> = {
  amber: "border-amber/60 bg-amber/15 text-amber",
  mint: "border-mint/60 bg-mint/15 text-mint",
  lilac: "border-lilac/60 bg-violet/20 text-white",
  aqua: "border-aqua/60 bg-aqua/15 text-aqua",
};

/**
 * The Live Route in miniature, pinned to the top of the chat: every reply lights up the path it took
 * (you → safety gate → managing agent → specialist → data store) right next to the conversation,
 * so nothing on the page has to scroll to show it.
 */
export function MiniRoute() {
  const { messages, pending, liveRoute } = useChat();
  const last = useMemo(() => [...messages].reverse().find((m) => m.role === "assistant"), [messages]);
  const asked = messages.some((m) => m.role === "user");
  const path = useMemo(() => (pending ? liveRoute : asked ? routeOf(last) : []), [pending, liveRoute, asked, last]);
  const blocked = !pending && asked && !!last?.safety;

  const specialist = path.find((n) => SPECIALIST[n]);
  const data = path.find((n) => DATA[n]);
  const slots: Slot[] = [
    { key: "you", label: "You", icon: User, node: "you", tone: "amber" },
    { key: "gate", label: blocked ? "Refused" : "Safety", icon: blocked ? ShieldAlert : ShieldCheck, node: "gate", tone: blocked ? "amber" : "mint" },
    { key: "router", label: "Manager", icon: Workflow, node: "router", tone: "lilac" },
    { key: "agent", ...(specialist ? SPECIALIST[specialist]! : { label: "Specialist", icon: Bot, tone: "lilac" }) },
    { key: "data", ...(data ? DATA[data]! : { label: "Data", icon: Database, tone: "aqua" }) },
  ];

  // light the hops one after another, like the big diagram
  // (continues from Managing when the reply arrives; restarts only for a new question)
  const hop = useRouteHops(path, routeRunKey(messages), HOP_MS * 0.7, 80);
  const lit = new Set(path.slice(0, hop + 1));
  const isOn = (s: Slot) => !!s.node && lit.has(s.node);

  return (
    <div className="mb-2 rounded-2xl border border-line bg-white/[.03] px-3 py-2" aria-label="Route of the last reply" data-testid="mini-route">
      <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">
        <span>Live route</span>
        <span className={pending ? "animate-pulse text-aqua" : ""}>{pending ? "routing…" : !asked ? "ask something" : blocked ? "stopped" : "done"}</span>
      </div>
      <ol className="flex items-center">
        {slots.map((s, i) => {
          const on = isOn(s);
          const Icon = s.icon;
          const nextOn = i < slots.length - 1 && isOn(slots[i + 1]);
          return (
            <li key={s.key} className={`flex min-w-0 items-center ${i < slots.length - 1 ? "flex-1" : "shrink"}`} data-on={on} data-testid={`mini-${s.key}`}>
              <span title={s.label}
                className={`flex ${i < slots.length - 1 ? "shrink-0" : "min-w-0"} items-center gap-1 rounded-full border px-1.5 py-1 text-[10.5px] font-medium transition-colors duration-300 ${on ? TONE[s.tone] : "border-line text-muted"} ${on && pending && s.node === "router" ? "animate-pulse" : ""}`}>
                <Icon className="size-3 shrink-0" />
                <span className="truncate">{s.label}</span>
              </span>
              {i < slots.length - 1 && (
                <span className="mx-0.5 h-0.5 min-w-1.5 flex-1 overflow-hidden rounded-full bg-white/10">
                  <span className="block h-full origin-left bg-gradient-to-r from-violet to-aqua transition-transform duration-300 ease-out"
                    style={{ transform: `scaleX(${nextOn ? 1 : 0})` }} />
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
