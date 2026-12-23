"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";

type TeacherCard = { id: string; name: string; school_name: string; photo_url: string | null; teaching: { course: string; subject: string }[]; rating_average: number | null; rating_count: number; is_mentor: boolean; designation: string; domain: string; experience_years: number; mentor_bio: string };
type DirectoryResponse = { count: number; next: string | null; results: TeacherCard[] };

const AVATAR_TONES = ["bg-indigo-50 text-indigo-700", "bg-emerald-50 text-emerald-700", "bg-sky-50 text-sky-700", "bg-amber-50 text-amber-700", "bg-rose-50 text-rose-700", "bg-violet-50 text-violet-700"];

function TeacherProfileCard({ teacher, index }: { teacher: TeacherCard; index: number }) {
  const subtitle = teacher.designation || (teacher.is_mentor ? "Mentor" : "Teacher");
  const rating = Math.round(teacher.rating_average ?? 0);
  return <article className="teacher-premium-card group relative flex flex-col overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-[0_1px_2px_rgb(15_23_42/0.04),0_8px_24px_-12px_rgb(79_70_229/0.18)] transition duration-300 hover:-translate-y-1 hover:border-indigo-200 hover:shadow-[0_18px_40px_-16px_rgb(79_70_229/0.35)]">
    <div className="relative h-20 bg-gradient-to-br from-indigo-100 via-violet-50 to-sky-100">
      <div className="absolute -right-6 -top-10 h-28 w-28 rounded-full bg-white/50 blur-2xl" />
      <span className="absolute right-4 top-4 inline-flex items-center gap-1 rounded-full bg-white/90 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-indigo-700 shadow-sm ring-1 ring-indigo-100"><Icon name="check" size={12} strokeWidth={2.6} />Verified</span>
    </div>
    <div className="relative -mt-11 flex flex-1 flex-col px-5 pb-5">
      <div className={`grid h-[84px] w-[84px] place-items-center overflow-hidden rounded-full text-2xl font-semibold ring-4 ring-white shadow-lg shadow-indigo-200/60 ${AVATAR_TONES[index % AVATAR_TONES.length]}`}>{teacher.photo_url ? <img className="h-full w-full object-cover transition duration-500 group-hover:scale-105" src={teacher.photo_url} alt={`${teacher.name} profile`} loading="lazy" decoding="async" /> : teacher.name.slice(0, 1).toUpperCase()}</div>
      <h3 className="mt-3 truncate text-lg font-semibold tracking-tight text-slate-900">{teacher.name}</h3>
      <p className="text-xs font-semibold uppercase tracking-[.14em] text-indigo-600">{subtitle}</p>
      <p className="mt-2 flex items-start gap-1.5 text-sm leading-5 text-slate-600"><Icon name="school" size={15} className="mt-0.5 shrink-0 text-slate-400" /><span className="line-clamp-2">{teacher.school_name}</span></p>
      {(teacher.domain || teacher.experience_years > 0) && <div className="mt-3 flex flex-wrap gap-2 text-[11px] font-medium text-slate-600">{teacher.domain && <span className="inline-flex items-center gap-1 rounded-lg bg-slate-50 px-2 py-1 ring-1 ring-slate-200"><Icon name="book" size={12} />{teacher.domain}</span>}{teacher.experience_years > 0 && <span className="inline-flex items-center gap-1 rounded-lg bg-slate-50 px-2 py-1 ring-1 ring-slate-200"><Icon name="clock" size={12} />{teacher.experience_years}+ yrs</span>}</div>}
      <div className="mt-3">{teacher.rating_count > 0 ? <div className="flex items-center gap-1.5" aria-label={`${teacher.rating_average?.toFixed(1)} out of 5 from ${teacher.rating_count} student ratings`}><span className="flex text-amber-400" aria-hidden="true">{Array.from({ length: 5 }, (_, i) => <Icon key={i} name="star" size={14} className={i < rating ? "fill-current" : "text-slate-200"} />)}</span><span className="text-xs font-semibold text-slate-700">{teacher.rating_average?.toFixed(1)}</span><span className="text-xs text-slate-400">({teacher.rating_count} ratings)</span></div> : <p className="inline-flex items-center gap-1.5 text-xs text-slate-400"><Icon name="star" size={13} />No student ratings yet</p>}</div>
      <div className="mt-auto pt-4"><div className="rounded-2xl bg-gradient-to-br from-slate-50 to-indigo-50/60 p-3.5 ring-1 ring-slate-100"><p className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[.14em] text-slate-500"><Icon name="layers" size={12} />Courses & subjects</p>{teacher.teaching.length > 0 ? <div className="mt-2 flex flex-wrap gap-1.5">{teacher.teaching.map((item) => <span key={`${item.course}-${item.subject}`} className="rounded-full bg-white px-2.5 py-1 text-[11px] font-medium text-indigo-700 shadow-sm ring-1 ring-indigo-100">{item.course} · {item.subject}</span>)}</div> : <p className="mt-1.5 text-xs text-slate-500">Subjects appear once the school assigns them.</p>}</div></div>
    </div>
  </article>;
}

export default function TeacherDirectory() {
  const [teachers, setTeachers] = useState<TeacherCard[]>([]);
  const [nextPage, setNextPage] = useState<number | null>(1);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState(false);

  const load = useCallback(async (page: number) => {
    setLoading(true);
    setLoadError(false);
    try {
      const result = await api<DirectoryResponse>(`/teachers/directory/?page=${page}&page_size=12`);
      setTeachers((current) => page === 1 ? result.results : [...current, ...result.results]);
      setNextPage(result.next ? page + 1 : null);
    } catch {
      setLoadError(true);
      if (page === 1) setNextPage(null);
    } finally {
      setLoading(false);
      setLoaded(true);
    }
  }, []);

  useEffect(() => { void load(1); }, [load]);

  return <section id="teachers" className="scroll-mt-32 bg-[#f8f9fc] px-4 py-10 sm:px-8 sm:py-14">
    <div className="mx-auto max-w-7xl">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Meet the faculty</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Learn from our teachers.</h2></div><p className="max-w-md text-sm leading-6 text-slate-500">Discover verified teachers, the schools they teach at and the subjects they teach.</p></div>
      {loadError && <div role="alert" className="mt-8 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-center text-sm text-amber-900"><p>Teacher profiles could not be loaded.</p><button type="button" onClick={() => void load(1)} className="mt-2 font-semibold underline underline-offset-2">Try again</button></div>}
      {loading && teachers.length === 0 && <div className="mt-9 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((item) => <div key={item} className="h-44 animate-pulse rounded-2xl border border-slate-200 bg-white" />)}</div>}
      {!loadError && !loading && loaded && teachers.length === 0 && <div className="teacher-directory-empty mt-9 rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center"><span className="mx-auto grid h-11 w-11 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon name="teacher" /></span><p className="mt-3 text-sm font-medium text-slate-700">Teacher profiles will appear here</p><p className="mt-1 text-xs text-slate-500">A teacher's profile appears here once the school approves them and the teacher makes it public.</p></div>}
      {teachers.length > 0 && <div className="mt-9 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{teachers.map((teacher, index) => <TeacherProfileCard key={teacher.id} teacher={teacher} index={index} />)}</div>}
      {nextPage && teachers.length > 0 && <div className="mt-8 text-center"><button type="button" disabled={loading} onClick={() => void load(nextPage)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-indigo-200 hover:bg-indigo-50 disabled:opacity-60">{loading ? <><Spinner />Loading teachers…</> : <>Show more teachers<Icon name="arrow" size={15} /></>}</button></div>}
    </div>
  </section>;
}
