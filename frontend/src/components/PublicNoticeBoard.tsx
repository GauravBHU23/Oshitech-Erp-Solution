"use client";
import Link from "next/link";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { shortDate, usePublicNotices } from "@/lib/publicNotices";
import Icon from "@/components/Icon";
import NoticeNewBadge from "@/components/NoticeNewBadge";
import { streExamDateText } from "@/lib/stre";

const TONE: Record<string, string> = { admission: "status-pill--green", stre: "status-pill--amber", holiday: "status-pill--green", exam: "status-pill--amber", event: "status-pill--indigo", circular: "status-pill--slate", notice: "status-pill--indigo" };

/** Each kind of notice gets its own colour and icon so they are easy to tell apart. */
type NoticeKind = "stre-registration" | "stre" | "applications" | "holiday" | "school";
const KIND_STYLE: Record<NoticeKind, { icon: string; iconBox: string; accent: string; button: string }> = {
  "stre-registration": { icon: "award", iconBox: "bg-amber-100 text-amber-700", accent: "before:bg-amber-400", button: "bg-amber-500 hover:bg-amber-600" },
  stre: { icon: "megaphone", iconBox: "bg-violet-100 text-violet-700", accent: "before:bg-violet-500", button: "bg-violet-600 hover:bg-violet-700" },
  applications: { icon: "userPlus", iconBox: "bg-emerald-100 text-emerald-700", accent: "before:bg-emerald-500", button: "bg-emerald-600 hover:bg-emerald-700" },
  holiday: { icon: "calendar", iconBox: "bg-sky-100 text-sky-700", accent: "before:bg-sky-500", button: "bg-sky-600 hover:bg-sky-700" },
  school: { icon: "school", iconBox: "bg-indigo-100 text-indigo-700", accent: "before:bg-indigo-500", button: "bg-indigo-600 hover:bg-indigo-700" },
};

/** Home page Notice Board: har minute apne aap update hota hai. */
type NoticeItem = { id: string; title: string; body?: string | null; category: string; school: string; event_date: string | null; end_date: string | null; publish_on: string; is_pinned: boolean; attachment_url?: string | null; href?: string; cta?: string; isNew?: boolean; kind?: NoticeKind };

