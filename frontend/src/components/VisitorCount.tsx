"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import AnimatedCount from "@/components/AnimatedCount";

export default function VisitorCount({ compact = false }: { compact?: boolean }) {
  const [count, setCount] = useState<number | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const [loading, setLoading] = useState(false);

  const loadCount = useCallback(async () => {
    setLoading(true);
    setUnavailable(false);
    try {
      const result = await api<{ total_visitors: number }>("/site-visitors/", {
        method: "POST",
      });
      setCount(result.total_visitors);
    } catch {
      setUnavailable(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadCount(); }, [loadCount]);

  if (compact) return <span className="visitor-count-inline inline-flex items-center gap-2 whitespace-nowrap">
    <span className="font-medium text-slate-600">Visitors:</span>
    {count === null
      ? (unavailable ? <button type="button" onClick={() => void loadCount()} disabled={loading} className="font-medium text-indigo-700 hover:text-indigo-900 disabled:opacity-50">retry</button> : <Spinner className="h-3 w-3" />)
      : <AnimatedCount value={count} render={(shown) => <span className="inline-flex gap-[3px]">{String(shown).padStart(Math.max(6, String(count).length), "0").split("").map((digit, i) => <span key={i} className="visitor-digit grid h-[18px] w-[14px] place-items-center rounded-[4px] border border-indigo-200 bg-white font-mono text-[10px] font-semibold leading-none tabular-nums text-indigo-700 shadow-sm">{digit}</span>)}</span>} />}
  </span>;

  return <div className="public-info-card [--card-start:64] [--card-light:93%] visitor-count-card inline-flex items-center gap-3 rounded-xl border border-slate-200 px-4 py-3">
    <span className="visitor-count-card__icon grid h-9 w-9 place-items-center rounded-lg bg-indigo-100 text-indigo-700"><Icon name="users" size={17} /></span>
    <span><span className="block whitespace-nowrap text-[10px] text-slate-600">Unique website visitors</span><span className="mt-0.5 block text-sm font-semibold text-slate-900">{count === null ? (unavailable ? "Unavailable" : <span className="inline-flex items-center gap-2"><Spinner className="h-3.5 w-3.5" />Loading</span>) : <AnimatedCount value={count} />}</span>{unavailable && <button type="button" onClick={() => void loadCount()} disabled={loading} className="mt-1 inline-flex items-center gap-1.5 text-[10px] font-medium text-indigo-700 underline decoration-indigo-200 underline-offset-2 hover:text-indigo-900 disabled:opacity-50">{loading && <Spinner className="h-3 w-3" />}Try again</button>}</span>
  </div>;
}
