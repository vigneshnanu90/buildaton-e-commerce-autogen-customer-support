import type { Cart, ChatRequest, ChatResponse, EscalationRequest, EscalationTicket, Faq, KnowledgeStats, Order } from "../types";
import { httpApi } from "./http";
import { mockApi } from "./mock";

/** Everything the UI needs from the backend. Components only ever import `api` from here. */
export interface SupportApi {
  sendMessage(req: ChatRequest): Promise<ChatResponse>;
  listOrders(email: string): Promise<Order[]>;
  getOrder(id: string): Promise<Order>;
  getCart(): Promise<Cart>;
  addToCart(product_id: string, quantity?: number): Promise<Cart>;
  updateCartItem(item_id: string, quantity: number): Promise<Cart>;
  removeCartItem(item_id: string): Promise<Cart>;
  searchFaqs(q?: string): Promise<Faq[]>;
  faqStats(): Promise<KnowledgeStats>;
  escalate(req: EscalationRequest): Promise<EscalationTicket>;
}

export const USE_MOCK = process.env.NEXT_PUBLIC_USE_MOCK !== "false";
export const api: SupportApi = USE_MOCK ? mockApi : httpApi;
