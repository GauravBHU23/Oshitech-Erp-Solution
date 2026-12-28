import { api } from "./api";
import type { StreExamSlot, StrePaymentInfo } from "./stre";

export interface StrePublicInfo {
  exam: null | { title: string; code: string; exam_date: string; exam_date_note?: string; exam_time: string; last_date: string; fee: string; venue: string; instructions: string; online_window_start?: string | null; online_window_end?: string | null };
  slots: StreExamSlot[];
  subjects: string[];
  interest_options: string[];
  payment: StrePaymentInfo;
  results_published: boolean;
  candidate_login_open?: boolean;
  admit_card_open?: boolean;
}

let request: Promise<StrePublicInfo> | undefined;
let cached: { data: StrePublicInfo; expiresAt: number } | undefined;

export function getStrePublicInfo() {
  if (cached && Date.now() < cached.expiresAt) return Promise.resolve(cached.data);
  if (!request) {
    request = api<StrePublicInfo>("/stre/public/").then((data) => {
      cached = { data, expiresAt: Date.now() + 30_000 };
      return data;
    }).finally(() => { request = undefined; });
  }
  return request;
}
