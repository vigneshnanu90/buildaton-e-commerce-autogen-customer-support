"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Check, Package } from "lucide-react";
import { StatusPill } from "@/components/ui";
import { etaDay, money, shortDate } from "@/lib/format";
import type { Order } from "@/lib/types";
import { scrollProgress } from "./use-reveal";

const ROAD = "M 40 380 C 180 380, 200 120, 360 140 S 540 390, 700 330 S 860 90, 960 110";

/** How far along the road (0..1) the order has really got. */
export function reachedAt(order: Order) {
  const n = Math.max(1, order.timeline.length - 1);
  const idx = Math.max(0, order.timeline.findIndex((s) => s.status === order.status));
  return idx / n;
}

/** Scroll progress → road position: the parcel travels with the scroll and parks at the order's current stop. */
const progressFor = (scroll: number, limit: number) => Math.min(limit, Math.max(0, (scroll - 0.15) / 0.6));

/** Smooth-scroll the page so the tracker shows the parcel parked at the order's current stop. */
export function scrollTrackerToOrder(order: Order) {
  const el = document.getElementById("track");
  if (!el) return;
  const top = el.getBoundingClientRect().top + window.scrollY;
  const span = el.offsetHeight - window.innerHeight;
  // smooth scrolling only animates in a visible tab; jump straight there otherwise
  const behavior = document.visibilityState === "visible" && !window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "smooth" : "auto";
  window.scrollTo({ top: top + span * Math.min(0.95, 0.15 + reachedAt(order) * 0.6 + 0.02), behavior });
}

/**
 * Sticky, scroll-driven tracker for a real order. The animation runs only while the section is on
 * screen and moves the parcel by writing to the DOM directly, so scrolling stays smooth.
 */
