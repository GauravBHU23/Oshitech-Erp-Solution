"use client";
import { useEffect, useState } from "react";
import { getStrePublicInfo } from "@/lib/strePublic";

/** null = abhi pata nahi; true = result website par dikhana hai. */
export function useStreResultsOn() {
  const [on, setOn] = useState<boolean | null>(null);
  useEffect(() => {
    let alive = true;
    getStrePublicInfo().then((info) => { if (alive) setOn(info.results_published); }).catch(() => {});
    return () => { alive = false; };
  }, []);
  return on;
}
