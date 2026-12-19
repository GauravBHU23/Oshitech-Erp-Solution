"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import Icon from "@/components/Icon";

// The SVG uses local OpenStreetMap geometry centred on this campus pin.
const destination = "25.2623125,82.9893125";
const levels = [1.32, 1.65, 2.1, 2.65];

export default function CampusMap() {
  const [zoom, setZoom] = useState(1);
  const viewport = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number } | null>(null);

  function center() {
    const map = viewport.current;
    if (!map) return;
    map.scrollLeft = (map.scrollWidth - map.clientWidth) / 2;
    map.scrollTop = (map.scrollHeight - map.clientHeight) / 2;
  }

  useEffect(center, [zoom]);

  useEffect(() => {
    const resize = new ResizeObserver(center);
    resize.observe(viewport.current!);
    return () => resize.disconnect();
  }, []);

  return (
    <section aria-label="Campus location" className="public-info-card [--card-start:143] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-lg shadow-slate-900/5">
      <div className="relative isolate bg-[#edf0f8]">
        <div
          ref={viewport}
          tabIndex={0}
          aria-label="IIT (BHU) campus map. Drag or use arrow keys to move."
          className="h-[278px] cursor-grab select-none overflow-auto overscroll-x-contain active:cursor-grabbing sm:h-[316px] [scrollbar-width:none]"
          onPointerDown={(e) => {
            if (e.pointerType !== "mouse" || e.button !== 0) return;
            e.currentTarget.setPointerCapture(e.pointerId);
            drag.current = { x: e.clientX + e.currentTarget.scrollLeft, y: e.clientY + e.currentTarget.scrollTop };
          }}
          onPointerMove={(e) => {
            if (!drag.current || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
            e.currentTarget.scrollTo(drag.current.x - e.clientX, drag.current.y - e.clientY);
          }}
          onLostPointerCapture={() => { drag.current = null; }}
        >
          <div className="relative aspect-[2040/1460]" style={{ width: `max(${levels[zoom] * 100}%, ${levels[zoom] * 420}px)` }}>
            <Image unoptimized fill src="/iit-bhu-campus.svg" draggable={false} alt="IIT (BHU) Varanasi near the Main Library and Rajputana Ground" />
            <div className="pointer-events-none absolute left-1/2 top-1/2 flex -translate-x-1/2 -translate-y-full flex-col items-center">
              <span className="mb-1 whitespace-nowrap rounded-lg bg-[#18264b] px-3 py-1.5 text-xs font-bold text-white shadow-lg">IIT (BHU) Varanasi</span>
              <svg aria-hidden="true" width="40" height="48" viewBox="0 0 40 48" className="drop-shadow-lg">
                <path d="M20 46C17 42 3 30 3 19a17 17 0 1 1 34 0C37 30 23 42 20 46Z" fill="#4f46e5" stroke="white" strokeWidth="3" />
                <circle cx="20" cy="19" r="6" fill="white" />
              </svg>
            </div>
          </div>
        </div>
        <div className="absolute right-3 top-3 grid overflow-hidden rounded-xl border border-white/80 bg-white text-slate-800 shadow-md">
          <button type="button" aria-label="Zoom in" disabled={zoom === levels.length - 1} onClick={() => setZoom(zoom + 1)} className="h-10 w-10 text-xl hover:bg-indigo-50 disabled:opacity-40">+</button>
          <button type="button" aria-label="Zoom out" disabled={!zoom} onClick={() => setZoom(zoom - 1)} className="h-10 w-10 border-y border-slate-200 text-xl hover:bg-indigo-50 disabled:opacity-40">−</button>
          <button type="button" aria-label="Centre campus" onClick={center} className="grid h-10 w-10 place-items-center hover:bg-indigo-50">
            <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3"/></svg>
          </button>
        </div>
        <a className="absolute bottom-0 right-0 rounded-tl-md bg-white/95 px-2 py-1 text-[10px] text-slate-700 hover:underline" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 p-4">
        <div>
          <h2 className="text-sm font-bold text-slate-900">IIT (BHU) Varanasi</h2>
          <p className="mt-1 text-xs text-slate-600">Uttar Pradesh, India · 221005</p>
        </div>
        <a href={`https://www.google.com/maps/dir/?api=1&destination=${destination}`} target="_blank" rel="noreferrer" className="btn-primary !px-4 !py-2.5 text-xs">
          Get directions <Icon name="arrow" size={15} className="-rotate-45" />
        </a>
      </div>
    </section>
  );
}
