"use client";
import Link from "next/link";
import Icon from "@/components/Icon";
import { useAuth } from "@/lib/auth";

type Props = {
  icon: "lock" | "shield";
  title: string;
  message: string;
};

/** In-portal "stuck here" state (page not found / no access) with a real way back, used inside <Shell>. */
export default function PortalDeadEnd({ icon, title, message }: Props) {
  const { user } = useAuth();
  const home = user?.role === "parent" ? "/parent-dashboard" : "/dashboard";
  return (
    <section className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
      <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-amber-50 text-amber-600">
        <Icon name={icon} size={24} />
      </span>
      <h1 className="mt-4 text-lg font-semibold text-slate-900">{title}</h1>
      <p className="mt-2 text-sm leading-6 text-slate-500">{message}</p>
      <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
        <Link href={home} className="btn-primary !px-5 !py-2.5">Back to Dashboard</Link>
        <Link href="/support" className="btn-ghost !px-5 !py-2.5">Report a problem</Link>
      </div>
    </section>
  );
}
