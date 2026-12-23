"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import Icon from "@/components/Icon";
import { useStreVisibility } from "@/lib/streVisibility";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";
import StreNotices from "@/components/StreNotices";
import StreSupportBox from "@/components/StreSupportBox";

/** Common frame for public STRE pages, with optional notices and support. */
export default function StreShell({ children, support = true, notices = true, wide = false, candidatePortal = false }: { children: React.ReactNode; support?: boolean; notices?: boolean; wide?: boolean; candidatePortal?: boolean }) {
  const pathname = usePathname();
  const { candidatePortal: candidatePortalOn } = useStreVisibility();
  const onHome = pathname === "/stre";
  const onStatus = pathname === "/stre/status";
  const onCandidatePortal = pathname.startsWith("/stre/candidate") || pathname.startsWith("/stre/exam");

  return (
    <>
      {!candidatePortal ? <SiteHeader /> : <header className="border-b border-slate-200 bg-white"><div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6"><Link href="/" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-900"><span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-50 text-indigo-700"><Icon name="award" size={16} /></span>STRE Candidate Exam Portal</Link><Link href="/stre" className="text-xs font-medium text-indigo-700 hover:text-indigo-800">Exam information and access</Link></div></header>}
      <main className="stre-page min-h-[calc(100dvh-4rem)] bg-[#f6f7fb] px-3 pb-24 pt-3 sm:min-h-[calc(100dvh-4.25rem)] sm:px-6 sm:py-10">
        <div className={`mx-auto ${wide ? "max-w-5xl" : "max-w-3xl"}`}>
          {!candidatePortal && <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <Link href={onHome ? "/" : "/stre"} className="btn-ghost !py-2.5"><Icon name="arrow" size={15} className="rotate-180" /><span className="ml-2">{onStatus ? "Back to STRE" : "Back"}</span></Link>
            <div className="flex flex-wrap items-center gap-2">
              {onHome && candidatePortalOn && <Link href="/stre/candidate/login" className="btn-ghost !py-2.5"><Icon name="lock" size={15} /><span className="ml-2">Candidate login</span></Link>}
              {!onHome && !onStatus && !onCandidatePortal && (
                <Link href="/stre/status" className="btn-primary !py-2.5"><Icon name="ticket" size={15} /><span className="ml-2">Check status</span></Link>
              )}
            </div>
          </div>}
          {notices && <StreNotices />}
          {children}
          {support && <div className="mt-5"><StreSupportBox /></div>}
        </div>
      </main>
      {!candidatePortal && <MarketingFooter />}
    </>
  );
}
