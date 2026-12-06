"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, Mail, Send } from "lucide-react";
import { api } from "@/lib/api";
import { CUSTOMER } from "@/lib/mock-data";
import type { EscalationTicket, Order } from "@/lib/types";

/** What the customer filled in, shown on the confirmation so it's clear the form above was sent. */
type SentForm = { subject: string; order_id?: string };

export function TicketConfirmation({ ticket, sent, compact = false }: { ticket: EscalationTicket; sent?: SentForm; compact?: boolean }) {
  const emailed = ticket.status === "sent";
  return (
    <div className={`rounded-xl border border-mint/30 bg-mint/10 ${compact ? "p-3" : "p-5"}`}>
      <p className="flex items-center gap-2 font-medium text-mint">
        <CheckCircle2 className="size-5" /> {sent ? "Form sent: ticket created" : "Ticket created for our support team"}
      </p>
      {sent && (
        <p className="mt-1.5 text-sm text-[#d8d6f5]">
          <span className="text-muted">Subject:</span> {sent.subject}
          {sent.order_id && <> · <span className="text-muted">Order:</span> #{sent.order_id}</>}
        </p>
      )}
      <p className="mt-1.5 text-sm text-[#d8d6f5]">
        Ticket <span className="font-mono font-semibold">{ticket.ticket_id}</span>.{" "}
        {emailed
          ? <>We emailed the team with your conversation and will reply {ticket.expected_response}.</>
          : <>It&apos;s saved in our support queue with your conversation; the team will reply by email {ticket.expected_response}.</>}
      </p>
      {!emailed && (
        <p className="mt-1.5 flex items-center gap-1.5 text-xs text-amber"><Mail className="size-3.5" /> The email notification couldn&apos;t be sent right now (status: queued).</p>
      )}
    </div>
  );
}

export function EscalationForm({ orderId, conversationId, compact = false, onSent }: {
  orderId?: string; conversationId?: string; compact?: boolean; onSent?: (t: EscalationTicket) => void;
}) {
  const [form, setForm] = useState({
    name: CUSTOMER.name, email: CUSTOMER.email, subject: orderId ? `Help with order #${orderId}` : "", message: "", order_id: orderId ?? "",
  });
  const [state, setState] = useState<"idle" | "sending" | "error">("idle");
  const [orders, setOrders] = useState<Order[]>([]);
  useEffect(() => { api.listOrders(CUSTOMER.email).then(setOrders).catch(() => setOrders([])); }, []);
  const [ticket, setTicket] = useState<EscalationTicket | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  if (ticket) return <TicketConfirmation ticket={ticket} sent={{ subject: form.subject, order_id: form.order_id || undefined }} compact={compact} />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setState("sending");
    try {
      const t = await api.escalate({ ...form, order_id: form.order_id || undefined, conversation_id: conversationId });
      setTicket(t);
      onSent?.(t);
    } catch {
      setState("error");
    }
  };

  const field = "w-full rounded-xl border border-line bg-white/[0.04] px-3 py-2 text-sm placeholder:text-muted/70 focus:border-violet/60 focus:outline-none";
  return (
    <form onSubmit={submit} className={`space-y-3 ${compact ? "rounded-xl border border-line bg-white/[0.03] p-3" : ""}`}>
      {!compact && (
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm">Name<input required className={`${field} mt-1`} value={form.name} onChange={set("name")} /></label>
          <label className="text-sm">Email<input required type="email" className={`${field} mt-1`} value={form.email} onChange={set("email")} /></label>
        </div>
      )}
      <div className={`grid gap-3 ${compact ? "" : "sm:grid-cols-2"}`}>
        <label className="text-sm">Subject<input required className={`${field} mt-1`} placeholder="What do you need help with?" value={form.subject} onChange={set("subject")} /></label>
        <label className="text-sm">Related order <span className="text-muted">(optional)</span>
          <select className={`${field} mt-1`} value={form.order_id} onChange={set("order_id")}>
            <option value="">None</option>
            {orders.map((o) => <option key={o.order_id} value={o.order_id}>#{o.order_id} · {o.product_name}</option>)}
          </select>
        </label>
      </div>
      <label className="block text-sm">Message
        <textarea required rows={compact ? 3 : 5} className={`${field} mt-1 resize-y`} placeholder="Tell us what happened. Your chat history is attached automatically." value={form.message} onChange={set("message")} />
      </label>
      {state === "error" && <p className="text-sm text-red-300">Couldn&apos;t send. Please try again.</p>}
      <div className="flex items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-xs text-muted"><Mail className="size-3.5" /> Sent via Gmail to support</p>
        <button disabled={state === "sending"} className="btn-primary flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium disabled:opacity-60">
          {state === "sending" ? <Loader2 className="size-4 animate-spin" /> : <Send className="size-4" />} Send to support
        </button>
      </div>
    </form>
  );
}
