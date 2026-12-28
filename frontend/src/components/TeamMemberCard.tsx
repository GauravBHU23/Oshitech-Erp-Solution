"use client";

import { useState, type ReactNode } from "react";

export type TeamMember = {
  id: string; name: string; role: string; group: string; organization: string; skills: string;
  email: string; linkedin_url: string; github_url: string; portfolio_url: string; photo_url: string | null;
};

const svg = { width: 18, height: 18, viewBox: "0 0 24 24", "aria-hidden": true } as const;
const UserIcon = () => <svg {...svg} fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></svg>;
const MailIcon = () => <svg {...svg} fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></svg>;
const LinkedInIcon = () => <svg {...svg} fill="currentColor"><path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28ZM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13ZM7.12 20.45H3.56V9h3.56v11.45ZM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0Z" /></svg>;
const GitHubIcon = () => <svg {...svg} fill="currentColor"><path d="M12 .5a12 12 0 0 0-3.8 23.39c.6.11.82-.26.82-.58v-2.03c-3.34.73-4.04-1.61-4.04-1.61-.55-1.39-1.33-1.76-1.33-1.76-1.09-.75.08-.73.08-.73 1.2.08 1.84 1.24 1.84 1.24 1.07 1.83 2.81 1.3 3.5 1 .1-.78.42-1.3.76-1.6-2.67-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22-.13-.3-.54-1.52.12-3.18 0 0 1-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.28-1.55 3.29-1.23 3.29-1.23.66 1.66.25 2.88.12 3.18.77.84 1.23 1.91 1.23 3.22 0 4.61-2.8 5.62-5.48 5.92.43.37.81 1.1.81 2.22v3.29c0 .32.22.7.83.58A12 12 0 0 0 12 .5Z" /></svg>;

export default function TeamMemberCard({ member }: { member: TeamMember }) {
  const [photoOk, setPhotoOk] = useState(true);
  const links = [
    member.portfolio_url && { label: "Portfolio", href: member.portfolio_url, icon: <UserIcon />, primary: true },
    member.email && { label: "Email", href: `mailto:${member.email}`, icon: <MailIcon /> },
    member.linkedin_url && { label: "LinkedIn", href: member.linkedin_url, icon: <LinkedInIcon /> },
    member.github_url && { label: "GitHub", href: member.github_url, icon: <GitHubIcon /> },
  ].filter(Boolean) as { label: string; href: string; icon: ReactNode; primary?: boolean }[];
  const hoverText = member.skills || member.organization;

  return <article tabIndex={0} className="team-card group flex w-full max-w-[290px] flex-col overflow-hidden rounded-3xl border border-slate-100 bg-white shadow-[0_18px_45px_-22px_rgba(15,23,42,.35)] outline-none transition duration-300 hover:-translate-y-1.5 hover:shadow-[0_28px_60px_-22px_rgba(79,70,229,.45)] focus-visible:ring-2 focus-visible:ring-indigo-400">
    <div className="bg-gradient-to-b from-indigo-50 to-white px-5 pt-5">
      {member.photo_url && photoOk
        ? <img src={member.photo_url} alt={member.name} loading="lazy" onError={() => setPhotoOk(false)} className="mx-auto h-[262px] w-full max-w-[210px] rounded-2xl object-cover object-top shadow-md transition-all duration-500 ease-out group-hover:h-[190px] group-focus-within:h-[190px]" />
        : <div className="mx-auto grid h-[262px] w-full max-w-[210px] place-items-center rounded-2xl bg-gradient-to-br from-indigo-100 to-violet-100 text-6xl font-bold text-indigo-600 transition-all duration-500 ease-out group-hover:h-[190px] group-focus-within:h-[190px]">{member.name.slice(0, 1).toUpperCase()}</div>}
    </div>
    <div className="flex flex-1 flex-col px-5 pb-5 pt-4 text-center">
      <h3 className="text-lg font-bold text-slate-900">{member.name}</h3>
      <div className={`mt-1 grid min-h-[68px] place-items-center transition-all duration-500 ease-out ${hoverText ? "group-hover:min-h-[140px] group-focus-within:min-h-[140px]" : ""}`}>
        <div className={`col-start-1 row-start-1 transition duration-300 ${hoverText ? "group-hover:-translate-y-1 group-hover:opacity-0 group-focus-within:opacity-0" : ""}`}>
          {member.role && <p className="text-[11px] font-bold uppercase tracking-[.14em] text-indigo-600">{member.role}</p>}
          {member.organization && <p className="mt-1.5 text-xs leading-5 text-slate-500">{member.organization}</p>}
        </div>
        {hoverText && <p className="col-start-1 row-start-1 translate-y-1 text-sm leading-6 text-slate-600 opacity-0 transition duration-300 group-hover:translate-y-0 group-hover:opacity-100 group-focus-within:opacity-100">{hoverText}</p>}
      </div>
      <div className="flex-1" />
      {links.length > 0 && <div className="mt-4 flex items-center justify-center gap-3 border-t border-slate-100 pt-4">
        {links.map((l) => <a key={l.label} href={l.href} target={l.href.startsWith("mailto:") ? undefined : "_blank"} rel="noopener noreferrer" aria-label={`${member.name} – ${l.label}`} title={l.label} className={`grid h-10 w-10 place-items-center rounded-full transition hover:scale-110 ${l.primary ? "bg-indigo-600 text-white shadow-lg shadow-indigo-600/30" : "bg-indigo-50 text-indigo-600 hover:bg-indigo-100"}`}>{l.icon}</a>)}
      </div>}
    </div>
  </article>;
}
