"use client";
import { useCallback, useEffect, useState } from "react";
import { getStrePublicInfo } from "@/lib/strePublic";

/** null = abhi pata nahi; true = result website par dikhana hai; "error" = server se jawab nahi aaya. */
export function useStreResultsOn() {
  const [on, setOn] = useState<boolean | null | "error">(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let alive = true;
    getStrePublicInfo()
      .then((info) => { if (alive) setOn(info.results_published); })
      .catch(() => { if (alive) setOn("error"); });
    return () => { alive = false; };
  }, [attempt]);
  const retry = useCallback(() => { setOn(null); setAttempt((n) => n + 1); }, []);
  return { on, retry };
}
