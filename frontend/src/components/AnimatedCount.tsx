"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

export default function AnimatedCount({ value, render }: { value: number; render?: (display: number) => ReactNode }) {
  const target = Math.max(0, Math.floor(value));
  const [display, setDisplay] = useState(0);
  const element = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    let frame = 0;
    let observer: IntersectionObserver | undefined;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const start = () => {
      observer?.disconnect();
      if (reduced.matches) { setDisplay(target); return; }
      const started = performance.now();
      const tick = (now: number) => {
        const progress = Math.min(1, (now - started) / 1100);
        setDisplay(Math.round(target * (1 - Math.pow(1 - progress, 3))));
        if (progress < 1) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    };
    if (typeof IntersectionObserver === "undefined" || reduced.matches) start();
    else {
      observer = new IntersectionObserver((entries) => {
        if (entries.some((entry) => entry.isIntersecting)) start();
      }, { threshold: 0.2 });
      if (element.current) observer.observe(element.current);
    }
    return () => { cancelAnimationFrame(frame); observer?.disconnect(); };
  }, [target]);

  return <span ref={element} aria-label={target.toLocaleString("en-IN")} className="tabular-nums"><span aria-hidden="true">{render ? render(display) : display.toLocaleString("en-IN")}</span></span>;
}
