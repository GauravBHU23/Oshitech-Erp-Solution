"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Mentor = { id: string; name: string; organization: string; photo_url: string | null; designation: string; domain: string; experience_years: number; bio: string; linkedin_url: string };

export default function MentorShowcase() {
  const [mentors, setMentors] = useState<Mentor[]>([]);
  const [selectedMentor, setSelectedMentor] = useState<Mentor | null>(null);

  useEffect(() => {
    api<{ results: Mentor[] }>("/mentors/")
      .then((data) => setMentors(data.results))
      .catch(() => setMentors([]));
  }, []);

  useEffect(() => {
    if (!selectedMentor) return;
    const onKeyDown = (event: KeyboardEvent) => { if (event.key === "Escape") setSelectedMentor(null); };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [selectedMentor]);

  if (!mentors.length) return null;

  return (
    <section id="mentors" className="relative overflow-hidden bg-gradient-to-br from-amber-50 via-white to-indigo-50 px-4 py-14 text-slate-900 sm:px-8 sm:py-20">
      <div className="pointer-events-none absolute -left-24 top-10 -z-10 h-64 w-64 rounded-full bg-amber-200/45 blur-3xl" />
      <div className="pointer-events-none absolute -right-16 bottom-0 -z-10 h-72 w-72 rounded-full bg-indigo-200/50 blur-3xl" />
      <div className="mx-auto max-w-7xl">
        <div className="max-w-2xl animate-rise-in">
          <p className="text-[11px] font-bold uppercase tracking-[.24em] text-amber-600">Mentor network</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-5xl">Learn from people who have built the real thing.</h2>
          <p className="mt-4 text-sm leading-6 text-slate-600 sm:text-base">Explore verified mentors who bring practical experience, clear guidance and a real-world perspective to every learner.</p>
        </div>
        <div className="mt-9 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {mentors.map((mentor, index) => (
            <article key={mentor.id} style={{ animationDelay: `${index * 90}ms` }} className="public-info-card [--card-start:44] [--card-light:96%] group relative animate-rise-in overflow-hidden rounded-3xl border border-slate-200/80 p-6 shadow-xl shadow-indigo-100/60 backdrop-blur transition duration-300 hover:-translate-y-1 hover:border-amber-300 hover:shadow-2xl hover:shadow-indigo-200/60">
              <div className="absolute right-0 top-0 h-24 w-24 rounded-full bg-amber-200/40 blur-2xl transition group-hover:bg-amber-300/60" />
              <div className="relative flex items-center gap-4">
                <div className="grid h-16 w-16 shrink-0 place-items-center overflow-hidden rounded-2xl border border-amber-100 bg-gradient-to-br from-amber-100 to-indigo-100 text-xl font-bold text-indigo-900 shadow-lg">{mentor.photo_url ? <img className="h-full w-full object-cover" src={mentor.photo_url} alt={`${mentor.name} profile`} /> : mentor.name.slice(0, 1).toUpperCase()}</div>
                <div className="min-w-0"><span className="inline-flex rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[9px] font-bold uppercase tracking-[.14em] text-amber-700">Mentor</span><h3 className="mt-2 truncate text-lg font-semibold text-slate-900">{mentor.name}</h3><p className="text-xs text-slate-600">{mentor.designation || "Academic Mentor"}</p><p className="mt-1 text-xs font-medium text-indigo-700">{mentor.domain || "Academic guidance"} {mentor.experience_years > 0 ? ` · ${mentor.experience_years} yrs experience` : ""}</p></div>
              </div>
              {mentor.bio && <p className="relative mt-5 line-clamp-4 text-sm leading-6 text-slate-600">{mentor.bio}</p>}
              <div className="relative mt-5 flex items-center justify-between gap-3 border-t border-slate-100 pt-4 text-xs text-slate-500"><span className="flex min-w-0 items-center gap-2 truncate"><span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{mentor.organization || "OSHITECH mentor"}</span><button type="button" onClick={() => setSelectedMentor(mentor)} aria-label={`Read full profile of ${mentor.name}`} className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-indigo-200 bg-indigo-50 text-indigo-700 shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-100 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-offset-2"><svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h13" /><path d="m13 6 6 6-6 6" /></svg></button></div>
            </article>
          ))}
        </div>
      </div>

      {selectedMentor && <div className="fixed inset-0 z-[100] grid place-items-center bg-slate-950/55 p-4 backdrop-blur-sm" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedMentor(null); }}><div id="mentor-detail-modal" role="dialog" aria-modal="true" aria-labelledby="mentor-detail-title" className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-amber-200 bg-white p-6 text-slate-900 shadow-2xl sm:p-8"><div className="flex items-start justify-between gap-4"><div className="flex items-center gap-4"><div className="grid h-16 w-16 shrink-0 place-items-center overflow-hidden rounded-2xl border border-amber-100 bg-gradient-to-br from-amber-100 to-indigo-100 text-xl font-bold text-indigo-900 shadow-lg">{selectedMentor.photo_url ? <img className="h-full w-full object-cover" src={selectedMentor.photo_url} alt={`${selectedMentor.name} profile`} /> : selectedMentor.name.slice(0, 1).toUpperCase()}</div><div><span className="inline-flex rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[9px] font-bold uppercase tracking-[.14em] text-amber-700">Mentor</span><h2 id="mentor-detail-title" className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">{selectedMentor.name}</h2><p className="text-sm text-slate-600">{selectedMentor.designation || "Academic Mentor"}</p></div></div><button type="button" onClick={() => setSelectedMentor(null)} aria-label="Close mentor profile" className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-slate-200 bg-slate-50 text-slate-600 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-400"><svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg></button></div><div className="mt-6 flex flex-wrap gap-2 text-xs font-medium text-indigo-700"><span className="rounded-full bg-indigo-50 px-3 py-1.5">{selectedMentor.domain || "Academic guidance"}</span>{selectedMentor.experience_years > 0 && <span className="rounded-full bg-indigo-50 px-3 py-1.5">{selectedMentor.experience_years} yrs experience</span>}{selectedMentor.linkedin_url && <a href={selectedMentor.linkedin_url} target="_blank" rel="noopener noreferrer" className="rounded-full bg-indigo-600 px-3 py-1.5 text-white hover:bg-indigo-700">LinkedIn ↗</a>}</div><p className="mt-6 whitespace-pre-line text-base leading-7 text-slate-600">{selectedMentor.bio || "This mentor profile does not have a biography yet."}</p><div className="mt-6 border-t border-slate-100 pt-4 text-sm text-slate-500"><span className="mr-2 inline-block h-2 w-2 rounded-full bg-emerald-500" />{selectedMentor.organization || "OSHITECH mentor"}</div></div></div>}
    </section>
  );
}
