"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bot, ChevronDown, CircleHelp, Headset, Home, MessageCircle, Package, ShoppingCart, Sparkles, X } from "lucide-react";
import { useCart, useChat } from "./providers";
import { ChatPanel } from "./chat/chat-panel";
import { USE_MOCK } from "@/lib/api";
import { CUSTOMER } from "@/lib/mock-data";

export const NAV = [
  { href: "/", label: "Assistant", icon: Home },
  { href: "/orders", label: "Orders", icon: Package },
  { href: "/cart", label: "Cart", icon: ShoppingCart },
  { href: "/faqs", label: "FAQs", icon: CircleHelp },
  { href: "/support", label: "Contact support", icon: Headset },
] as const;

export function isActive(path: string, href: string) {
  const p = path.replace(/\/$/, "") || "/";
  return href === "/" ? p === "/" : p.startsWith(href);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { count } = useCart();
  const { drawerOpen, setDrawerOpen } = useChat();
  const onHome = isActive(path, "/");

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-violet focus:px-3 focus:py-2">Skip to content</a>
      <header className="sticky top-0 z-30 border-b border-line bg-ink/70 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-[1400px] items-center gap-6 px-4 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-violet to-violet-deep shadow-lg shadow-violet/30">
              <Sparkles className="size-5" />
            </span>
            <span className="leading-tight">
              <span className="block font-semibold tracking-tight">NovaShop</span>
              <span className="block text-xs text-muted">Support Assistant</span>
            </span>
          </Link>

          <nav aria-label="Main" className="ml-4 hidden items-center gap-1 md:flex">
            {NAV.map(({ href, label }) => {
              const active = isActive(path, href);
              return (
                <Link key={href} href={href} aria-current={active ? "page" : undefined}
                  className={`relative rounded-full px-4 py-2 text-sm transition ${active ? "bg-violet-deep text-white shadow-md shadow-violet/30" : "text-[#d8d6f5] hover:bg-white/5"}`}>
                  {label}
                  {href === "/cart" && count > 0 && (
                    <span className="absolute -right-0.5 -top-0.5 grid size-5 place-items-center rounded-full bg-violet text-[10px] font-semibold">{count}</span>
                  )}
                </Link>
              );
            })}
          </nav>

          <div className="ml-auto flex items-center gap-3">
            {USE_MOCK && (
              <span title="Phase 1: no backend connected, data is simulated" className="hidden rounded-full border border-amber/30 bg-amber/10 px-2.5 py-1 text-[11px] font-medium text-amber sm:inline">
                Demo data
              </span>
            )}
            <button className="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-white/5" aria-label="Account menu">
              <span className="grid size-8 place-items-center rounded-full bg-white/10 text-sm font-semibold">{CUSTOMER.name[0]}</span>
              <span className="hidden text-sm sm:inline">{CUSTOMER.name}</span>
              <ChevronDown className="size-4 text-muted" />
            </button>
          </div>
        </div>
      </header>

      <main id="main" className="mx-auto w-full max-w-[1400px] flex-1 px-4 pb-24 pt-6 sm:px-6 md:pb-10">{children}</main>

      {/* Mobile bottom nav */}
      <nav aria-label="Main mobile" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-ink/90 backdrop-blur-xl md:hidden">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = isActive(path, href);
          return (
            <Link key={href} href={href} className={`relative flex flex-col items-center gap-1 py-2.5 text-[11px] ${active ? "text-white" : "text-muted"}`}>
              <Icon className={`size-5 ${active ? "text-violet" : ""}`} />
              {label.split(" ")[0]}
              {href === "/cart" && count > 0 && <span className="absolute right-[28%] top-1.5 size-2 rounded-full bg-violet" />}
            </Link>
          );
        })}
      </nav>

      {/* Chat everywhere: floating launcher + drawer on non-home pages */}
      {!onHome && (
        <>
          <button onClick={() => setDrawerOpen(true)} aria-label="Ask Nova"
            className="btn-primary fixed bottom-20 right-5 z-30 flex items-center gap-2 rounded-full px-4 py-3 text-sm font-medium md:bottom-6">
            <MessageCircle className="size-5" /> Ask Nova
          </button>
          {drawerOpen && (
            <div className="fixed inset-0 z-40 flex justify-end bg-black/50" onClick={() => setDrawerOpen(false)}>
              <div role="dialog" aria-label="Chat with Nova" className="rise flex h-full w-full max-w-md flex-col bg-ink-2 p-3" onClick={(e) => e.stopPropagation()}>
                <div className="mb-2 flex items-center justify-between px-1">
                  <span className="flex items-center gap-2 text-sm text-muted"><Bot className="size-4" /> Your conversation continues here</span>
                  <button onClick={() => setDrawerOpen(false)} aria-label="Close chat" className="rounded-full p-2 hover:bg-white/10"><X className="size-5" /></button>
                </div>
                <ChatPanel className="min-h-0 flex-1" />
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
