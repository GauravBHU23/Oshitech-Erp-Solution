"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";
import Spinner from "@/components/Spinner";
import TeamMemberCard, { type TeamMember } from "@/components/TeamMemberCard";
import { api } from "@/lib/api";

const GROUPS: { key: string; title: string }[] = [
  { key: "mentor", title: "Mentors & Guides" },
  { key: "lead", title: "Team Lead" },
  { key: "developer", title: "Developers" },
  { key: "designer", title: "Designers" },
  { key: "member", title: "Team Members" },
];

function SectionTitle({ children }: { children: string }) {
  return <div className="flex items-center justify-center gap-4"><span className="h-px w-16 bg-gradient-to-r from-transparent to-slate-300" /><h2 className="text-xs font-bold uppercase tracking-[.25em] text-slate-500">{children}</h2><span className="h-px w-16 bg-gradient-to-l from-transparent to-slate-300" /></div>;
}

export default function WebTeamPage() {
  const [members, setMembers] = useState<TeamMember[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api<{ results: TeamMember[] }>("/web-team/").then((d) => setMembers(d.results)).catch(() => { setMembers([]); setFailed(true); });
  }, []);

  return <>
    <SiteHeader />
    <main className="min-h-[70vh] bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,.08),transparent_60%)]">
      <section className="mx-auto max-w-6xl px-4 pb-6 pt-12 text-center sm:px-8 sm:pt-16">
        <span className="inline-flex rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-[11px] font-bold uppercase tracking-[.18em] text-indigo-700">Official tech team</span>
        <h1 className="mt-5 text-4xl font-black tracking-tight text-slate-900 sm:text-6xl">Oshitech <span className="bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">Web Team</span></h1>
        <p className="mx-auto mt-4 max-w-2xl text-base leading-7 text-slate-600 sm:text-lg">The people who build and run Oshitech Education ERP. We <b className="text-slate-900">Design</b>, <b className="text-slate-900">Develop</b> and <b className="text-slate-900">Deploy</b>.</p>
      </section>
      <div className="mx-auto max-w-6xl space-y-14 px-4 pb-16 pt-6 sm:px-8">
        {members === null && <div className="grid place-items-center py-16"><Spinner /></div>}
        {members !== null && members.length === 0 && <div className="mx-auto max-w-md rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center"><p className="text-sm font-semibold text-slate-800">{failed ? "The team list could not be loaded." : "Team members will appear here soon."}</p><p className="mt-1 text-xs text-slate-500">{failed ? "Please refresh the page in a moment." : <>Questions? <Link href="/contact" className="font-semibold text-indigo-600 hover:underline">Contact us</Link>.</>}</p></div>}
        {members && GROUPS.map(({ key, title }) => {
          const rows = members.filter((m) => m.group === key);
          if (!rows.length) return null;
          return <section key={key}>
            <SectionTitle>{title}</SectionTitle>
            <div className="mt-8 flex flex-wrap justify-center gap-6">{rows.map((m) => <TeamMemberCard key={m.id} member={m} />)}</div>
          </section>;
        })}
      </div>
    </main>
    <MarketingFooter />
  </>;
}
