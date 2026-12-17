"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import { SchoolFeePaymentButton, SchoolFeePaymentReturn } from "@/components/SchoolFeePayment";

type Child = {
  id: string;
  name: string;
  roll_no: string;
  admission_no: string;
  class_level: string;
  classroom: string;
  school_name: string;
  profile: {
    photo_url: string | null;
    date_of_birth: string | null;
    gender: string;
    blood_group: string;
    father_name: string;
    mother_name: string;
    guardian_phone: string;
    student_phone: string;
    course: string;
    academic_year: string;
    section: string;
  };
  attendance: { period_days: number; total: number; present: number; percentage: number | null };
  attendance_history: { date: string; status: string; status_code: string }[];
  results: { exam: string; subject: string; marks: string | null; absent: boolean; max_marks: number | null; remarks: string }[];
  timetable: { day: string; period: number; start_time: string; end_time: string; subject: string; teacher: string; room: string }[];
  homework: { title: string; description: string; subject: string; assigned_on: string; due_date: string }[];
  leave_requests: { from_date: string; to_date: string; status: string; status_code: string; reason: string; review_note: string }[];
  fees: {
    online_payment_enabled: boolean;
    total: string;
    paid: string;
    balance: string;
    overdue_invoices: number;
    invoices: {
      id: string;
      invoice_no: string;
      title: string;
      amount: string;
      paid: string;
      balance: string;
      due_date: string;
      status: string;
      payments: { id: string; receipt_no: string; paid_on: string; amount: string; mode: string; adjustment_total: string }[];
    }[];
  };
  exam_schedule: { exam: string; date: string; start_time: string; end_time: string; subject: string; venue: string }[];
  admit_cards: { exam: string; exam_start_date: string; exam_end_date: string; issued_at: string }[];
  notices: { title: string; body: string; category: string; publish_on: string; event_date: string | null }[];
};

