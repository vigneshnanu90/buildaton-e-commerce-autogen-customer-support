"use client";

import { useEffect, useRef } from "react";

/** Adds `.in` to every `.reveal` element inside the returned ref once it scrolls into view. */
export function useReveal<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const root = ref.current;
    if (!root) return;
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }),
      { threshold: 0.15 },
    );
    const scan = () => {
      const els = root.matches(".reveal") ? [root] : Array.from(root.querySelectorAll<HTMLElement>(".reveal:not(.in)"));
      els.forEach((el) => io.observe(el));
    };
    scan();
    // content that arrives later from the API (cart cards, FAQ rows) gets revealed too
    const mo = new MutationObserver(scan);
    mo.observe(root, { childList: true, subtree: true });
    return () => { io.disconnect(); mo.disconnect(); };
  }, []);
  return ref;
}

/** 0 → 1 as the element scrolls through the viewport (top hits top → bottom hits bottom). */
export function scrollProgress(el: HTMLElement) {
  const r = el.getBoundingClientRect();
  const span = r.height - window.innerHeight;
  return span <= 0 ? (r.top <= 0 ? 1 : 0) : Math.min(1, Math.max(0, -r.top / span));
}
