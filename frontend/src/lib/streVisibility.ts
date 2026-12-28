"use client";
import { useEffect, useState } from "react";
import { getStrePublicInfo } from "@/lib/strePublic";

export type StreVisibility = { admitCard: boolean; result: boolean; candidatePortal: boolean };

/** Paths that appear only while the exam cell has switched them on. */
export const STRE_GATED_PATHS: Record<string, keyof StreVisibility> = {
  "/stre/admit-card": "admitCard",
  "/stre/result": "result",
  "/stre/candidate/login": "candidatePortal",
};

/** Admin switches for STRE links. Hidden until the server confirms they are on (no flash of hidden items). */
export function useStreVisibility(): StreVisibility {
  const [state, setState] = useState<StreVisibility>({ admitCard: false, result: false, candidatePortal: false });
  useEffect(() => {
    let alive = true;
    getStrePublicInfo()
      .then((info) => { if (alive) setState({ admitCard: !!info.admit_card_open, result: !!info.results_published, candidatePortal: !!info.candidate_login_open }); })
      .catch(() => undefined);
    return () => { alive = false; };
  }, []);
  return state;
}

export function isStreLinkVisible(href: string, visibility: StreVisibility) {
  const key = STRE_GATED_PATHS[href];
  return key ? visibility[key] : true;
}
