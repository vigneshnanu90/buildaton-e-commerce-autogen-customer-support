"use client";

import { useMemo } from "react";
import { Radio } from "lucide-react";
import { useChat } from "@/components/providers";
import { HOP_MS, routeOf, type RouteNode } from "@/lib/route";
import { routeRunKey, useRouteHops } from "@/lib/use-route-hops";
import { useReveal } from "./use-reveal";

type NodeId = RouteNode;
type Kind = "agent" | "data" | "user" | "gate";
// Laid out on an 840×400 canvas with clear gaps between boxes (their glow included) so nothing touches.
const NODES: Record<NodeId, { x: number; y: number; label: string; sub?: string; kind: Kind }> = {
  you: { x: 55, y: 200, label: "You", kind: "user" },
  gate: { x: 200, y: 200, label: "Safety gate", sub: "valid & safe?", kind: "gate" },
  router: { x: 360, y: 200, label: "Managing", sub: "routes the ask", kind: "agent" },
  order: { x: 545, y: 110, label: "Order specialist", sub: "orders & cart", kind: "agent" },
  support: { x: 545, y: 290, label: "Support specialist", sub: "RAG + escalation", kind: "agent" },
  orders: { x: 750, y: 50, label: "orders.xlsx", kind: "data" },
  cart: { x: 750, y: 155, label: "cart.xlsx", kind: "data" },
  faq: { x: 750, y: 245, label: "FAQ vector store", kind: "data" },
  gmail: { x: 750, y: 350, label: "Gmail", kind: "data" },
};
const EDGES: [NodeId, NodeId][] = [["you", "gate"], ["gate", "router"], ["router", "order"], ["router", "support"], ["order", "orders"], ["order", "cart"], ["support", "faq"], ["support", "gmail"]];
const TINT: Record<Kind, string> = { data: "#5ee7ff", gate: "#34d399", user: "#fbbf24", agent: "#b79cff" };

const PROMPTS = [
  { label: "Track an order", prompt: "Where is my order?" },
  { label: "Show my cart", prompt: "What's in my cart?" },
  { label: "Return policy", prompt: "What is your return policy?" },
  { label: "Reach a person", prompt: "I'd like to talk to a person" },
];

