"use client";
import Link from "next/link";
import { shortDate, usePublicNotices } from "@/lib/publicNotices";
import Icon from "@/components/Icon";
import NoticeNewBadge from "@/components/NoticeNewBadge";
import { streExamDateText } from "@/lib/stre";

const TONE: Record<string, string> = { stre: "status-pill--amber", holiday: "status-pill--green", exam: "status-pill--amber", event: "status-pill--indigo", circular: "status-pill--slate", notice: "status-pill--indigo" };

/** Home page ka chhota notice preview; pura board /notices par hai. */
export default function PublicNoticeBoardPreview() {
  const data = usePublicNotices();
  const streFallback = data?.stre && !(data.stre_notices?.length)
    ? [{ id: `stre-${data.stre.code}`, title: data.stre.title, body: `Registration is open. Exam date: ${streExamDateText(shortDate(data.stre.exam_date), data.stre.exam_date_note)} · Last date: ${shortDate(data.stre.last_date)}.`, category: "stre", school: "STRE exam cell", event_date: data.stre.exam_date, end_date: null, publish_on: new Date().toISOString().slice(0, 10), is_pinned: true, attachment_url: null }]
    : [];
  const notices = [
    ...(data?.stre_notices ?? []).map((n) => ({ ...n, category: "stre", school: "STRE exam cell", event_date: null, end_date: null })),
    ...streFallback,
    ...(data?.notices ?? []),
  ].slice(0, 3);

  return (
    <section className="scroll-mt-28 px-4 py-10 sm:px-8 sm:py-12">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Notice board</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Latest updates</h2>
          </div>
          <Link href="/notices" className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:text-indigo-800">View all notices<Icon name="arrow" size={15} /></Link>
        </div>
        <div className="mt-6 grid gap-3">
          {!data && <p className="public-info-card [--card-start:18] rounded-2xl p-5 text-sm text-slate-600">Loading notices…</p>}
          {data && notices.length === 0 && <p className="public-info-card [--card-start:18] rounded-2xl border border-slate-200 p-6 text-center text-sm text-slate-600">No public notices right now. Schools post holidays, events and circulars here.</p>}
          {notices.map((n) => (
            <Link key={n.id} href="/notices" className="public-info-card [--card-start:18] group flex items-center gap-3 rounded-2xl border border-slate-200 p-4 shadow-sm transition hover:border-indigo-300 hover:shadow-md sm:p-5">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-indigo-50 text-indigo-700"><Icon name={n.category === "holiday" ? "calendar" : "megaphone"} size={17} /></span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <NoticeNewBadge publishOn={n.publish_on} />
                  <b className="text-sm font-semibold text-slate-900">{n.is_pinned ? "📌 " : ""}{n.title}</b>
                  <span className={`status-pill ${TONE[n.category] ?? "status-pill--slate"}`}>{n.category === "stre" ? "STRE" : n.category.replace(/^./, (c) => c.toUpperCase())}</span>
                </div>
                <p className="mt-1 text-xs text-slate-600">{n.school} · Posted {shortDate(n.publish_on)}</p>
              </div>
              <span className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-indigo-600 opacity-0 transition group-hover:opacity-100">Click here<Icon name="arrow" size={13} /></span>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}
