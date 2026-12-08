"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight, DatabaseZap, FileText, MapPin, PackageX } from "lucide-react";
import type { ChatAttachment, Order } from "@/lib/types";
import { money } from "@/lib/format";
import { ProductCard } from "../products";
import { LearnedChip, MatchChip, PaymentPill, StatusPill } from "../ui";
import { OrderTimeline } from "../order-timeline";
import { EscalationForm, TicketConfirmation } from "../escalation-form";
import { useChat } from "../providers";

/** Event the home page listens for: show this order on the Live Tracking road and scroll there. */
export const TRACK_ORDER_EVENT = "nova:track-order";

export function Attachment({ a }: { a: ChatAttachment }) {
  const { conversationId, setDrawerOpen } = useChat();
  const onHome = usePathname() === "/";
  const showOnTracker = (order: Order) => {
    if (!window.matchMedia("(min-width: 1024px)").matches) setDrawerOpen(false); // the chat covers the page on phones
    window.dispatchEvent(new CustomEvent<Order>(TRACK_ORDER_EVENT, { detail: order }));
  };
  switch (a.type) {
    case "order":
      return (
        <div className="rounded-xl border border-line bg-white/[0.03] p-3">
          <Link href={`/orders?id=${a.order.order_id}`} className="flex items-center gap-3 rounded-lg hover:bg-white/[0.03]">
            <span className="grid size-12 place-items-center rounded-lg bg-white/10 text-2xl">{a.order.product_image}</span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">Order #{a.order.order_id}</p>
              <p className="truncate text-xs text-muted">{a.order.product_name} · {money(a.order.total)}</p>
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <StatusPill status={a.order.status} />
                {a.order.payment_status && <PaymentPill status={a.order.payment_status} />}
              </div>
              {a.order.tracking_number && <p className="mt-1 truncate text-[11px] text-muted">{a.order.carrier} · {a.order.tracking_number}</p>}
            </div>
            <ChevronRight className="size-4 text-muted" />
          </Link>
          <div className="mt-3 border-t border-line pt-3"><OrderTimeline order={a.order} /></div>
          {onHome && a.order.timeline.length > 1 && (
            <button onClick={() => showOnTracker(a.order)}
              className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-line py-2 text-xs text-[#c9bcff] transition hover:border-lilac/50 hover:bg-white/[0.04]">
              <MapPin className="size-3.5" /> View on tracker
            </button>
          )}
        </div>
      );
    case "cart":
      return (
        <div className="rounded-xl border border-line bg-white/[0.03] p-3">
          <ul className="space-y-2">
            {a.cart.items.map((i) => (
              <li key={i.item_id} className="flex items-center gap-2 text-sm">
                <span className="text-lg">{i.image}</span>
                <span className="flex-1 truncate">{i.name} <span className="text-muted">× {i.quantity}</span></span>
                <span>{money(i.price * i.quantity)}</span>
              </li>
            ))}
          </ul>
          <div className="mt-3 flex items-center justify-between border-t border-line pt-2 text-sm">
            <span className="text-muted">Subtotal</span><span className="font-semibold">{money(a.cart.subtotal)}</span>
          </div>
          <Link href="/cart" className="mt-2 block text-center text-sm text-violet hover:underline">Open cart</Link>
        </div>
      );
    case "faq": {
      const top = a.faqs[0];
      if (a.used === false) // the agent answered from general knowledge: these FAQs are only related
        return (
          <div className="rounded-xl border border-line bg-white/[0.03] p-3">
            <p className="mb-1.5 flex items-center gap-1.5 text-xs text-muted">
              <FileText className="size-3.5" /> Related in the knowledge base (didn&apos;t cover this question)
            </p>
            <ul className="space-y-1">
              {a.faqs.map((f) => (
                <li key={f.id} className="flex items-center gap-2">
                  <Link href={`/faqs?open=${f.id}`} className="text-sm text-[#c9bcff] hover:underline">{f.question}</Link>
                  {f.score != null && <span className="text-[10.5px] text-muted">{Math.round(f.score * 100)}%</span>}
                </li>
              ))}
            </ul>
          </div>
        );
      return (
        <div className="rounded-xl border border-line bg-white/[0.03] p-3">
          <p className="mb-1.5 flex flex-wrap items-center gap-1.5 text-xs text-muted">
            <FileText className="size-3.5" /> {a.retrieval === "vector" ? "Retrieved from the knowledge base" : "From"} · {top.source}
            {top.score != null && <MatchChip score={top.score} match={a.match} />}
            {top.origin === "learned" && <LearnedChip />}
          </p>
          <Link href={`/faqs?open=${top.id}`} className="text-sm text-[#c9bcff] hover:underline">{top.question}</Link>
          {a.faqs.length > 1 && (
            <>
              <p className="mt-2 text-xs text-muted">Related</p>
              <ul className="mt-1 space-y-1">
                {a.faqs.slice(1).map((f) => (
                  <li key={f.id} className="flex items-center gap-2">
                    <Link href={`/faqs?open=${f.id}`} className="text-sm text-[#c9bcff] hover:underline">{f.question}</Link>
                    {f.score != null && <span className="text-[10.5px] text-muted">{Math.round(f.score * 100)}%</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      );
    }
    case "knowledge_saved":
      return (
        <div className="rounded-xl border border-mint/40 bg-mint/[0.06] p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-mint">
            <DatabaseZap className="size-3.5" /> {a.created ? "New answer added to the FAQ knowledge base" : "Already in the FAQ knowledge base"}
          </p>
          <p className="mt-1.5 text-sm font-medium">{a.faq.question}</p>
          <p className="mt-1 text-xs text-muted">
            {a.faq.category} · {a.created ? "embedded into the vector store; the next customer who asks gets this answer from RAG" : "nothing new was added"}
          </p>
          <Link href={`/faqs?open=${a.faq.id}`} className="mt-2 inline-block text-xs text-[#c9bcff] hover:underline">View in Help center</Link>
        </div>
      );
    case "escalation_form":
      return <EscalationForm compact orderId={a.order_id} conversationId={conversationId} />;
    case "escalation_ticket":
      return <TicketConfirmation compact ticket={a.ticket} duplicate={a.duplicate} />;
    case "products":
      return (
        <div className="rounded-xl border border-line bg-white/[0.03] p-3" data-testid="products-card">
          {a.out_of_stock && (
            <p className="mb-2 flex items-center gap-1.5 text-xs text-amber">
              <PackageX className="size-3.5" /> {a.out_of_stock.name} ({a.out_of_stock.brand}) is out of stock · in stock from other brands:
            </p>
          )}
          <ul className="space-y-2">
            {a.products.map((p) => <li key={p.product_id}><ProductCard product={p} compact /></li>)}
          </ul>
        </div>
      );
  }
}
