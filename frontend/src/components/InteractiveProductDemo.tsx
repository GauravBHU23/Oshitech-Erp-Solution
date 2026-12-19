"use client";

import { useState } from "react";
import Icon from "@/components/Icon";

const tabs = [
  { id: "overview", label: "Overview", icon: "home" },
  { id: "academics", label: "Academics", icon: "book" },
  { id: "students", label: "Students", icon: "student" },
  { id: "exams", label: "Exams", icon: "exam" },
  { id: "results", label: "Results", icon: "chart" },
] as const;

const screens = {
  overview: {
    context: "School administration", title: "A connected school day",
    cards: [["Academic years", "Courses · subjects", "calendar"], ["People", "Teachers · students", "users"], ["Classrooms", "Classes · assignments", "classroom"], ["Examinations", "Schedules · results", "exam"]],
    workflow: ["Courses", "Classes", "Exam", "Results"],
  },
  academics: {
    context: "Academic setup", title: "Build the learning structure",
    cards: [["Academic years", "Session setup", "calendar"], ["Courses", "Programs · classes", "book"], ["Subjects", "Course subjects", "classroom"], ["Classrooms", "Room assignments", "school"]],
    workflow: ["Year", "Course", "Subject", "Class"],
  },
  students: {
    context: "Student services", title: "Student records in one place",
    cards: [["Profiles", "Student details", "student"], ["Enrolments", "Class placement", "users"], ["Attendance", "Daily records", "calendarCheck"], ["ID cards", "QR identity cards", "idcard"]],
    workflow: ["Profile", "Class", "Attendance", "ID card"],
  },
  exams: {
    context: "Examination workspace", title: "Plan and run examinations",
    cards: [["Exam plans", "Exam setup", "exam"], ["Schedules", "Dates · timings", "calendar"], ["Admit cards", "Student access", "ticket"], ["Marks entry", "Subject marks", "chart"]],
    workflow: ["Exam", "Schedule", "Admit card", "Marks"],
  },
  results: {
    context: "Results workspace", title: "Review before publishing",
    cards: [["Marks review", "Check entries", "chart"], ["Grades", "Result grading", "book"], ["Report cards", "Student reports", "idcard"], ["Publishing", "Release results", "exam"]],
    workflow: ["Marks", "Review", "Publish", "Reports"],
  },
} as const;

export default function InteractiveProductDemo() {
  const [selectedTab, setSelectedTab] = useState<(typeof tabs)[number]["id"]>("overview");
  const activeScreen = screens[selectedTab];
  const activeTab = tabs.find((tab) => tab.id === selectedTab)!;

  return <div className="relative mx-auto w-full max-w-[920px]">
    <div className="home-preview__glow absolute -inset-5 rounded-[34px] blur-2xl" />
    <div className="home-preview relative overflow-hidden rounded-[25px] border shadow-xl">
      <div className="home-preview__header flex items-center justify-between border-b px-4 py-3 sm:px-6 sm:py-4"><div className="flex items-center gap-2.5"><span className="grid h-9 w-9 place-items-center rounded-xl bg-indigo-500 text-base font-bold text-white">O</span><div><div className="home-preview__brand text-sm font-semibold">Oshitech ERP</div><div className="home-preview__muted text-xs">Sample workspace · no sign-in needed</div></div></div><span className="home-preview__badge rounded-full border px-3 py-1.5 text-[10px] font-semibold sm:text-xs">Interactive demo</span></div>
      <div className="grid min-h-[360px] grid-cols-[112px_1fr] sm:min-h-[410px] sm:grid-cols-[180px_1fr]">
        <div className="home-preview__sidebar border-r p-2.5 sm:p-4"><div className="home-preview__muted mb-3 px-2 text-[9px] font-semibold uppercase tracking-[.16em] sm:text-[10px]">Explore demo</div><div className="space-y-1" role="group" aria-label="Interactive product preview">{tabs.map((tab) => <button type="button" key={tab.id} aria-pressed={selectedTab === tab.id} onClick={() => setSelectedTab(tab.id)} className={`home-preview__nav-item mb-1 flex min-h-9 w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-[10px] font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500 sm:min-h-10 sm:px-3 sm:text-xs ${selectedTab === tab.id ? "is-active" : ""}`}><Icon name={tab.icon} size={14} /><span className="truncate">{tab.label}</span></button>)}</div></div>
        <div id="home-preview-panel" className="p-3.5 sm:p-6" aria-live="polite"><div className="flex items-start justify-between"><div><div className="home-preview__muted text-xs">{activeScreen.context}</div><div className="home-preview__heading mt-1 text-base font-semibold sm:text-xl">{activeScreen.title}</div></div><div className="h-7 w-7 shrink-0 rounded-full bg-gradient-to-br from-amber-200 to-orange-400 sm:h-9 sm:w-9" /></div>
          <div className="mt-4 grid grid-cols-2 gap-2.5 sm:mt-5 sm:gap-3.5">{activeScreen.cards.map(([title, detail, icon], i) => <div key={title} className="public-info-card [--card-start:306] home-preview__card rounded-xl border p-2.5 sm:p-4"><div className={`home-preview__icon home-preview__icon--${["indigo", "sky", "violet", "amber"][i]} mb-2.5 grid h-7 w-7 place-items-center rounded-lg sm:mb-3 sm:h-9 sm:w-9`}><Icon name={icon} size={15} /></div><div className="home-preview__card-title text-xs font-semibold sm:text-sm">{title}</div><div className="home-preview__muted mt-1 text-[10px] sm:text-xs">{detail}</div></div>)}</div>
          <div className="public-info-card [--card-start:160] home-preview__workflow mt-3 rounded-xl border p-2.5 sm:mt-4 sm:p-4"><div className="mb-2.5 flex items-center justify-between sm:mb-3"><span className="home-preview__workflow-title text-[10px] font-semibold sm:text-xs">{activeTab.label} workflow</span><span className="home-preview__muted text-[9px] sm:text-[10px]">SAMPLE</span></div><div className="flex items-center gap-1 sm:gap-2">{activeScreen.workflow.map((step, i) => <div key={step} className="flex min-w-0 flex-1 items-center gap-1 sm:gap-2"><div style={{ "--card-start": 215 + i * 94 } as React.CSSProperties} className="public-info-card home-preview__workflow-step min-w-0 flex-1 rounded-md px-1 py-2 text-center text-[8px] sm:px-2 sm:text-[10px]">{step}</div>{i < activeScreen.workflow.length - 1 && <Icon name="arrow" size={11} className="home-preview__arrow shrink-0" />}</div>)}</div></div>
        </div>
      </div>
    </div>
  </div>;
}
