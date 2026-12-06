"use client";

import { Clock, Mail, MessageCircle, ShieldCheck } from "lucide-react";
import { Card, SectionTitle } from "@/components/ui";
import { EscalationForm } from "@/components/escalation-form";
import { useChat } from "@/components/providers";

const STEPS = [
  { icon: Mail, title: "We email the team", body: "Your message and chat history go to support through Gmail." },
  { icon: Clock, title: "Reply within 24 hours", body: "You'll get a ticket number now and an email reply from a person." },
  { icon: ShieldCheck, title: "Nothing gets lost", body: "Mention your order and we'll attach its details automatically." },
];

export default function SupportPage() {
  const { conversationId, setDrawerOpen } = useChat();
  return (
    <>
      <SectionTitle eyebrow="Contact support" title="Talk to a person" sub="Nova handles most questions instantly. When it can't, or you'd rather talk to someone, send the team a message." />
      <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
        <Card className="p-5 sm:p-6"><EscalationForm conversationId={conversationId} /></Card>
        <div className="space-y-4">
          <Card className="p-5">
            <h2 className="mb-4 font-semibold">What happens next</h2>
            <ol className="space-y-4">
              {STEPS.map(({ icon: Icon, title, body }) => (
                <li key={title} className="flex gap-3">
                  <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-violet/15 text-[#c9bcff]"><Icon className="size-4" /></span>
                  <div><p className="text-sm font-medium">{title}</p><p className="text-sm text-muted">{body}</p></div>
                </li>
              ))}
            </ol>
          </Card>
          <Card className="p-5">
            <p className="text-sm text-muted">Need a quick answer first?</p>
            <button onClick={() => setDrawerOpen(true)} className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-line py-2.5 text-sm hover:bg-white/5"><MessageCircle className="size-4" /> Ask Nova</button>
          </Card>
        </div>
      </div>
    </>
  );
}
