"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import AnimatedCount from "@/components/AnimatedCount";
import { api } from "@/lib/api";

type Overview = { schools: number; students: number; teachers: number; stre_registrations: number };

const metrics = [
  { key: "schools", label: "Active Schools", tone: "[--hue:235]" },
  { key: "students", label: "Active Students", tone: "[--hue:164]" },
  { key: "teachers", label: "Active Teachers", tone: "[--hue:24]" },
  { key: "stre_registrations", label: "STRE Exam Registrations", tone: "[--hue:278]" },
] as const;

const illustrations = {
  schools: <>
    <path d="M49 25V7l16 4-16 5" fill="currentColor" />
    <path d="M13 74V41h72v33" fill="var(--paper)" />
    <path d="M30 74V37l19-14 19 14v37" fill="var(--paper)" />
    <path d="M25 39 49 21l24 18M7 74h84M20 49h3m-3 8h3m-3 8h3m52-16h3m-3 8h3m-3 8h3" />
    <circle cx="49" cy="43" r="8" /><path d="M49 39v4l3 2M42 74V59h14v15M49 59v15" />
  </>,
  students: <>
    {[24, 74].map(x => <g key={x} transform={`translate(${x} 0)`}>
      <circle cy="38" r="10" fill="var(--paper)" />
      <path d="M-17 68v-5a17 12 0 0 1 34 0v5Z" fill="var(--paper)" />
    </g>)}
    <circle cx="49" cy="30" r="14" fill="var(--paper)" />
    <path d="M25 73v-8c0-23 48-23 48 0v8Z" fill="var(--paper)" />
    <path d="m40 50 9 12 9-12M49 62v11M35 66v7m28-7v7" />
  </>,
  teachers: <>
    <path d="M71 60H26a7 7 0 0 0 0 14h50M27 67h42M72 60a6 6 0 0 1 0-12H27a6 6 0 0 0 0 12M32 54h33" fill="var(--paper)" />
    <path d="M25 28v11q23 15 46 0V28" fill="var(--paper)" />
    <path d="m9 23 39-15 40 15-40 15Z" fill="var(--paper)" />
    <path d="m48 23 35 3v19m-3 6 3-6 3 6" />
  </>,
  stre_registrations: <g transform="rotate(9 50 43)">
    <rect x="19" y="11" width="55" height="65" rx="7" fill="var(--paper)" />
    <rect x="34" y="6" width="25" height="12" rx="4" fill="var(--paper)" />
    <path d="m28 32 4 4 7-9m-11 19 4 4 7-9m7-10h17M46 45h11M29 62h15" />
    <path d="m55 68 3-12 24-27 9 8-24 27Z" fill="var(--paper)" />
    <path d="m77 35 9 8M58 56l9 8" />
  </g>,
};

export default function PublicOverview() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState(false);

  const loadOverview = useCallback(() => {
    setError(false);
    api<Overview>("/public-overview/")
      .then(setOverview)
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  return (
    <section id="community" aria-label="School community overview" className="bg-white px-4 pt-10 pb-4 sm:px-8 sm:pt-14 sm:pb-6">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-col items-center justify-between gap-4 overflow-hidden rounded-2xl bg-indigo-50 pt-6 text-center md:flex-row md:pt-0 md:text-left">
          <div className="px-6 md:py-6 lg:px-10">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Our community <span className="text-indigo-600">at a glance</span></h2>
          <p className="mt-2 text-xs leading-5 text-slate-500 sm:text-sm">Active schools, students, teachers and STRE registrations across Oshitech.</p>
          </div>
          <Image src="/oshitech/10-campus-stats-background.svg" width={1600} height={600} alt="" className="w-full self-stretch object-cover md:w-[42%] md:[mask-image:linear-gradient(to_right,transparent,black_20%)]" />
        </div>
        {error ? (
          <div role="alert" className="mx-auto mt-8 max-w-xl rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-center text-sm text-amber-900">
            <p>Community overview is temporarily unavailable.</p>
            <button type="button" onClick={loadOverview} className="mt-2 font-semibold underline underline-offset-2">Try again</button>
          </div>
        ) : (
          <div className="mt-6 grid grid-cols-2 gap-3 sm:mt-8 sm:gap-5 lg:grid-cols-4">
            {metrics.map((metric) => {
              const count = overview?.[metric.key]?.toLocaleString("en-IN");
              return (
              <article
                key={metric.key}
                className={`community-stat ${metric.tone} relative isolate flex flex-col justify-between gap-3 overflow-hidden rounded-2xl border p-4 sm:p-5 motion-safe:transition-transform motion-safe:hover:-translate-y-1`}
              >
                <h3 className="text-xs font-semibold leading-5 sm:text-[15px]">{metric.label}</h3>
                <div className="flex items-end justify-between gap-1">
                  <strong className="text-3xl leading-none font-bold tracking-tight tabular-nums sm:text-[2.625rem]"
                    style={count ? { fontSize: `min(2.625rem, 28cqw, ${100 / count.length}cqw)` } : undefined}>
                    {overview ? <AnimatedCount value={overview[metric.key]} /> : <span className="inline-block h-8 w-12 animate-pulse rounded-md bg-slate-200" aria-label="Loading" />}
                  </strong>
                  <svg aria-hidden="true" viewBox="0 0 98 84" className="w-[36%] max-w-20 shrink-0 sm:-mb-1 sm:-mt-4" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
                    {illustrations[metric.key]}
                  </svg>
                </div>
              </article>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
