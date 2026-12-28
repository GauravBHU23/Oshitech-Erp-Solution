"use client";

import { useEffect, useState } from "react";
import { getStrePublicInfo, type StrePublicInfo } from "@/lib/strePublic";
import { formatDate, streExamDateText } from "@/lib/stre";

/** Exam dates read live from the exam settings, so a date changed in Exams & Fees shows here too. */
export default function StreLiveDates() {
  const [exam, setExam] = useState<StrePublicInfo["exam"] | undefined>(undefined);
  useEffect(() => { getStrePublicInfo().then((d) => setExam(d.exam)).catch(() => setExam(null)); }, []);
  if (exam === undefined) return <p className="text-slate-400">Loading dates…</p>;
  if (exam === null) return <p>Dates will be announced here when registration opens.</p>;
  return <>
    <p>Last day to register<br /><strong>{formatDate(exam.last_date)}</strong></p>
    <p>Exam date<br /><strong>{streExamDateText(formatDate(exam.exam_date), exam.exam_date_note)}</strong></p>
    {exam.exam_time && <p>Exam time<br /><strong>{exam.exam_time}</strong></p>}
  </>;
}
