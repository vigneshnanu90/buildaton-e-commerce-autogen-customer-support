import type { AgentName, AgentTool, ChatMessage, ChatStreamEvent } from "./types";

/** The stops a message can pass through: the customer, the safety gate, the agents and their data stores. */
export type RouteNode = "you" | "gate" | "router" | "order" | "support" | "orders" | "cart" | "faq" | "gmail";

/** How long one hop of the route animation takes (shared by the Live Route diagram and the chat strip). */
export const HOP_MS = 480;

const TOOL_NODE: Partial<Record<NonNullable<ChatMessage["tool"]>, RouteNode>> = {
  orders_xlsx: "orders", cart: "cart", faq_docs: "faq", gmail_escalation: "gmail",
};

/** The route a real reply took, read from the agent / tool / safety fields the backend returns. */
export function routeOf(m: Pick<ChatMessage, "agent" | "tool" | "safety"> | undefined): RouteNode[] {
  if (!m) return [];
  if (m.safety) return ["you", "gate"];
  const path: RouteNode[] = ["you", "gate", "router"];
  if (m.agent === "order") path.push("order");
  if (m.agent === "support") path.push("support");
  const data = m.tool ? TOOL_NODE[m.tool] : undefined;
  if (data) {
    // a data node hangs off its own specialist even if the reply came back through the router
    const owner: RouteNode = data === "orders" || data === "cart" ? "order" : "support";
    if (path.at(-1) !== owner) path.push(owner);
    path.push(data);
  }
  return path;
}

/** While a message is in flight we only know it has reached the managing agent. */
export const PENDING_ROUTE: RouteNode[] = ["you", "gate", "router"];

/** Where a streamed reply has got to so far: the specialist working on it and the data it last touched. */
export function liveRouteOf(events: ChatStreamEvent[]): RouteNode[] {
  let agent: AgentName | undefined;
  let tool: AgentTool | undefined;
  for (const e of events) {
    if (e.type !== "step" || !e.agent) continue;
    if (e.handoff) { if (e.handoff !== "managing") agent = e.handoff; continue; }
    if (e.agent !== "managing") agent = e.agent;
    if (e.tool && e.source && !e.error) tool = e.source;
  }
  return routeOf({ agent, tool });
}
