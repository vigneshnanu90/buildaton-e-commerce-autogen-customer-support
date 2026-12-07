"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronRight, CircleHelp, Headset, Package, RotateCcw, ShoppingCart, Truck } from "lucide-react";
import { ChatPanel } from "@/components/chat/chat-panel";
import { HeroVisual } from "@/components/three/hero-visual";
import { RoutingTrace } from "@/components/routing-trace";
import { useChat, useUser } from "@/components/providers";
import { Card, Skeleton, StatusPill } from "@/components/ui";
import { OrderTimeline } from "@/components/order-timeline";
import { api } from "@/lib/api";
import { money } from "@/lib/format";
import type { Faq, Order } from "@/lib/types";

const QUICK_ACTIONS = [
  { label: "Track an order", prompt: "Where is my order?", icon: Truck },
  { label: "Modify or cancel", prompt: "Can I change or cancel my order?", icon: Package },
  { label: "Returns & refunds", prompt: "How do I return an item?", icon: RotateCcw },
  { label: "Cart help", prompt: "Show my cart", icon: ShoppingCart },
];

const QUICK_SUPPORT = [
  { href: "/orders", title: "Orders", sub: "Track, change, or return orders", icon: Package },
  { href: "/cart", title: "Cart", sub: "Review items and checkout", icon: ShoppingCart },
  { href: "/faqs", title: "FAQs", sub: "Answers from our help docs", icon: CircleHelp },
  { href: "/support", title: "Contact support", sub: "Email a person on our team", icon: Headset },
];

export default function AssistantHome() {
  const { send, pending } = useChat();
  const { user } = useUser();
  const [order, setOrder] = useState<Order | null>(null);
  const [faqs, setFaqs] = useState<Faq[] | null>(null);

  useEffect(() => {
    // Failures (backend down) are reported by the offline banner in the app shell.
    api.listOrders(user.email).then((os) => setOrder(os.find((o) => o.status !== "delivered") ?? os[0] ?? null)).catch(() => {});
    api.searchFaqs().then((f) => setFaqs(f.slice(0, 4))).catch(() => setFaqs([]));
  }, [user.email]);

  return (
    <div className="space-y-6">
      {/* Hero */}
      <section className="grid items-center gap-4 lg:grid-cols-[1fr_380px]">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-[0.14em] text-violet">Hi {user.name.split(" ")[0]} 👋</p>
          <h1 className="text-3xl font-semibold leading-tight tracking-tight sm:text-5xl">
            Your AI support assistant<br className="hidden sm:block" /> for a smoother shopping experience.
          </h1>
          <p className="mt-3 max-w-xl text-muted">Get help with orders, your cart, delivery, returns and more, instantly, 24/7. A person is one message away if you need one.</p>
        </div>
        <div className="hidden h-[280px] lg:block"><HeroVisual /></div>
      </section>

      {/* Main grid */}
      <section className="grid gap-5 lg:grid-cols-[230px_minmax(0,1fr)_320px]">
        <aside className="hidden space-y-4 lg:block">
          <Card className="p-3">
            <p className="px-2 pb-2 pt-1 text-xs font-semibold uppercase tracking-[0.12em] text-muted">Quick actions</p>
            <ul className="space-y-1">
              {QUICK_ACTIONS.map(({ label, prompt, icon: Icon }) => (
                <li key={label}>
                  <button disabled={pending} onClick={() => send(prompt)} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm hover:bg-white/[0.06] disabled:opacity-50">
                    <Icon className="size-4 text-violet" /> {label}
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          <RoutingTrace />
        </aside>

        <ChatPanel className="h-[640px]" />

        <aside className="space-y-5">
          <Card className="p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="font-semibold">Your order</h2>
              <Link href="/orders" className="text-xs text-muted hover:text-white">View all <ChevronRight className="inline size-3" /></Link>
            </div>
            {!order ? <Skeleton className="h-56" /> : (
              <>
                <div className="flex items-center gap-3">
                  <span className="grid size-14 place-items-center rounded-xl bg-white/10 text-3xl">{order.product_image}</span>
                  <div>
                    <p className="font-medium">#{order.order_id}</p>
                    <p className="text-sm text-muted">{order.product_name} · {money(order.total)}</p>
                    <div className="mt-1"><StatusPill status={order.status} /></div>
                  </div>
                </div>
                <div className="mt-4"><OrderTimeline order={order} /></div>
                <Link href={`/orders?id=${order.order_id}`} className="btn-primary mt-4 block rounded-xl py-2.5 text-center text-sm font-medium">Track order</Link>
              </>
            )}
          </Card>

          <Card className="p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="font-semibold">FAQs</h2>
              <Link href="/faqs" className="text-xs text-muted hover:text-white">View all <ChevronRight className="inline size-3" /></Link>
            </div>
            {!faqs ? <Skeleton className="h-36" /> : (
              <ul className="divide-y divide-line">
                {faqs.map((f) => (
                  <li key={f.id}>
                    <button onClick={() => send(f.question)} disabled={pending} className="flex w-full items-center justify-between gap-2 py-2.5 text-left text-sm hover:text-[#d6ccff] disabled:opacity-50">
                      {f.question} <ChevronRight className="size-4 shrink-0 text-muted" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </aside>
      </section>

      {/* Quick support */}
      <Card className="grid gap-2 p-4 sm:grid-cols-2 lg:grid-cols-[220px_repeat(4,1fr)] lg:items-center">
        <div className="px-2 sm:col-span-2 lg:col-span-1">
          <h2 className="text-lg font-semibold">Quick support</h2>
          <p className="text-sm text-muted">Jump to what you need.</p>
        </div>
        {QUICK_SUPPORT.map(({ href, title, sub, icon: Icon }) => (
          <Link key={href} href={href} className="group flex items-center gap-3 rounded-xl p-3 hover:bg-white/[0.05] lg:flex-col lg:text-center">
            <Icon className="size-6 text-[#c9bcff] transition group-hover:scale-110" />
            <span><span className="block font-medium">{title}</span><span className="block text-xs text-muted">{sub}</span></span>
          </Link>
        ))}
      </Card>
    </div>
  );
}