function NoticeRow({ n, copy = false }: { n: NoticeItem; copy?: boolean }) {
  const [open, setOpen] = useState(false);
  // Tidy admin-typed text: trim indents, drop a first line that just repeats the title,
  // and turn "- item" lines into readable "• item".
  const lines = (n.body || "").replace(/\r/g, "").split("\n").map((line) => line.trim());
  const titleKey = n.title.toLowerCase().replace(/[^a-z0-9]/g, "");
  const firstKey = (lines.find(Boolean) ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");
  if (firstKey && titleKey.startsWith(firstKey)) lines.splice(lines.findIndex(Boolean), 1);
  const clean = lines.map((line) => line.replace(/^[-*]\s+/, "• ")).join("\n").replace(/\n{3,}/g, "\n\n").trim();
  const long = clean.length > 140 || clean.split("\n").length > 2;
  const style = KIND_STYLE[n.kind ?? (n.category === "holiday" ? "holiday" : n.category === "stre" ? "stre" : "school")];
  return <li aria-hidden={copy || undefined} className={`public-info-card [--card-start:14] relative z-10 flex items-start gap-3 border-b border-slate-100 p-3.5 pl-5 before:absolute before:inset-y-3 before:left-0 before:w-1 before:rounded-r-full sm:p-4 sm:pl-6 ${style.accent}`}>
    <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${style.iconBox}`}><Icon name={style.icon} size={18} /></span>
    <div className="min-w-0 flex-1">
      <div className="flex flex-wrap items-center gap-2">
        <NoticeNewBadge publishOn={n.publish_on} force={n.isNew} />
        <b className="text-[15px] font-semibold leading-6 tracking-[-.01em] text-slate-900">{n.is_pinned ? "📌 " : ""}{n.title}</b>
        <span className={`status-pill ${TONE[n.category] ?? "status-pill--slate"}`}>{n.category === "stre" ? "STRE" : n.category.replace(/^./, (c: string) => c.toUpperCase())}</span>
      </div>
      {clean && <p className={`mt-1.5 break-words text-sm leading-6 text-slate-600 ${open ? "whitespace-pre-line" : "line-clamp-2"}`}>{open ? clean : clean.replace(/\s*\n+\s*/g, " ")}</p>}
      <p className="mt-1.5 text-xs text-slate-500">{n.school}{n.event_date ? ` · On ${shortDate(n.event_date)}${n.end_date && n.end_date !== n.event_date ? ` – ${shortDate(n.end_date)}` : ""}` : ""} · Posted {shortDate(n.publish_on)}{long && <> · <button type="button" tabIndex={copy ? -1 : undefined} onClick={() => setOpen((v) => !v)} className="font-semibold text-indigo-700 hover:text-indigo-900">{open ? "Show less" : "Read more"}</button></>}</p>
    </div>
    {n.attachment_url ? <a href={n.attachment_url} tabIndex={copy ? -1 : undefined} target="_blank" rel="noopener" className={`inline-flex shrink-0 items-center gap-1.5 self-center rounded-lg px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition ${style.button}`}><Icon name="download" size={13} />Click here</a>
      : n.href ? <Link href={n.href} tabIndex={copy ? -1 : undefined} className={`inline-flex shrink-0 items-center gap-1.5 self-center rounded-lg px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition ${style.button}`}>{n.cta ?? "Click here"}<Icon name="arrow" size={13} /></Link> : null}
  </li>;
}

export default function PublicNoticeBoard({ preview = false }: { preview?: boolean }) {
  const data = usePublicNotices();
  // School ke public notices + STRE exam cell ke notices (dono me PDF ho sakti hai)
  const today = new Date().toISOString().slice(0, 10);
  // Same three highlights as the ticker: STRE registration, STRE exam-cell notices, and applications.
  const streRegistration: NoticeItem[] = data?.stre
    ? [{ id: `stre-${data.stre.code}`, title: "STRE registration open", body: `Exam ${streExamDateText(shortDate(data.stre.exam_date), data.stre.exam_date_note)} · Last date ${shortDate(data.stre.last_date)}${Number(data.stre.fee) > 0 ? ` · Fee ₹${Number(data.stre.fee).toLocaleString("en-IN")}` : " · Free"}.`, category: "stre", school: "STRE exam cell", event_date: null, end_date: null, publish_on: today, is_pinned: true, attachment_url: null, href: "/stre", cta: "Register now", isNew: true, kind: "stre-registration" }]
    : [];
  const applications: NoticeItem[] = data
    ? [{ id: "applications-open", title: "Student & teacher applications are open", body: "Schools on Oshitech ERP are accepting applications. Search your school by name and apply; the school approves it.", category: "admission", school: "Oshitech ERP", event_date: null, end_date: null, publish_on: today, is_pinned: false, attachment_url: null, href: "/register/student", cta: "Apply now", isNew: true, kind: "applications" }]
    : [];
  const notices = [
    ...streRegistration,
    ...(data?.stre_notices ?? []).map((n) => ({ ...n, category: "stre", school: "STRE exam cell", event_date: null, end_date: null, kind: "stre" as NoticeKind })),
    ...applications,
    ...(data?.notices ?? []),
  ];
  const noticeListRef = useRef<HTMLUListElement>(null);
  const [pointerPaused, setPointerPaused] = useState(false);
  const [focusPaused, setFocusPaused] = useState(false);
  const [touchPaused, setTouchPaused] = useState(false);
  // Repeat short lists so there is always enough content to scroll in a loop.
  // Home preview box always loops; the full Notice Board page loops only when the list is long.
  const copies = !notices.length ? 1 : preview ? Math.max(2, Math.ceil(6 / notices.length)) : notices.length >= 2 ? 2 : 1;
  const paused = pointerPaused || focusPaused || touchPaused;

  // On touch devices, pointerenter/leave don't fire the way they do with a mouse, so the
  // auto-scroll timer kept fighting the user's own finger-drag every 40ms, making manual
  // scrolling feel broken. Pause on touchstart and keep it paused through momentum
  // scrolling (resume a beat after the last touchend/scroll event settles).
  useEffect(() => {
    const list = noticeListRef.current;
    if (!list) return;
    let resumeTimer: number | undefined;
    const pauseForTouch = () => {
      setTouchPaused(true);
      window.clearTimeout(resumeTimer);
      resumeTimer = window.setTimeout(() => setTouchPaused(false), 1500);
    };
    list.addEventListener("touchstart", pauseForTouch, { passive: true });
    list.addEventListener("touchmove", pauseForTouch, { passive: true });
    return () => {
      list.removeEventListener("touchstart", pauseForTouch);
      list.removeEventListener("touchmove", pauseForTouch);
      window.clearTimeout(resumeTimer);
    };
  }, []);

  useEffect(() => {
    const list = noticeListRef.current;
    if (!list || paused || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    // Continuous loop: the list is rendered `copies` times, so when one full copy has
    // scrolled past we jump back by exactly that height — the motion looks endless.
    const timer = window.setInterval(() => {
      const loop = list.scrollHeight / copies;
      if (list.scrollHeight <= list.clientHeight) return;
      list.scrollTop += 1;
      if (list.scrollTop >= loop) list.scrollTop -= loop;
    }, 40);

    return () => window.clearInterval(timer);
  }, [notices.length, paused, copies]);

  return (
    <section id="notices" className="scroll-mt-28 px-4 py-10 sm:px-8 sm:py-12">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Notice board</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Latest updates</h2>
          </div>
          <span className="inline-flex items-center gap-1.5 text-xs text-slate-500"><span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />Auto-scrolls · tap, hover or focus to pause</span>
        </div>
        <div className={`mt-6 grid gap-4 ${preview ? "lg:grid-cols-[1fr_300px]" : ""}`}>
          <ul
            ref={noticeListRef}
            aria-label="Public notices"
            aria-live="off"
            onPointerEnter={() => setPointerPaused(true)}
            onPointerLeave={() => setPointerPaused(false)}
            onFocusCapture={() => setFocusPaused(true)}
            onBlurCapture={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setFocusPaused(false);
            }}
            className={`notice-board-list relative isolate ${preview ? "h-[230px]" : copies > 1 ? "h-[300px] sm:h-[320px]" : "max-h-[460px]"} overflow-y-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden rounded-2xl border border-slate-200 bg-white shadow-sm`}
          >
            {!data && <li className="public-info-card [--card-start:14] relative z-10 p-5 text-sm text-slate-400">Loading notices…</li>}
            {data && notices.length === 0 && <li className="public-info-card [--card-start:218] relative z-10 flex h-full flex-col items-center justify-center gap-2 p-6 text-center text-sm text-slate-500">
              <Icon name="megaphone" size={24} />
              <strong className="text-slate-800">No public notices right now.</strong>
              Schools post holidays, events and circulars here.
            </li>}
            {Array.from({ length: copies }, (_, c) => notices.map((n) => <NoticeRow key={`${c}-${n.id}`} n={n} copy={c > 0} />))}
          </ul>
          {preview ? (
            <Link href="/notices" className="group flex flex-col overflow-hidden rounded-2xl border border-indigo-200 bg-indigo-50">
              <span className="flex flex-1 items-center justify-center p-3"><Image src="/oshitech/11-notice-board.svg" alt="" width={800} height={600} className="h-32 w-auto object-contain lg:h-36" /></span>
              <span className="flex items-center justify-between gap-2 bg-indigo-700 px-5 py-3 text-sm font-semibold text-white group-hover:bg-indigo-800">
                View all notices <Icon name="arrow" size={16} />
              </span>
            </Link>
          ) : null}
        </div>
      </div>
    </section>
  );
}
