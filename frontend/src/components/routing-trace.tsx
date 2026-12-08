"use client";

import { Coins, DatabaseZap, ShieldAlert, ShieldCheck } from "lucide-react";
import { useChat } from "./providers";
import type { AgentTool } from "@/lib/types";

const TOOLS: { tool: AgentTool; label: string; agent: "order" | "support" }[] = [
  { tool: "cart", label: "Cart (append)", agent: "order" },
  { tool: "orders_xlsx", label: "Orders (.xlsx)", agent: "order" },
  { tool: "faq_docs", label: "FAQ RAG (vector)", agent: "support" },
  { tool: "gmail_escalation", label: "Gmail escalation", agent: "support" },
];

/** Live view of how the Managing Agent routed the latest reply. Mirrors the assignment's architecture. */
export function RoutingTrace() {
  const { messages, pending } = useChat();
  const last = [...messages].reverse().find((m) => m.role === "assistant");
  const blocked = pending ? null : last?.safety;
  const agent = pending || blocked ? null : last?.agent;
  const tool = pending ? null : last?.tool;
  const usage = pending ? null : last?.usage;

  // What happened in the FAQ knowledge base for this reply: retrieved from RAG, or a new answer saved to it.
  const atts = pending ? [] : last?.attachments ?? [];
  const saved = atts.find((a) => a.type === "knowledge_saved");
  const hit = atts.find((a) => a.type === "faq");
  const rag = saved?.type === "knowledge_saved"
    ? (saved.created ? "New Q&A embedded into the vector store" : "Question already in the knowledge base")
    : hit?.type === "faq" && hit.used === false
      ? "Searched vector store · no FAQ answered this"
    : hit?.type === "faq" && hit.faqs[0]?.score != null
      ? `Retrieved from vector store · ${Math.round(hit.faqs[0].score * 100)}% match${hit.match ? ` (${hit.match})` : ""}`
      : null;

  const node = (on: boolean, label: string, tone: string) => (
    <span className={`block rounded-lg border px-2.5 py-1.5 text-xs transition ${on ? `${tone} font-medium` : "border-line text-muted"}`}>{label}</span>
  );

  return (
    <div className="glass rounded-2xl p-4">
      <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muted">Behind the reply</p>
      <div className="mt-3 space-y-2">
        <p className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs ${blocked ? "border-amber/50 bg-amber/10 font-medium text-amber" : "border-line text-muted"}`}>
          {blocked ? <ShieldAlert className="size-3.5" /> : <ShieldCheck className="size-3.5" />}
          {blocked ? `Safety gate · refused (${blocked.replace("_", " ")}), logged` : "Safety gate · valid & safe?"}
        </p>
        {node(!blocked, pending ? "Managing Agent · routing…" : "Managing Agent", "border-violet/50 bg-violet/15 text-[#d6ccff]")}
        <div className="grid grid-cols-2 gap-2">
          {node(agent === "order", "Order Agent", "border-sky/50 bg-sky/10 text-sky")}
          {node(agent === "support", "Support Agent", "border-mint/50 bg-mint/10 text-mint")}
        </div>
        <div className="grid grid-cols-2 gap-2">
          {TOOLS.map((t) => (
            <span key={t.tool}>{node(tool === t.tool, t.label, t.agent === "order" ? "border-sky/50 bg-sky/10 text-sky" : "border-mint/50 bg-mint/10 text-mint")}</span>
          ))}
        </div>
        {rag && (
          <p className="rise flex items-center gap-1.5 rounded-lg border border-mint/40 bg-mint/[0.06] px-2.5 py-1.5 text-xs text-mint">
            <DatabaseZap className="size-3.5 shrink-0" /> {rag}
          </p>
        )}
        {usage && usage.total_tokens > 0 && (
          <p className="flex items-center gap-1.5 px-1 text-[11px] text-muted" data-testid="token-usage">
            <Coins className="size-3.5 shrink-0" />
            {usage.total_tokens.toLocaleString()} tokens · {usage.llm_calls} LLM call{usage.llm_calls === 1 ? "" : "s"}
          </p>
        )}
      </div>
    </div>
  );
}