export function LiveAgentFlow() {
  const { messages, pending, liveRoute, send, setDrawerOpen } = useChat();
  const ref = useReveal<HTMLElement>();
  const last = useMemo(() => [...messages].reverse().find((m) => m.role === "assistant"), [messages]);
  const asked = messages.some((m) => m.role === "user");
  const path = useMemo(() => (pending ? liveRoute : routeOf(asked ? last : undefined)), [pending, liveRoute, last, asked]);
  // hop by hop; when the reply arrives the route carries on from Managing instead of replaying from "You"
  const hop = useRouteHops(path, routeRunKey(messages), HOP_MS, 150);

  const lit = new Set(path.slice(0, hop + 1));
  const litEdges = new Set(path.slice(1, hop + 1).map((n, i) => `${path[i]}-${n}`));
  const from = NODES[path[Math.max(0, hop - 1)] ?? "you"];
  const to = NODES[path[Math.max(0, hop)] ?? "you"];
  const done = !pending && hop >= path.length - 1 && path.length > 2;
  // the badge sits on the last agent that handled the reply
  const agentId = [...path].reverse().find((id) => NODES[id].kind === "agent");
  const toolNode = done && agentId ? NODES[agentId] : null;

  const working = pending && liveRoute.includes("order") ? "The order specialist is on it…"
    : pending && liveRoute.includes("support") ? "The support specialist is on it…" : null;
  const status = working ?? (pending ? "Routing your message…"
    : !asked ? "Ask something to watch the route light up"
    : last?.safety ? `Stopped at the safety gate (${last.safety.replace("_", " ")})`
    : last?.agent === "order" ? "Handled by the order specialist"
    : last?.agent === "support" ? "Handled by the support specialist"
    : "Answered by the managing agent");

  return (
    <section ref={ref} id="agents" className="relative scroll-mt-16 py-16 md:py-20" aria-label="Live route">
      <div className="glow left-1/2 top-16 h-[560px] w-[min(920px,100%)] -translate-x-1/2" />
      <div className="relative">
        <div className="reveal mx-auto max-w-3xl text-center">
          <p className="eyebrow">Live route</p>
          <h2 className="mt-4 font-display text-[clamp(2rem,4.4vw,3.4rem)] font-bold leading-tight tracking-tight">
            Three specialists. <span className="text-grad">One conversation.</span>
          </h2>
          <p className="mt-4 text-white/60">Every message passes a safety check, then the managing agent hands it to the right specialist. This map follows your real chat.</p>
        </div>

        <div id="agents-map" className="reveal glass mx-auto mt-10 max-w-5xl scroll-mt-20 rounded-[28px] p-4 shadow-[0_40px_120px_-50px_rgba(124,92,255,.9)] md:p-6" style={{ "--d": ".15s" } as React.CSSProperties}>
          <div className="mb-2 flex items-center justify-center gap-2 text-sm text-white/70" aria-live="polite">
            <Radio className={`size-4 ${pending ? "animate-pulse text-aqua" : "text-lilac"}`} /> {status}
          </div>
          <svg viewBox="0 0 840 400" className="mx-auto block h-auto w-full" style={{ maxHeight: "calc(100svh - 15rem)" }} role="img" aria-label="How your last message travelled through NovaShop's agents">
            <defs>
              <linearGradient id="flowLit" x1="0" x2="1"><stop offset="0" stopColor="#8b6cff" /><stop offset="1" stopColor="#5ee7ff" /></linearGradient>
            </defs>
            {EDGES.map(([a, b]) => {
              const A = NODES[a], B = NODES[b], on = litEdges.has(`${a}-${b}`);
              const mx = (A.x + B.x) / 2;
              const d = `M${A.x} ${A.y} C${mx} ${A.y}, ${mx} ${B.y}, ${B.x} ${B.y}`;
              return (
                <g key={a + b}>
                  <path d={d} fill="none" stroke="rgba(255,255,255,.1)" strokeWidth={1.5} />
                  <path d={d} pathLength={1} fill="none" stroke="url(#flowLit)" strokeWidth={2.5} strokeLinecap="round" className={`edge-lit ${on ? "on" : ""}`} opacity={on ? 1 : 0} />
                </g>
              );
            })}

            {hop > 0 && (
              <circle key={`${path.join()}-${hop}`} r={6} fill="#fff" stroke="rgba(255,255,255,.35)" strokeWidth={8}>
                <animate attributeName="cx" from={from.x} to={to.x} dur={`${HOP_MS}ms`} fill="freeze" />
                <animate attributeName="cy" from={from.y} to={to.y} dur={`${HOP_MS}ms`} fill="freeze" />
              </circle>
            )}

            {(Object.keys(NODES) as NodeId[]).map((id) => {
              const n = NODES[id], on = lit.has(id);
              const w = n.kind === "data" ? 132 : n.kind === "user" ? 84 : 140, h = n.sub ? 52 : 40;
              const tint = id === "gate" && !pending && last?.safety && asked ? "#fbbf24" : TINT[n.kind];
              return (
                <g key={id} data-testid={`flow-${id}`} data-on={on}>
                  {on && <rect x={n.x - w / 2 - 3} y={n.y - h / 2 - 3} width={w + 6} height={h + 6} rx={16} fill="none" stroke={tint} strokeOpacity={0.3} strokeWidth={6} />}
                  <rect x={n.x - w / 2} y={n.y - h / 2} width={w} height={h} rx={13}
                    fill={on ? "rgba(20,16,40,.95)" : "rgba(255,255,255,.03)"} stroke={on ? tint : "rgba(255,255,255,.12)"} strokeWidth={on ? 1.6 : 1}
                    style={{ transition: "all .35s" }} />
                  <text x={n.x} y={n.y + (n.sub ? -4 : 5)} textAnchor="middle" className="font-display" fontSize={13} fontWeight={600} fill={on ? "#fff" : "rgba(255,255,255,.55)"} style={{ transition: "fill .35s" }}>{n.label}</text>
                  {n.sub && <text x={n.x} y={n.y + 14} textAnchor="middle" fontSize={10.5} fill="rgba(255,255,255,.45)">{n.sub}</text>}
                </g>
              );
            })}

            {toolNode && last?.usage && (
              <g className="rise">
                <rect x={toolNode.x - 74} y={toolNode.y + (toolNode.y < 200 ? -58 : 32)} width={148} height={24} rx={12} fill="#8b6cff" />
                <text x={toolNode.x} y={toolNode.y + (toolNode.y < 200 ? -42 : 48)} textAnchor="middle" fontFamily="ui-monospace, monospace" fontSize={11} fill="#fff">
                  {last.usage.total_tokens.toLocaleString()} tokens · {last.usage.llm_calls} call{last.usage.llm_calls === 1 ? "" : "s"}
                </text>
              </g>
            )}
          </svg>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            {PROMPTS.map((p) => (
              <button key={p.label} disabled={pending} onClick={() => { setDrawerOpen(true); send(p.prompt); }}
                className="rounded-full bg-white/5 px-3.5 py-1.5 text-xs text-white/70 transition hover:bg-violet hover:text-white disabled:opacity-50">
                Try: {p.label.toLowerCase()}
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
