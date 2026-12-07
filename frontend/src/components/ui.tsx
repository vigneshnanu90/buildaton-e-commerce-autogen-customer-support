import type { AgentName, AgentTool, OrderStatus, PaymentStatus } from "@/lib/types";
import { STATUS_LABEL } from "@/lib/format";

export function Card({ className = "", children, ...rest }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={`glass rounded-2xl ${className}`} {...rest}>{children}</div>;
}

const STATUS_STYLE: Record<OrderStatus, string> = {
  placed: "bg-sky/15 text-sky",
  processing: "bg-amber/15 text-amber",
  shipped: "bg-sky/15 text-sky",
  out_for_delivery: "bg-mint/15 text-mint",
  delivered: "bg-white/10 text-[#d8d6f5]",
  cancelled: "bg-red-400/15 text-red-300",
};

const PAYMENT_STYLE: Record<PaymentStatus, string> = {
  paid: "bg-mint/15 text-mint", pending: "bg-amber-400/15 text-amber-300",
  refunded: "bg-sky/15 text-sky", failed: "bg-red-400/15 text-red-300",
};

export function PaymentPill({ status }: { status: PaymentStatus }) {
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ${PAYMENT_STYLE[status]}`}>Payment {status}</span>;
}

export function StatusPill({ status }: { status: OrderStatus }) {
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLE[status]}`}>{STATUS_LABEL[status]}</span>;
}

const AGENT_LABEL: Record<AgentName, string> = { managing: "Managing Agent", order: "Order Agent", support: "Support Agent" };
const TOOL_LABEL: Record<AgentTool, string> = {
  router: "routing", cart: "cart", orders_xlsx: "order records", faq_docs: "FAQ knowledge base", gmail_escalation: "Gmail escalation",
  safety_gate: "safety gate",
};
const AGENT_STYLE: Record<AgentName, string> = {
  managing: "border-violet/40 text-[#c9bcff]",
  order: "border-sky/40 text-sky",
  support: "border-mint/40 text-mint",
};

/** Shows which agent in the architecture answered: makes the multi-agent routing visible in demos. */
export function AgentBadge({ agent, tool }: { agent: AgentName; tool?: AgentTool }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10.5px] font-medium ${AGENT_STYLE[agent]}`}>
      {AGENT_LABEL[agent]}{tool && tool !== "router" ? <span className="text-muted">· {TOOL_LABEL[tool]}</span> : null}
    </span>
  );
}

/** Vector similarity of a FAQ to the question, e.g. "87% match". */
export function MatchChip({ score, match }: { score: number; match?: "strong" | "weak" | "none" | null }) {
  const tone = match === "strong" || (!match && score >= 0.6) ? "bg-mint/15 text-mint" : "bg-amber/15 text-amber";
  return <span title="Cosine similarity from the vector search" className={`rounded-full px-2 py-0.5 text-[10.5px] font-medium ${tone}`}>{Math.round(score * 100)}% match</span>;
}

/** Marks an FAQ the Support Agent added to the knowledge base from a chat answer. */
export function LearnedChip() {
  return <span title="Answer added to the knowledge base from a chat" className="rounded-full border border-mint/40 px-2 py-0.5 text-[10.5px] font-medium text-mint">Learned from chat</span>;
}

export function SectionTitle({ eyebrow, title, sub }: { eyebrow?: string; title: string; sub?: string }) {
  return (
    <div className="mb-6">
      {eyebrow && <p className="mb-1 text-xs font-semibold uppercase tracking-[0.14em] text-violet">{eyebrow}</p>}
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
      {sub && <p className="mt-2 max-w-2xl text-muted">{sub}</p>}
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-white/[0.06] ${className}`} />;
}
