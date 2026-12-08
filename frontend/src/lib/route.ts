import type { ChatMessage } from "./types";

/** The stops a message can pass through: the customer, the safety gate, the agents and their data stores. */
export type RouteNode = "you" | "gate" | "router" | "order" | "support" | "orders" | "cart" | "faq" | "gmail";

/** How long one hop of the route animation takes (shared by the Live Route diagram and the chat strip). */
export const HOP_MS = 480;

const TOOL_NODE: Partial<Record<NonNullable<ChatMessage["tool"]>, RouteNode>> = {
  orders_xlsx: "orders", cart: "cart", faq_docs: "faq", gmail_escalation: "gmail",
};

/** The route a real reply took, read from the agent / tool / safety fields the backend returns. */
export function routeOf(m: ChatMessage | undefined): RouteNode[] {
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
