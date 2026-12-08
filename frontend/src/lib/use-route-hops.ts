"use client";

import { useEffect, useRef, useState } from "react";
import type { ChatMessage } from "./types";
import type { RouteNode } from "./route";

/** The id of the customer's latest message: one route animation per question. */
export const routeRunKey = (messages: ChatMessage[]) => [...messages].reverse().find((m) => m.role === "user")?.id ?? "";

/**
 * Lights a route hop by hop and returns the index of the last lit hop.
 *
 * While a question is in flight the route is only You → Safety → Managing; when the reply arrives it
 * grows (→ Order specialist → orders.xlsx). The hops already lit for the same question stay lit and the
 * animation carries on from there, instead of replaying the whole route from "You". A new question
 * (`runKey` changes) starts again from the beginning.
 */
export function useRouteHops(path: RouteNode[], runKey: string, stepMs: number, firstDelayMs = 120) {
  const [hop, setHop] = useState(-1);
  const shown = useRef<{ key: string; path: RouteNode[]; hop: number }>({ key: runKey, path: [], hop: -1 });

  useEffect(() => {
    const prev = shown.current;
    let keep = -1;
    if (prev.key === runKey) {
      // hops that both routes share and that were already lit
      let shared = 0;
      while (shared < path.length && shared < prev.path.length && path[shared] === prev.path[shared]) shared++;
      keep = Math.min(prev.hop, shared - 1);
    }
    shown.current = { key: runKey, path, hop: keep };
    setHop(keep);
    const timers: number[] = [];
    for (let i = keep + 1; i < path.length; i++) {
      timers.push(window.setTimeout(() => {
        shown.current = { key: runKey, path, hop: i };
        setHop(i);
      }, firstDelayMs + (i - keep - 1) * stepMs));
    }
    return () => timers.forEach(clearTimeout);
  }, [path, runKey, stepMs, firstDelayMs]);

  return hop;
}
