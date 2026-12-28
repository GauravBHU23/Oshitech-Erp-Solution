"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";

interface CandidateMe {
  exam_mode: "online" | "offline";
  access_token: string;
}

export default function StreCandidateDashboardPage() {
  const router = useRouter();
  const [error, setError] = useState("");

  useEffect(() => {
    api<CandidateMe>("/stre/candidate/me/", { silent: true })
      .then((data) => {
        // This page is a routing step only — online candidates go straight into
        // the exam lobby (which shows its own "not ready yet" messaging when needed);
        // offline candidates have no exam lobby, so they go to the admit card instead.
        const target = data.exam_mode === "online"
          ? `/stre/exam#token=${encodeURIComponent(data.access_token)}&ack=1`
          : `/stre/admit-card#token=${encodeURIComponent(data.access_token)}`;
        router.replace(target);
      })
      .catch((err) => {
        if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
          router.replace("/stre/candidate/login");
          return;
        }
        setError(err instanceof ApiError ? err.message : "Could not load your exam information.");
      });
  }, [router]);

  if (error) return <StreShell notices={false} support={false} candidatePortal>
    <div className="mx-auto max-w-md rounded-2xl border border-red-200 bg-white p-6 text-center shadow-sm">
      <span className="mx-auto grid h-11 w-11 place-items-center rounded-full bg-red-50 text-red-600"><Icon name="close" size={20} /></span>
      <p className="mt-3 text-sm text-red-700">{error}</p>
      <Link href="/stre/candidate/login" className="btn-primary mt-4 inline-flex">Return to exam login</Link>
    </div>
  </StreShell>;

  return <StreShell notices={false} support={false} candidatePortal><p className="py-10 text-center text-sm text-slate-500"><Spinner className="mr-2" />Loading your exam information…</p></StreShell>;
}
