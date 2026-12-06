import { Check } from "lucide-react";
import type { Order } from "@/lib/types";
import { etaDay, shortDate } from "@/lib/format";

export function OrderTimeline({ order, horizontal = false }: { order: Order; horizontal?: boolean }) {
  const steps = order.timeline;
  const currentIdx = steps.findIndex((s) => s.status === order.status);

  if (horizontal) {
    return (
      <ol className="grid gap-2" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0,1fr))` }}>
        {steps.map((s, i) => {
          const done = i <= currentIdx && !s.estimated;
          return (
            <li key={s.label} className="relative flex flex-col items-center text-center">
              {i > 0 && <span className={`absolute right-1/2 top-3.5 h-0.5 w-full ${i <= currentIdx ? "bg-violet" : "bg-white/10"}`} />}
              <span className={`relative z-10 grid size-7 place-items-center rounded-full border-2 ${done ? "border-violet bg-violet" : "border-white/20 bg-ink-2"} ${i === currentIdx ? "ring-4 ring-violet/25" : ""}`}>
                {done && <Check className="size-4" />}
              </span>
              <span className="mt-2 text-xs font-medium sm:text-sm">{s.label}</span>
              <span className="text-[11px] text-muted">{s.at ? (s.estimated ? `Est. ${etaDay(s.at)}` : shortDate(s.at)) : "Pending"}</span>
            </li>
          );
        })}
      </ol>
    );
  }

  return (
    <ol className="space-y-0">
      {steps.map((s, i) => {
        const done = i <= currentIdx && !s.estimated;
        return (
          <li key={s.label} className="relative flex gap-3 pb-4 last:pb-0">
            {i < steps.length - 1 && <span className={`absolute left-[11px] top-6 h-[calc(100%-18px)] w-0.5 ${i < currentIdx ? "bg-violet" : "bg-white/10"}`} />}
            <span className={`relative z-10 mt-0.5 grid size-6 shrink-0 place-items-center rounded-full border-2 ${done ? "border-violet bg-violet" : "border-white/25"} ${i === currentIdx ? "ring-4 ring-violet/25" : ""}`}>
              {done && <Check className="size-3.5" />}
            </span>
            <div>
              <p className={`text-sm ${done ? "" : "text-muted"}`}>{s.label}</p>
              <p className="text-xs text-muted">{s.at ? (s.estimated ? `Est. ${etaDay(s.at)}` : shortDate(s.at)) : "Pending"}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
