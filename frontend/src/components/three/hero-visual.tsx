"use client";

import dynamic from "next/dynamic";
import { Component, useEffect, useState } from "react";

// Three.js only runs in the browser; load it lazily so the chat is interactive first.
const HeroBag = dynamic(() => import("./hero-bag"), { ssr: false, loading: () => <Fallback /> });

function Fallback() {
  return (
    <div className="grid h-full place-items-center" aria-hidden>
      <div className="size-40 rounded-[2rem] bg-gradient-to-br from-violet to-violet-deep opacity-80 shadow-[0_0_80px_-10px] shadow-violet" />
    </div>
  );
}

class Boundary extends Component<{ children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? <Fallback /> : this.props.children; }
}

export function HeroVisual() {
  const [ok, setOk] = useState<boolean | null>(null);
  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let webgl = false;
    try { webgl = !!document.createElement("canvas").getContext("webgl2"); } catch {}
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setOk(webgl && !reduced);
  }, []);
  if (!ok) return <Fallback />;
  return <Boundary><HeroBag /></Boundary>;
}