function dateLabel(value: string | null | undefined) {
  if (!value) return "—";
  const date = new Date(`${value.slice(0, 10)}T00:00:00`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

function money(value: string | number | null | undefined) {
  const amount = Number(value ?? 0);
  return `₹${Number.isFinite(amount) ? amount.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : "0"}`;
}

function Section({ title, icon, children }: { title: string; icon: string; children: ReactNode }) {
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900"><Icon name={icon} size={17} className="text-indigo-600" />{title}</h3>
    {children}
  </section>;
}

function Empty({ children = "Nothing to show yet." }: { children?: string }) {
  return <p className="mt-3 text-sm text-slate-500">{children}</p>;
}

export default function ParentDashboard() {
  const { user } = useAuth();
  const [children, setChildren] = useState<Child[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [checkoutId, setCheckoutId] = useState("");

  const refreshFamily = useCallback(() => {
    if (user?.role !== "parent") return;
    setError("");
    api<{ children: Child[] }>("/parent-portal/")
      .then((data) => setChildren(data.children))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load the family portal."))
      .finally(() => setLoading(false));
  }, [user?.role]);

  useEffect(refreshFamily, [refreshFamily]);
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("fee_checkout");
    if (id && /^[0-9a-f-]{36}$/i.test(id)) setCheckoutId(id);
  }, []);

  if (user?.role !== "parent") return <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">This page is for parent accounts.</div>;

  return <div className="mx-auto max-w-7xl space-y-7">
    <header className="rounded-3xl bg-gradient-to-r from-indigo-950 via-indigo-900 to-violet-800 p-6 text-white shadow-lg sm:p-8">
      <div className="flex items-center gap-3"><span className="grid h-12 w-12 place-items-center rounded-2xl bg-white/10"><Icon name="users" size={23} /></span><div><p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-200">Parent Login Portal</p><h1 className="mt-1 text-2xl font-semibold">Family Overview</h1></div></div>
      <p className="mt-4 max-w-3xl text-sm leading-6 text-indigo-100">View school, profile, attendance, timetable, homework, fees, exam information, published results and notices for children linked to your account.</p>
    </header>
    {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}
    {checkoutId && <SchoolFeePaymentReturn checkoutId={checkoutId} refresh={refreshFamily} />}
    {loading ? <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">Loading your family information…</div>
      : !children.length && !error ? <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center"><Icon name="users" size={26} className="mx-auto text-slate-400" /><h2 className="mt-3 font-semibold text-slate-900">No student linked yet</h2><p className="mt-2 text-sm text-slate-500">Ask your school admin to connect your account to your child.</p></div>
        : <div className="space-y-7">{children.map((child) => <article key={child.id} className="space-y-5 rounded-3xl border border-slate-200 bg-slate-50/60 p-4 sm:p-6">
          <header className="flex flex-wrap items-center gap-4 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
            {child.profile.photo_url ? <img src={child.profile.photo_url} alt={`${child.name} profile`} className="h-16 w-16 rounded-2xl border border-slate-200 object-cover" /> : <span className="grid h-16 w-16 place-items-center rounded-2xl bg-indigo-50 text-indigo-600"><Icon name="student" size={26} /></span>}
            <div className="min-w-0 flex-1"><p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">{child.school_name}</p><h2 className="mt-1 text-xl font-semibold text-slate-900">{child.name}</h2><p className="mt-1 text-sm text-slate-500">{child.classroom || (child.class_level ? `Class ${child.class_level}` : "Class not assigned")}{child.roll_no ? ` · Roll no. ${child.roll_no}` : ""}{child.admission_no ? ` · Admission no. ${child.admission_no}` : ""}</p></div>
            <span className="rounded-full bg-indigo-100 px-3 py-1.5 text-xs font-semibold text-indigo-700">Linked student</span>
          </header>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-4"><p className="text-xs font-medium text-slate-500">Attendance · last {child.attendance.period_days} days</p><p className="mt-2 text-3xl font-semibold text-slate-900">{child.attendance.percentage === null ? "—" : `${child.attendance.percentage}%`}</p><p className="mt-1 text-xs text-slate-500">{child.attendance.present} present/late out of {child.attendance.total} marked days</p></div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4"><p className="text-xs font-medium text-slate-500">Fees paid</p><p className="mt-2 text-2xl font-semibold text-emerald-700">{money(child.fees.paid)}</p><p className="mt-1 text-xs text-slate-500">Across listed invoices</p></div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4"><p className="text-xs font-medium text-slate-500">Fee balance</p><p className="mt-2 text-2xl font-semibold text-slate-900">{money(child.fees.balance)}</p><p className="mt-1 text-xs text-slate-500">{child.fees.overdue_invoices} overdue invoice(s)</p></div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4"><p className="text-xs font-medium text-slate-500">Class & academic year</p><p className="mt-2 text-base font-semibold text-slate-900">{child.profile.course || child.classroom || "Class not assigned"}</p><p className="mt-1 text-xs text-slate-500">{child.profile.academic_year || "Academic year not assigned"}{child.profile.section ? ` · Section ${child.profile.section}` : ""}</p></div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Section title="Student profile" icon="student">
              <dl className="mt-3 grid grid-cols-2 gap-x-4">{[["Date of birth", dateLabel(child.profile.date_of_birth)], ["Gender", child.profile.gender || "—"], ["Blood group", child.profile.blood_group || "—"], ["Father / guardian", child.profile.father_name || "—"], ["Mother", child.profile.mother_name || "—"], ["Guardian phone", child.profile.guardian_phone || "—"], ["Student phone", child.profile.student_phone || "—"], ["Course", child.profile.course || "—"]].map(([label, value]) => <div key={label} className="border-b border-slate-100 py-2"><dt className="text-[10px] font-medium uppercase tracking-wide text-slate-500">{label}</dt><dd className="mt-1 break-words text-sm font-medium text-slate-800">{value}</dd></div>)}</dl>
            </Section>
            <Section title="Recent attendance" icon="calendarCheck">
              {child.attendance_history.length ? <div className="mt-3 divide-y divide-slate-100">{child.attendance_history.slice(0, 14).map((item, index) => <div key={`${item.date}-${index}`} className="flex items-center justify-between gap-3 py-2"><span className="text-sm text-slate-700">{dateLabel(item.date)}</span><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.status_code === "present" || item.status_code === "late" ? "bg-emerald-50 text-emerald-700" : item.status_code === "leave" ? "bg-amber-50 text-amber-700" : "bg-rose-50 text-rose-700"}`}>{item.status}</span></div>)}</div> : <Empty>No attendance has been marked yet.</Empty>}
            </Section>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Section title="Weekly timetable" icon="calendar">
              {child.timetable.length ? <div className="mt-3 divide-y divide-slate-100">{child.timetable.map((item, index) => <div key={`${item.day}-${item.period}-${index}`} className="grid grid-cols-[75px_1fr_auto] items-center gap-3 py-2"><span className="text-xs font-semibold text-indigo-700">{item.day}</span><span className="min-w-0"><span className="block text-sm font-medium text-slate-800">{item.subject}</span><span className="block text-xs text-slate-500">{item.teacher || "Teacher not assigned"}{item.room ? ` · Room ${item.room}` : ""}</span></span><span className="text-right text-[11px] text-slate-500">{item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)}<br />Period {item.period}</span></div>)}</div> : <Empty>No timetable is available yet.</Empty>}
            </Section>
            <Section title="Homework & assignments" icon="book">
              {child.homework.length ? <div className="mt-3 space-y-3">{child.homework.map((item, index) => <article key={`${item.title}-${index}`} className="rounded-xl bg-slate-50 p-3"><div className="flex flex-wrap items-start justify-between gap-2"><div><h4 className="text-sm font-semibold text-slate-900">{item.title}</h4><p className="mt-1 text-xs text-indigo-700">{item.subject}</p></div><span className="text-xs text-slate-500">Due {dateLabel(item.due_date)}</span></div>{item.description && <p className="mt-2 whitespace-pre-wrap text-sm leading-5 text-slate-600">{item.description}</p>}</article>)}</div> : <Empty>No current homework is listed.</Empty>}
            </Section>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Section title="Fees & payment history" icon="ticket">
              {child.fees.invoices.length ? <div className="mt-3 space-y-3">{child.fees.invoices.map((invoice) => (
                <article key={invoice.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div><h4 className="text-sm font-semibold text-slate-900">{invoice.title}</h4><p className="mt-1 text-[11px] text-slate-500">{invoice.invoice_no} · Due {dateLabel(invoice.due_date)}</p></div>
                    <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${invoice.status === "paid" ? "bg-emerald-50 text-emerald-700" : invoice.status === "overdue" ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-800"}`}>{invoice.status}</span>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600"><span>Total <b className="text-slate-900">{money(invoice.amount)}</b></span><span>Paid <b className="text-emerald-700">{money(invoice.paid)}</b></span><span>Balance <b className="text-slate-900">{money(invoice.balance)}</b></span></div>
                  {child.fees.online_payment_enabled && Number(invoice.balance) >= 1 && <SchoolFeePaymentButton invoiceId={invoice.id} amount={invoice.balance} refresh={refreshFamily} />}
                  {invoice.payments.length > 0 && <div className="mt-3 border-t border-slate-200 pt-2">{invoice.payments.map((payment) => (
                    <p key={payment.id} className="py-1 text-xs text-slate-500"><Link href={`/fees/receipt/${payment.id}`} className="font-semibold text-indigo-700 underline">Receipt {payment.receipt_no}</Link> · {dateLabel(payment.paid_on)} · {payment.mode} · {money(payment.amount)}{Number(payment.adjustment_total) > 0 && ` · ${money(payment.adjustment_total)} adjusted`}</p>
                  ))}</div>}
                </article>
              ))}</div> : <Empty>No fee invoices are listed.</Empty>}
            </Section>
            <Section title="Leave applications" icon="calendarCheck">
              {child.leave_requests.length ? <div className="mt-3 divide-y divide-slate-100">{child.leave_requests.map((item, index) => <div key={`${item.from_date}-${index}`} className="py-3"><div className="flex flex-wrap items-center justify-between gap-2"><span className="text-sm font-medium text-slate-800">{dateLabel(item.from_date)} – {dateLabel(item.to_date)}</span><span className="rounded-full bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700">{item.status}</span></div><p className="mt-1 text-xs leading-5 text-slate-600">{item.reason}</p>{item.review_note && <p className="mt-1 text-xs leading-5 text-slate-500">School note: {item.review_note}</p>}</div>)}</div> : <Empty>No leave applications are listed.</Empty>}
            </Section>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Section title="Exam schedule & admit cards" icon="exam">
              {child.exam_schedule.length || child.admit_cards.length ? <div className="mt-3 space-y-3">{child.admit_cards.map((card, index) => <div key={`card-${card.exam}-${index}`} className="rounded-xl border border-emerald-100 bg-emerald-50 p-3"><p className="text-sm font-semibold text-emerald-900">Admit card issued · {card.exam}</p><p className="mt-1 text-xs text-emerald-800">Exam dates: {dateLabel(card.exam_start_date)} – {dateLabel(card.exam_end_date)}</p></div>)}{child.exam_schedule.map((item, index) => <div key={`${item.exam}-${item.subject}-${index}`} className="rounded-xl bg-slate-50 p-3"><div className="flex flex-wrap justify-between gap-2"><span className="text-sm font-semibold text-slate-900">{item.exam} · {item.subject}</span><span className="text-xs text-slate-500">{dateLabel(item.date)}</span></div><p className="mt-1 text-xs text-slate-600">{item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)}{item.venue ? ` · ${item.venue}` : ""}</p></div>)}</div> : <Empty>No upcoming exam schedule or admit card is available.</Empty>}
            </Section>
            <Section title="Published results" icon="chart">
              {child.results.length ? <div className="mt-3 divide-y divide-slate-100">{child.results.map((result, index) => <div key={`${result.exam}-${result.subject}-${index}`} className="flex flex-wrap items-center justify-between gap-2 py-3"><div><p className="text-sm font-semibold text-slate-800">{result.exam}</p><p className="text-xs text-slate-500">{result.subject}{result.remarks ? ` · ${result.remarks}` : ""}</p></div><span className="text-sm font-semibold text-slate-900">{result.absent ? "Absent" : `${result.marks ?? "—"}${result.max_marks ? ` / ${result.max_marks}` : ""}`}</span></div>)}</div> : <Empty>No published results yet.</Empty>}
            </Section>
          </div>

          <Section title="School notices" icon="megaphone">
            {child.notices.length ? <div className="mt-3 grid gap-3 md:grid-cols-2">{child.notices.map((notice, index) => <article key={`${notice.title}-${index}`} className="rounded-xl bg-slate-50 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><h4 className="text-sm font-semibold text-slate-900">{notice.title}</h4><span className="text-[11px] text-slate-500">{notice.category}</span></div><p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-600">{notice.body}</p><p className="mt-2 text-xs text-slate-500">Published {dateLabel(notice.publish_on)}{notice.event_date ? ` · Event ${dateLabel(notice.event_date)}` : ""}</p></article>)}</div> : <Empty>No current notices.</Empty>}
          </Section>
        </article>)}</div>}
  </div>;
}
