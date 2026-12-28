"use client";

import Link from "next/link";
import Image from "next/image";
import { useEffect, useState } from "react";
import VisitorCount from "@/components/VisitorCount";
import { InstallAppCard } from "@/components/PwaInstall";
import SocialIcons from "@/components/SocialIcons";

function useSiteUpdatedLabel() {
  // This is a Client Component, so this module runs independently on the server AND
  // in the browser, each inlining NEXT_PUBLIC_SITE_BUILD_DATE from its own separate
  // compile — those two compiles can disagree in dev mode, causing a hydration mismatch.
  // Rendering it only after mount means the server's render and the client's PRE-mount
  // render are both empty (identical), so there's nothing for React to mismatch on.
  const [label, setLabel] = useState("");
  useEffect(() => {
    const siteUpdatedAt = new Date(process.env.NEXT_PUBLIC_SITE_BUILD_DATE ?? Date.now());
    setLabel(new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "long", year: "numeric" }).format(siteUpdatedAt));
  }, []);
  return label;
}

// Same names as the top menu; only the essential links.
const FOOTER_COLUMNS: [string, [string, string][]][] = [
  ["Explore", [["About Us", "/about"], ["Education ERP", "/education-erp"], ["Modules", "/modules"], ["Custom ERP project", "/custom-erp"],["Notice Board", "/notices"], ["Web Team", "/web-team"], ["Contact us", "/contact"]]],
  ["Portal login", [["Student Portal", "/login/student"], ["Teacher Portal", "/login/teacher"], ["Parent Portal", "/login/parent"], ["School Admin Portal", "/login/school-admin"], ["All portals", "/login"]]],
  ["Register", [["Student Registration", "/register/student"], ["Teacher Application", "/register/teacher"], ["STRE Exam Registration", "/stre"], ["Check STRE Status", "/stre/status"], ["Verify STRE Certificate", "/stre/verify-certificate"]]],
];

export default function MarketingFooter() {
  const siteUpdatedLabel = useSiteUpdatedLabel();
  return <footer className="marketing-footer relative isolate overflow-hidden bg-[#f1f5f9] text-slate-800">
    <div className="absolute -right-32 -top-44 -z-10 h-[420px] w-[420px] rounded-full bg-indigo-500/10 blur-[100px]" />
    <div className="absolute -bottom-60 left-[12%] -z-10 h-[400px] w-[400px] rounded-full bg-cyan-400/10 blur-[100px]" />
    <div className="mx-auto max-w-7xl px-5 pb-4 pt-6 sm:px-8">
      <div className="marketing-footer__divider marketing-footer__compact grid gap-x-8 gap-y-6 border-b border-slate-200 pb-5 sm:grid-cols-2 lg:grid-cols-[1.3fr_1fr_1fr_1fr] lg:items-start">
        <div className="max-w-sm">
          <Link href="/" className="inline-flex items-center gap-3">
            <Image unoptimized src="/logo-oshitech-96.png" alt="Oshitech" width={40} height={40} className="h-10 w-10 shrink-0 rounded-xl object-cover shadow-sm" />
            <span><span className="block text-sm font-semibold tracking-wide text-slate-900">Oshitech</span><span className="mt-0.5 block text-[9px] uppercase tracking-[.2em] text-slate-500">Education ERP</span></span>
          </Link>
          <p className="mt-3 text-xs leading-5 text-slate-600">Education, technology and talent, in one place.</p>
          <SocialIcons className="mt-3" />
          <details className="mt-2 text-xs text-slate-600">
            <summary className="cursor-pointer rounded-lg py-1.5 font-semibold text-slate-700 hover:text-indigo-700">Get the app</summary>
            <div className="mt-2 max-w-xs"><InstallAppCard /></div>
          </details>
        </div>
        {FOOTER_COLUMNS.map(([heading, links]) => (
          <div key={heading}>
            <h2 className="text-xs font-semibold uppercase tracking-[.12em] text-slate-900">{heading}</h2>
            <ul className="mt-3 space-y-2">
              {links.map(([label, href]) => <li key={href}><Link href={href} className="text-xs text-slate-600 transition hover:text-indigo-700">{label}</Link></li>)}
            </ul>
          </div>
        ))}
      </div>
      <div className="flex flex-col gap-2 pt-3 text-xs text-slate-600 md:flex-row md:items-center md:justify-between md:gap-6">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1"><span>© {new Date().getFullYear()} Oshitech Education ERP</span><span aria-hidden="true">·</span><Link href="/terms" className="transition hover:text-indigo-700">Terms</Link><span aria-hidden="true">·</span><Link href="/privacy" className="transition hover:text-indigo-700">Privacy</Link><span aria-hidden="true">·</span><Link href="/support" className="transition hover:text-indigo-700">Report a problem</Link>{siteUpdatedLabel && <><span aria-hidden="true">·</span><span>Updated {siteUpdatedLabel}</span></>}</p>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1"><VisitorCount compact /><span aria-hidden="true">·</span><Link href="/web-team" className="footer-credit underline decoration-indigo-300 underline-offset-2 hover:text-indigo-600 hover:decoration-indigo-500">Designed &amp; Maintained by <span className="font-semibold text-slate-800">Oshitech Team</span></Link></p>
      </div>
    </div>
  </footer>;
}
