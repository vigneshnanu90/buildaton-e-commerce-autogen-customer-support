import { Sparkles } from "lucide-react";

const WORDS = ["Track orders", "Change address", "Cancel", "Returns", "Refunds", "Cart help", "Order history", "Talk to a human"];

/** Giant scrolling ribbon that closes the home page. Decorative only. */
export function MarqueeFooter() {
  const row = [...WORDS, ...WORDS];
  return (
    <div className="full-bleed overflow-hidden border-t border-white/10 py-14" aria-hidden="true">
      <div className="marquee flex w-max items-center gap-10 pr-10">
        {row.map((w, i) => (
          <span key={i} className="flex items-center gap-10 whitespace-nowrap font-display text-[clamp(2.2rem,6vw,5rem)] font-bold tracking-tight text-white/[.08]">
            {w} <Sparkles className="size-8 text-violet/60" />
          </span>
        ))}
      </div>
    </div>
  );
}
