"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronDown, Headset, MessageCircle, Search } from "lucide-react";
import { useChat } from "@/components/providers";
import { api } from "@/lib/api";
import type { Faq } from "@/lib/types";
import { useReveal } from "./use-reveal";

/** Live search over the FAQ knowledge base (the same hybrid RAG the support agent uses). */
export function HelpSearch() {
  const { send, pending, setDrawerOpen } = useChat();
  const ref = useReveal<HTMLElement>();
  const [q, setQ] = useState("");
  const [faqs, setFaqs] = useState<Faq[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => {
      api.searchFaqs(q.trim()).then((f) => setFaqs(f.slice(0, 5))).catch(() => setFaqs([]));
    }, q ? 250 : 0);
    return () => clearTimeout(t);
  }, [q]);

  const askNova = (text: string) => {
    setDrawerOpen(true);
    send(text);
  };

  return (
    <section ref={ref} className="relative grid gap-10 py-24 md:py-32 lg:grid-cols-[minmax(0,420px)_1fr]" aria-label="Help center search">
      <div className="reveal">
        <p className="eyebrow">Help center</p>
        <h2 className="mt-3 font-display text-[clamp(2rem,4.4vw,3.4rem)] font-bold leading-tight tracking-tight">
          Answers, <span className="text-grad">before you ask.</span>
        </h2>
        <p className="mt-4 text-white/60">Search in your own words. Results come from the same knowledge base Nova reads, ranked by meaning, not just keywords.</p>
        <div className="glass mt-8 rounded-[24px] p-5">
          <Headset className="size-6 text-aqua" />
          <p className="mt-3 font-display font-semibold">Rather talk to a person?</p>
          <p className="mt-1 text-sm text-white/55">Our team picks up every message by email, usually within a day.</p>
          <Link href="/support" className="mt-4 inline-flex rounded-full border border-white/15 px-4 py-2 text-sm hover:border-lilac/60">Contact support</Link>
        </div>
      </div>

      <div className="reveal" style={{ "--d": ".12s" } as React.CSSProperties}>
        <label className="glass flex items-center gap-3 rounded-full px-5 py-3 focus-within:border-lilac/60">
          <Search className="size-5 text-white/50" aria-hidden="true" />
          <span className="sr-only">Search the help center</span>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. when do I get my money back?"
            className="min-w-0 flex-1 bg-transparent text-[15px] placeholder:text-white/40 focus:outline-none" />
        </label>
        <ul className="mt-5 space-y-3">
          {(faqs ?? []).map((f) => {
            const isOpen = open === f.id;
            return (
              <li key={f.id} className={`glass overflow-hidden rounded-2xl transition ${isOpen ? "border-lilac/40" : ""}`}>
                <button onClick={() => setOpen(isOpen ? null : f.id)} aria-controls={`help-${f.id}`} aria-expanded={isOpen}
                  className="flex w-full items-center justify-between gap-3 px-5 py-4 text-left">
                  <span className="font-medium">{f.question}</span>
                  <span className="flex shrink-0 items-center gap-2">
                    {q && f.score != null && <span className="rounded-full bg-aqua/10 px-2 py-0.5 text-[11px] text-aqua">{Math.round(f.score * 100)}%</span>}
                    <ChevronDown className={`size-4 text-white/50 transition-transform ${isOpen ? "rotate-180" : ""}`} />
                  </span>
                </button>
                <div id={`help-${f.id}`} className={`grid transition-[grid-template-rows] duration-300 ${isOpen ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
                  <div className="overflow-hidden" inert={!isOpen}>
                    <p className="px-5 text-sm leading-relaxed text-white/65">{f.answer}</p>
                    <div className="flex items-center gap-3 px-5 pb-4 pt-3">
                      <button disabled={pending} onClick={() => askNova(f.question)} className="inline-flex items-center gap-1.5 text-xs text-lilac hover:underline disabled:opacity-50">
                        <MessageCircle className="size-3.5" /> Ask Nova a follow-up
                      </button>
                      <span className="text-xs text-white/35">{f.category}</span>
                    </div>
                  </div>
                </div>
              </li>
            );
          })}
          {faqs && faqs.length === 0 && <li className="px-2 text-sm text-white/55">No matching answers. <button className="text-lilac hover:underline" onClick={() => askNova(q)} disabled={!q || pending}>Ask Nova instead</button></li>}
        </ul>
      </div>
    </section>
  );
}
