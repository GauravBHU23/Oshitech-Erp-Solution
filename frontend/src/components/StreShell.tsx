"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import Icon from "@/components/Icon";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";
import StreNotices from "@/components/StreNotices";
import StreSupportBox from "@/components/StreSupportBox";

/** Common frame for public STRE pages, with optional notices and support. */
export default function StreShell({ children, support = true, notices = true, wide = false, candidatePortal = false }: { children: React.ReactNode; support?: boolean; notices?: boolean; wide?: boolean; candidatePortal?: boolean }) {
  const pathname = usePathname();
  const onHome = pathname === "/stre";
  const onStatus = pathname === "/stre/status";

  return (
    <>
      {!candidatePortal ? <SiteHeader /> : <header className="border-b border-slate-200 bg-white"><div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6"><Link href="/" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-900"><span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-50 text-indigo-700"><Icon name="award" size={16} /></span>STRE Candidate Exam Portal</Link><Link href="/stre" className="text-xs font-medium text-indigo-700 hover:text-indigo-800">Exam information and access</Link></div></header>}
      <main className="stre-page min-h-[calc(100dvh-4rem)] bg-[#f6f7fb] px-3 pb-24 pt-3 sm:min-h-[calc(100dvh-4.25rem)] sm:px-6 sm:py-10">
        <div className={`mx-auto ${wide ? "max-w-5xl" : "max-w-3xl"}`}>
          {!candidatePortal && <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <Link href={onHome ? "/" : "/stre"} className="btn-ghost !py-2.5"><Icon name="arrow" size={15} className="rotate-180" /><span className="ml-2">{onStatus ? "Back to STRE" : "Back"}</span></Link>
          </div>}
          {candidatePortal && pathname === "/stre/candidate/login" && <div className="mb-4">
            <Link href="/stre" className="btn-ghost !py-2.5"><Icon name="arrow" size={15} className="rotate-180" /><span className="ml-2">Back to STRE</span></Link>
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
