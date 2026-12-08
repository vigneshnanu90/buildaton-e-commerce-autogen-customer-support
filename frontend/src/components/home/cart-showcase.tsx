"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowRight, Minus, Plus, ShoppingBag } from "lucide-react";
import { useCart } from "@/components/providers";
import { api } from "@/lib/api";
import { money } from "@/lib/format";
import type { CartItem } from "@/lib/types";
import { useReveal } from "./use-reveal";

function TiltCard({ item, busy, onQty, delay }: { item: CartItem; busy: boolean; onQty: (q: number) => void; delay: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const move = (e: React.PointerEvent) => {
    const el = ref.current;
    if (!el || e.pointerType !== "mouse") return;
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
    el.style.transform = `perspective(900px) rotateY(${x * 14}deg) rotateX(${-y * 14}deg) translateY(-4px)`;
    el.style.setProperty("--gx", `${(x + 0.5) * 100}%`);
    el.style.setProperty("--gy", `${(y + 0.5) * 100}%`);
  };
  const leave = () => { if (ref.current) ref.current.style.transform = ""; };

  return (
    <div className="reveal" style={{ "--d": `${delay}s` } as React.CSSProperties}>
      <div ref={ref} onPointerMove={move} onPointerLeave={leave}
        className="glass group relative overflow-hidden rounded-[24px] p-5 transition-transform duration-200 ease-out will-change-transform">
        <div className="pointer-events-none absolute inset-0 opacity-0 transition-opacity group-hover:opacity-100"
          style={{ background: "radial-gradient(400px circle at var(--gx,50%) var(--gy,50%), rgba(183,156,255,.18), transparent 45%)" }} />
        <div className="grid h-36 place-items-center rounded-2xl bg-gradient-to-br from-violet/25 via-white/[.03] to-aqua/15 text-6xl transition-transform duration-300 group-hover:scale-110">
          {item.image}
        </div>
        <p className="mt-4 font-display font-semibold">{item.name}</p>
        <p className="text-sm text-white/55">{money(item.price)} each</p>
        <div className="mt-4 flex items-center justify-between">
          <div className="flex items-center gap-1 rounded-full bg-white/5 p-1">
            <button disabled={busy} onClick={() => onQty(item.quantity - 1)} aria-label={`One less ${item.name}`}
              className="grid size-8 place-items-center rounded-full hover:bg-white/10 disabled:opacity-40"><Minus className="size-3.5" /></button>
            <span className="w-6 text-center text-sm tabular-nums">{item.quantity}</span>
            <button disabled={busy} onClick={() => onQty(item.quantity + 1)} aria-label={`One more ${item.name}`}
              className="grid size-8 place-items-center rounded-full hover:bg-white/10 disabled:opacity-40"><Plus className="size-3.5" /></button>
          </div>
          <span className="font-display font-semibold">{money(item.price * item.quantity)}</span>
        </div>
      </div>
    </div>
  );
}

/** The customer's real cart as tilting 3D cards; quantity changes go straight to the API. */
export function CartShowcase() {
  const { cart, setCart } = useCart();
  const ref = useReveal<HTMLElement>();
  const [busy, setBusy] = useState<string | null>(null);

  const setQty = async (item: CartItem, q: number) => {
    setBusy(item.item_id);
    try {
      setCart(q <= 0 ? await api.removeCartItem(item.item_id) : await api.updateCartItem(item.item_id, q));
    } catch { /* the shell's offline banner reports API failures */ }
    setBusy(null);
  };

  const items = cart?.items.slice(0, 3) ?? [];

  return (
    <section ref={ref} className="relative py-24 md:py-32" aria-label="Your cart">
      <div className="glow -left-40 top-20 size-[560px]" style={{ "--c": "rgb(255 107 214 / .12)" } as React.CSSProperties} />
      <div className="relative flex flex-wrap items-end justify-between gap-6">
        <div className="reveal">
          <p className="eyebrow">Your cart</p>
          <h2 className="mt-3 font-display text-[clamp(2rem,4.4vw,3.4rem)] font-bold leading-tight tracking-tight">
            Ready when <span className="text-grad">you are.</span>
          </h2>
        </div>
        {cart && (
          <div className="reveal flex items-center gap-4" style={{ "--d": ".1s" } as React.CSSProperties}>
            <span className="text-sm text-white/55">Subtotal <span className="ml-1 font-display text-lg font-semibold text-white">{money(cart.subtotal)}</span></span>
            <Link href="/cart" className="btn-primary inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-medium">
              Go to checkout <ArrowRight className="size-4" />
            </Link>
          </div>
        )}
      </div>

      {cart && items.length === 0 ? (
        <div className="reveal glass mt-10 flex flex-col items-center gap-3 rounded-[24px] p-10 text-center">
          <ShoppingBag className="size-8 text-lilac" />
          <p className="font-display text-lg font-semibold">Nothing in here yet</p>
          <p className="text-sm text-white/55">Ask Nova to add something, or browse the catalog.</p>
        </div>
      ) : (
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((it, i) => (
            <TiltCard key={it.item_id} item={it} delay={i * 0.08} busy={busy === it.item_id} onQty={(q) => setQty(it, q)} />
          ))}
        </div>
      )}
      {cart && cart.items.length > 3 && (
        <p className="mt-4 text-sm text-white/55">+ {cart.items.length - 3} more in your <Link href="/cart" className="text-lilac hover:underline">cart</Link></p>
      )}
    </section>
  );
}
