"use client";

import { useEffect, useRef, useState } from "react";
import { MoreHorizontal, Plus, RotateCcw, SendHorizontal, Sparkles } from "lucide-react";
import { useChat } from "../providers";
import { AgentBadge } from "../ui";
import { Attachment } from "./attachments";

const time = (iso: string) => new Date(iso).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });

function Avatar() {
  return (
    <span className="grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-violet/40 to-violet-deep/40 ring-1 ring-violet/40">
      <Sparkles className="size-4 text-[#d6ccff]" />
    </span>
  );
}

export function ChatPanel({ className = "" }: { className?: string }) {
  const { messages, pending, error, send, reset } = useChat();
  const [text, setText] = useState("");
  const [menu, setMenu] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, pending]);

  const submit = (t = text) => {
    if (!t.trim() || pending) return;
    send(t);
    setText("");
    inputRef.current?.focus();
  };

  const last = messages[messages.length - 1];

  return (
    <section aria-label="Chat with Nova" className={`glass flex flex-col overflow-hidden rounded-2xl ${className}`}>
      <header className="flex items-center gap-3 border-b border-line px-4 py-3">
        <Avatar />
        <div className="flex-1">
          <p className="font-medium">Chat with Nova Assistant</p>
          <p className="flex items-center gap-1.5 text-xs text-muted"><span className="size-2 rounded-full bg-mint" /> Online now · replies in seconds</p>
        </div>
        <div className="relative">
          <button onClick={() => setMenu((v) => !v)} aria-label="Chat options" aria-expanded={menu} className="rounded-full p-2 hover:bg-white/10"><MoreHorizontal className="size-5" /></button>
          {menu && (
            <div className="absolute right-0 top-10 z-10 w-44 rounded-xl border border-line bg-ink-2 p-1 shadow-xl">
              <button onClick={() => { reset(); setMenu(false); }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-white/10"><RotateCcw className="size-4" /> New conversation</button>
            </div>
          )}
        </div>
      </header>

      <div ref={listRef} className="scroll-thin min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-4" aria-live="polite">
        {messages.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="rise flex flex-col items-end">
              <p className="max-w-[80%] rounded-2xl rounded-br-md bg-gradient-to-br from-violet to-violet-deep px-4 py-2.5 text-sm">{m.text}</p>
              <span className="mt-1 text-[11px] text-muted">{time(m.at)}</span>
            </div>
          ) : (
            <div key={m.id} className="rise flex gap-2.5">
              <Avatar />
              <div className="min-w-0 max-w-[85%] space-y-2">
                {m.agent && <AgentBadge agent={m.agent} tool={m.tool} />}
                <p className="rounded-2xl rounded-tl-md bg-white/[0.07] px-4 py-2.5 text-sm leading-relaxed">{m.text}</p>
                {m.attachments?.map((a, i) => <Attachment key={i} a={a} />)}
                <span className="block text-[11px] text-muted">{time(m.at)}</span>
              </div>
            </div>
          ),
        )}
        {pending && (
          <div className="flex gap-2.5" aria-label="Nova is typing">
            <Avatar />
            <div className="flex items-center gap-1 rounded-2xl rounded-tl-md bg-white/[0.07] px-4 py-3">
              <span className="dot size-1.5 rounded-full bg-white" /><span className="dot size-1.5 rounded-full bg-white" /><span className="dot size-1.5 rounded-full bg-white" />
            </div>
          </div>
        )}
        {error && <p role="alert" className="rounded-xl border border-red-400/30 bg-red-400/10 px-3 py-2 text-sm text-red-200">{error}</p>}
      </div>

      {!pending && last?.role === "assistant" && last.suggestions?.length ? (
        <div className="flex flex-wrap gap-2 px-4 pb-2">
          {last.suggestions.map((s) => (
            <button key={s} onClick={() => submit(s)} className="rounded-full border border-line bg-white/[0.04] px-3 py-1.5 text-xs hover:border-violet/50 hover:bg-violet/10">{s}</button>
          ))}
        </div>
      ) : null}

      <form onSubmit={(e) => { e.preventDefault(); submit(); }} className="flex items-end gap-2 border-t border-line p-3">
        <button type="button" aria-label="Attach (coming soon)" title="Attachments come with the backend" className="rounded-full p-2 text-muted hover:bg-white/10"><Plus className="size-5" /></button>
        <label htmlFor="chat-input" className="sr-only">Message</label>
        <textarea id="chat-input" ref={inputRef} rows={1} value={text} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
          placeholder="Type a message, e.g. “Where is order NV558721?”"
          className="max-h-32 min-h-10 flex-1 resize-none rounded-xl border border-line bg-white/[0.04] px-3 py-2.5 text-sm placeholder:text-muted/70 focus:border-violet/60 focus:outline-none" />
        <button aria-label="Send" disabled={!text.trim() || pending} className="btn-primary grid size-10 place-items-center rounded-xl disabled:opacity-40">
          <SendHorizontal className="size-5" />
        </button>
      </form>
    </section>
  );
}
