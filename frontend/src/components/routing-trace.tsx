"use client";

import { useChat } from "./providers";
import type { AgentTool } from "@/lib/types";

const TOOLS: { tool: AgentTool; label: string; agent: "order" | "support" }[] = [
  { tool: "cart", label: "Cart (append)", agent: "order" },
  { tool: "orders_xlsx", label: "Orders (.xlsx)", agent: "order" },
  { tool: "faq_docs", label: "FAQ documents", agent: "support" },
  { tool: "gmail_escalation", label: "Gmail escalation", agent: "support" },
];

/** Live view of how the Managing Agent routed the latest reply. Mirrors the assignment's architecture. */
export function RoutingTrace() {
  const { messages, pending } = useChat();
  const last = [...messages].reverse().find((m) => m.role === "assistant");
  const agent = pending ? null : last?.agent;
  const tool = pending ? null : last?.tool;

  const node = (on: boolean, label: string, tone: string) => (
    <span className={`block rounded-lg border px-2.5 py-1.5 text-xs transition ${on ? `${tone} font-medium` : "border-line text-muted"}`}>{label}</span>
  );

  return (
    <div className="glass rounded-2xl p-4">
      <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muted">Behind the reply</p>
      <div className="mt-3 space-y-2">
        {node(true, pending ? "Managing Agent · routing…" : "Managing Agent", "border-violet/50 bg-violet/15 text-[#d6ccff]")}
        <div className="grid grid-cols-2 gap-2">
          {node(agent === "order", "Order Agent", "border-sky/50 bg-sky/10 text-sky")}
          {node(agent === "support", "Support Agent", "border-mint/50 bg-mint/10 text-mint")}
        </div>
        <div className="grid grid-cols-2 gap-2">
          {TOOLS.map((t) => (
            <span key={t.tool}>{node(tool === t.tool, t.label, t.agent === "order" ? "border-sky/50 bg-sky/10 text-sky" : "border-mint/50 bg-mint/10 text-mint")}</span>
          ))}
        </div>
      </div>
    </div>
  );
}
