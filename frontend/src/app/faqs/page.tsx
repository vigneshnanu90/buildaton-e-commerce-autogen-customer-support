"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChevronDown, DatabaseZap, FileText, MessageCircle, Search } from "lucide-react";
import { Card, LearnedChip, MatchChip, SectionTitle, Skeleton } from "@/components/ui";
import { useChat } from "@/components/providers";
import { api } from "@/lib/api";
import type { Faq, KnowledgeStats } from "@/lib/types";
import { shortDate } from "@/lib/format";

const CATEGORIES = ["All", "Orders", "Shipping", "Returns", "Payments", "Cart", "Account", "Products"] as const;

function FaqView() {
  const params = useSearchParams();
  const { send, setDrawerOpen } = useChat();
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<(typeof CATEGORIES)[number]>("All");
  const [faqs, setFaqs] = useState<Faq[] | null>(null);
  const [open, setOpen] = useState<string | null>(params.get("open"));
  const [stats, setStats] = useState<KnowledgeStats | null>(null);

  useEffect(() => {
    const t = setTimeout(() => api.searchFaqs(q).then(setFaqs).catch(() => setFaqs([])), 200);
    return () => clearTimeout(t);
  }, [q]);
  useEffect(() => { api.faqStats().then(setStats).catch(() => setStats(null)); }, []);

  // Search results keep their vector-similarity order; the full list shows answers learned from chat first.
  const shown = useMemo(() => {
    const list = faqs?.filter((f) => cat === "All" || f.category === cat) ?? null;
    if (!list || q) return list;
    const learned = list.filter((f) => f.origin === "learned").sort((a, b) => (b.learned_at ?? "").localeCompare(a.learned_at ?? ""));
    return [...learned, ...list.filter((f) => f.origin !== "learned")];
  }, [faqs, cat, q]);

  return (
    <>
      <SectionTitle eyebrow="Help center" title="Frequently asked questions" sub="Answers come from our FAQ knowledge base. The assistant searches the same knowledge base (RAG) to answer you in chat, and adds answers to new questions to it." />
      {stats && (
        <p className="-mt-3 mb-5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
          <DatabaseZap className="size-3.5 text-mint" />
          <span><b className="text-[#d8d6f5]">{stats.total}</b> answers</span>·
          <span><b className="text-mint">{stats.learned}</b> learned from chat</span>·
          <span>{stats.indexed} indexed in {stats.vector_store === "chromadb" ? "ChromaDB" : stats.vector_store}</span>·
          <span>embeddings: {stats.embedder}</span>
        </p>
      )}
      <div className="glass mb-4 flex items-center gap-2 rounded-2xl px-3">
        <Search className="size-5 text-muted" />
        <label htmlFor="faq-search" className="sr-only">Search FAQs</label>
        <input id="faq-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search for help, e.g. refund, address, shipping" className="flex-1 bg-transparent py-3.5 placeholder:text-muted/70 focus:outline-none" />
      </div>
      <div className="mb-5 flex flex-wrap gap-2" role="tablist" aria-label="Categories">
        {CATEGORIES.map((c) => (
          <button key={c} role="tab" aria-selected={cat === c} onClick={() => setCat(c)}
            className={`rounded-full px-3.5 py-1.5 text-sm ${cat === c ? "bg-violet-deep text-white" : "border border-line text-[#d8d6f5] hover:bg-white/5"}`}>{c}</button>
        ))}
      </div>

      <Card className="divide-y divide-line">
        {!shown ? <Skeleton className="m-4 h-48" /> : shown.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-muted">No answers match “{q}”.</p>
            <button onClick={() => { setDrawerOpen(true); send(q || "I need help"); }} className="btn-primary mt-4 inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm"><MessageCircle className="size-4" /> Ask Nova instead</button>
          </div>
        ) : shown.map((f) => {
          const isOpen = open === f.id;
          return (
            <div key={f.id}>
              <button onClick={() => setOpen(isOpen ? null : f.id)} aria-expanded={isOpen} className="flex w-full items-center gap-3 px-5 py-4 text-left hover:bg-white/[0.03]">
                <span className="rounded-full bg-white/[0.07] px-2 py-0.5 text-[11px] text-muted">{f.category}</span>
                <span className="flex-1 font-medium">{f.question}</span>
                {f.origin === "learned" && <LearnedChip />}
                {q && f.score != null && <MatchChip score={f.score} />}
                <ChevronDown className={`size-4 text-muted transition ${isOpen ? "rotate-180" : ""}`} />
              </button>
              {isOpen && (
                <div className="rise px-5 pb-5">
                  <p className="text-[#d8d6f5]">{f.answer}</p>
                  <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-muted">
                    <span className="flex items-center gap-1.5"><FileText className="size-3.5" /> {f.source}</span>
                    {f.origin === "learned" && f.learned_at && <span>Added from chat · {shortDate(f.learned_at)}</span>}
                    <button onClick={() => { setDrawerOpen(true); send(f.question); }} className="text-[#c9bcff] hover:underline">Still need help? Ask Nova</button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </Card>
    </>
  );
}

export default function FaqsPage() {
  return <Suspense fallback={<Skeleton className="h-96" />}><FaqView /></Suspense>;
}