export function ParcelTracker({ order, highlight = false }: { order: Order; highlight?: boolean }) {
  const sectionRef = useRef<HTMLElement>(null);
  const roadRef = useRef<SVGPathElement>(null);
  const glowRef = useRef<SVGPathElement>(null);
  const lineRef = useRef<SVGPathElement>(null);
  const parcelRef = useRef<HTMLDivElement>(null);
  const [stopPts, setStopPts] = useState<{ x: number; y: number }[]>([]);
  const [reachedIdx, setReachedIdx] = useState(0);

  const steps = order.timeline;
  const n = Math.max(1, steps.length - 1);
  const currentIdx = Math.max(0, steps.findIndex((s) => s.status === order.status));
  const limit = reachedAt(order);

  useEffect(() => {
    const road = roadRef.current;
    if (!road) return;
    const L = road.getTotalLength();
    setStopPts(steps.map((_, i) => { const q = road.getPointAtLength((L * i) / n); return { x: q.x, y: q.y }; }));
  }, [steps, n]);

  useEffect(() => {
    const el = sectionRef.current, road = roadRef.current;
    if (!el || !road) return;
    const L = road.getTotalLength();
    let raf = 0, cur = -1, visible = false, lastIdx = -1;

    const frame = () => {
      raf = 0;
      const target = progressFor(scrollProgress(el), limit);
      cur = cur < 0 ? target : cur + (target - cur) * 0.14;
      const q = road.getPointAtLength(L * cur);
      const off = String(1 - cur);
      glowRef.current?.setAttribute("stroke-dashoffset", off);
      lineRef.current?.setAttribute("stroke-dashoffset", off);
      if (parcelRef.current) parcelRef.current.style.transform = `translate3d(${(q.x / 1000) * 100}cqw, ${(q.y / 480) * 100}cqh, 0) translate(-50%, -50%)`;
      const idx = Math.min(currentIdx, Math.floor(cur * n + 0.02));
      if (idx !== lastIdx) { lastIdx = idx; setReachedIdx(idx); } // React re-renders only when a stop is reached
      if (visible && Math.abs(target - cur) > 0.0005) raf = requestAnimationFrame(frame);
    };
    const kick = () => { if (visible && !raf) raf = requestAnimationFrame(frame); };
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; kick(); }, { threshold: 0 });
    io.observe(el);
    window.addEventListener("scroll", kick, { passive: true });
    window.addEventListener("resize", kick);
    frame();
    return () => { io.disconnect(); cancelAnimationFrame(raf); window.removeEventListener("scroll", kick); window.removeEventListener("resize", kick); };
  }, [limit, currentIdx, n, order.order_id]);

  const when = (s: Order["timeline"][number]) => (s.at ? (s.estimated ? `Est. ${etaDay(s.at)}` : shortDate(s.at)) : "Pending");
  const current = steps[Math.min(reachedIdx, steps.length - 1)];

  return (
    <section ref={sectionRef} id="track" className="relative h-[220vh]" aria-label="Live order tracking">
      <div className="sticky top-16 flex h-[calc(100svh-4rem)] flex-col justify-center overflow-hidden py-6">
        <div className="glow -right-40 top-1/4 size-[560px]" style={{ "--c": "rgb(94 231 255 / .12)" } as React.CSSProperties} />
        <div className="mx-auto w-full max-w-6xl">
          <div className="flex flex-wrap items-end justify-between gap-6">
            <div>
              <p className="eyebrow">Live tracking</p>
              <h2 className="mt-3 font-display text-[clamp(2rem,4.4vw,3.4rem)] font-bold leading-tight tracking-tight">
                Scroll to follow <span className="text-grad">your parcel.</span>
              </h2>
            </div>
            <Link href={`/orders?id=${order.order_id}`} data-testid="tracked-order"
              className={`glass flex items-center gap-3 rounded-2xl p-3 pr-5 transition hover:border-lilac/40 ${highlight ? "ring-2 ring-lilac/70 shadow-[0_0_40px_-6px_rgba(183,156,255,.8)]" : ""}`}>
              <span className="grid size-12 place-items-center rounded-xl bg-gradient-to-br from-violet/40 to-aqua/30 text-2xl">{order.product_image}</span>
              <span>
                <span className="block font-display text-sm font-semibold">Order #{order.order_id}</span>
                <span className="block text-xs text-white/55">{order.product_name} · {money(order.total)}</span>
              </span>
              <StatusPill status={order.status} />
            </Link>
          </div>

          <div className="relative mx-auto mt-6 w-[92%] [container-type:size]" style={{ maxWidth: "calc((100svh - 19rem) * 2.08)", aspectRatio: "1000 / 480" }}>
            <svg viewBox="0 0 1000 480" className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true">
              <defs>
                <linearGradient id="roadGrad" x1="0" x2="1"><stop offset="0" stopColor="#8b6cff" /><stop offset=".6" stopColor="#5ee7ff" /><stop offset="1" stopColor="#ff6bd6" /></linearGradient>
              </defs>
              <path ref={roadRef} d={ROAD} fill="none" stroke="rgba(255,255,255,.08)" strokeWidth={22} strokeLinecap="round" />
              <path d={ROAD} fill="none" stroke="rgba(255,255,255,.22)" strokeWidth={1.5} strokeDasharray="2 12" strokeLinecap="round" />
              <path ref={glowRef} d={ROAD} pathLength={1} fill="none" stroke="url(#roadGrad)" strokeWidth={14} strokeLinecap="round" opacity={0.25} strokeDasharray="1 1" strokeDashoffset={1} />
              <path ref={lineRef} d={ROAD} pathLength={1} fill="none" stroke="url(#roadGrad)" strokeWidth={5} strokeLinecap="round" strokeDasharray="1 1" strokeDashoffset={1} />

              {stopPts.map((s, i) => {
                const on = i <= reachedIdx, step = steps[i], here = i === currentIdx;
                return (
                  <g key={step.label}>
                    {here && <circle cx={s.x} cy={s.y} r={22} fill="none" stroke="#b79cff" strokeOpacity={0.5} strokeWidth={2} className="animate-pulse" />}
                    <circle cx={s.x} cy={s.y} r={on ? 13 : 9} fill={on ? "#8b6cff" : "#151330"} stroke={on ? "#fff" : "rgba(255,255,255,.25)"} strokeWidth={2} style={{ transition: "all .35s" }} />
                    {on && <path d={`M${s.x - 4.5} ${s.y} l3 3 l6 -6`} stroke="#fff" strokeWidth={2.2} fill="none" strokeLinecap="round" strokeLinejoin="round" />}
                    <text x={s.x} y={s.y + (i % 2 ? -54 : 56)} textAnchor="middle" className="font-display" fontSize={15} fontWeight={600} fill={on ? "#fff" : "rgba(255,255,255,.4)"} style={{ transition: "fill .35s" }}>{step.label}</text>
                    <text x={s.x} y={s.y + (i % 2 ? -36 : 74)} textAnchor="middle" fontSize={12} fill="rgba(255,255,255,.4)">{when(step)}</text>
                  </g>
                );
              })}
            </svg>

            <div ref={parcelRef} className="pointer-events-none absolute left-0 top-0 will-change-transform">
              <div className="bob grid size-12 place-items-center rounded-2xl bg-gradient-to-br from-violet to-rose shadow-[0_0_40px_rgba(124,92,255,.9)] md:size-16">
                <Package className="size-6 md:size-7" />
              </div>
            </div>
          </div>

          <div className="mt-4 flex items-center gap-3" aria-live="polite">
            <span className="grid size-9 place-items-center rounded-full bg-mint/15 text-mint"><Check className="size-4" /></span>
            <p key={current.label} className="rise font-display text-lg font-semibold">
              {current.label} <span className="font-sans text-sm font-normal text-white/50">· {when(current)}</span>
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
