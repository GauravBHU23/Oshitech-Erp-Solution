"use client";
import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";
import { isStreLinkVisible, useStreVisibility } from "@/lib/streVisibility";
import { useEffect, useRef, useState, type MouseEvent as ReactMouseEvent, type PointerEvent as ReactPointerEvent } from "react";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import ThemeToggle from "@/components/ThemeToggle";
import LanguageToggle from "@/components/LanguageToggle";

/** <details> ko bahar click / Escape par band kare; dusra khule to ise band kare. */
function useDismissibleDetails() {
  const refs = useRef<(HTMLDetailsElement | null)[]>([]);
  // Stable callback-ref identities (useRef, not re-created each render) so React
  // doesn't detach/reattach on every re-render and lose a toggle listener.
  const setters = useRef<((el: HTMLDetailsElement | null) => void)[]>([]);

  const closeOthers = (opened: HTMLDetailsElement) => {
    for (const el of refs.current) if (el && el !== opened && el.open) el.removeAttribute("open");
  };
  const onToggle = (event: Event) => {
    const el = event.currentTarget as HTMLDetailsElement;
    if (el.open) closeOthers(el);
  };

  const set = (index: number) => {
    setters.current[index] ??= (el) => {
      refs.current[index]?.removeEventListener("toggle", onToggle);
      refs.current[index] = el;
      el?.addEventListener("toggle", onToggle);
    };
    return setters.current[index];
  };

  useEffect(() => {
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (refs.current.some((el) => el?.contains(target))) return;
      for (const el of refs.current) {
        if (el?.open) el.removeAttribute("open");
      }
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      for (const el of refs.current) if (el?.open) el.removeAttribute("open");
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  return set;
}

const productMenu = [
  { title: "Modules", text: "Academics, exams, attendance & more", href: "/modules", icon: "layers", tone: "bg-sky-50 text-sky-700" },
  { title: "Demo", text: "See the platform in action", href: "/demo", icon: "eye", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Education ERP", text: "What Oshitech provides", href: "/education-erp", icon: "school", tone: "bg-indigo-50 text-indigo-700" },
  { title: "Custom ERP", text: "Get an ERP built for your work", href: "/custom-erp", icon: "settings", tone: "bg-amber-50 text-amber-700" },
];

const teacherMenu = [
  { title: "New Registration", text: "Join your school as a teacher", href: "/register/teacher", icon: "teacher", tone: "bg-sky-50 text-sky-700" },
  { title: "Teacher Login", text: "Sign in to the teacher portal", href: "/login/teacher", icon: "key", tone: "bg-emerald-50 text-emerald-700" },
  { title: "About", text: "Meet our registered teachers", href: "/teachers", icon: "book", tone: "bg-indigo-50 text-indigo-700" },
];

const studentMenu = [
  { title: "New Registration", text: "Find your school by name and apply", href: "/register/student", icon: "student", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Student Login", text: "Sign in to the student portal", href: "/login/student", icon: "key", tone: "bg-sky-50 text-sky-700" },
  { title: "About", text: "What students get on Oshitech", href: "/students", icon: "book", tone: "bg-indigo-50 text-indigo-700" },
];

const streMenu = [
  { title: "STRE Exam Registration", text: "Student Talent Recognition Exam", href: "/stre", icon: "award", tone: "bg-violet-50 text-violet-700" },
  { title: "About STRE", text: "What it is & how it works", href: "/stre/about", icon: "book", tone: "bg-indigo-50 text-indigo-700" },
  { title: "Check Status", text: "Registration status", href: "/stre/status", icon: "ticket", tone: "bg-rose-50 text-rose-700" },
  { title: "Admit Card", text: "Download your admit card", href: "/stre/admit-card", icon: "idcard", tone: "bg-amber-50 text-amber-700" },
  { title: "Result", text: "Check your exam result", href: "/stre/result", icon: "chart", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Verify Certificate", text: "Check a certificate by its number", href: "/stre/verify-certificate", icon: "shield", tone: "bg-teal-50 text-teal-700" },
  { title: "STRE Candidate Portal", text: "Sign in to take the online exam", href: "/stre/candidate/login", icon: "lock", tone: "bg-sky-50 text-sky-700" },
];

const loginPortals = [
  { title: "School Admin Portal", href: "/login/school-admin", icon: "settings", tone: "bg-indigo-50 text-indigo-700" },
  { title: "Teacher Portal", href: "/login/teacher", icon: "teacher", tone: "bg-sky-50 text-sky-700" },
  { title: "Student Portal", href: "/login/student", icon: "student", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Parent Portal", href: "/login/parent", icon: "users", tone: "bg-rose-50 text-rose-700" },
  { title: "Exam Controller Portal", href: "/login/exam-controller", icon: "ticket", tone: "bg-amber-50 text-amber-700" },
  { title: "STRE Exam Portal", href: "/login/stre-admin", icon: "award", tone: "bg-rose-50 text-rose-700" },
  { title: "Super Admin Portal", href: "/login/super-admin", icon: "shield", tone: "bg-violet-50 text-violet-700" },
];

export default function SiteHeader() {
  const { user } = useAuth();
  const streVisibility = useStreVisibility();
  const visibleStreMenu = streMenu.filter((item) => isStreLinkVisible(item.href, streVisibility));
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const setDetailsRef = useDismissibleDetails();
  const lastPointerType = useRef("");
  const openedByHover = useRef(false);
  const supportsHover = () => window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const onDropdownPointerEnter = (event: ReactPointerEvent<HTMLDetailsElement>) => {
    if (hydrated && event.pointerType !== "touch" && supportsHover()) {
      openedByHover.current = true;
      event.currentTarget.open = true;
    }
  };
  const onDropdownPointerLeave = (event: ReactPointerEvent<HTMLDetailsElement>) => {
    if (hydrated && event.pointerType !== "touch" && supportsHover()) {
      openedByHover.current = false;
      event.currentTarget.open = false;
    }
  };
  const onDropdownPointerDown = (event: ReactPointerEvent<HTMLDetailsElement>) => {
    lastPointerType.current = event.pointerType;
  };
  const onDropdownClick = (event: ReactMouseEvent<HTMLElement>) => {
    const menu = event.currentTarget.parentElement;
    if (hydrated && openedByHover.current && event.detail > 0 && lastPointerType.current !== "touch" && supportsHover() && menu?.hasAttribute("open")) event.preventDefault();
  };

  useEffect(() => setHydrated(true), []);
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => { document.body.style.overflow = ""; window.removeEventListener("keydown", onKey); };
  }, [open]);

  return (
    <header className="site-header sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 shadow-sm shadow-slate-900/[0.02] backdrop-blur-xl">
      <div className="mx-auto grid h-16 max-w-7xl grid-cols-[auto_1fr_auto] items-center gap-2 px-4 sm:h-[68px] sm:px-8">
        <Link href="/" className="flex min-w-0 shrink-0 items-center gap-2.5">
          <Image unoptimized src="/logo-oshitech-96.png" alt="Oshitech" width={40} height={40} className="h-10 w-10 shrink-0 rounded-xl object-cover shadow-md shadow-indigo-200" priority />
          <span><span className="block text-[15px] font-bold tracking-tight text-slate-900">Oshitech</span><span className="-mt-0.5 block text-[9px] font-medium uppercase tracking-[.18em] text-slate-400">Education ERP</span></span>
        </Link>
        <nav aria-label="Main navigation" className="hidden items-center justify-center lg:flex">
          <Link href="/" className={`shrink-0 rounded-lg px-3.5 py-2 text-center text-[13px] font-medium transition hover:bg-indigo-50 hover:text-indigo-700 ${pathname === "/" ? "bg-indigo-50 text-indigo-700" : "text-slate-600"}`}>Home</Link>
          <Link href="/about" className={`shrink-0 rounded-lg px-3.5 py-2 text-center text-[13px] font-medium transition hover:bg-indigo-50 hover:text-indigo-700 ${pathname === "/about" ? "bg-indigo-50 text-indigo-700" : "text-slate-600"}`}>About Us</Link>
          {([
            [0, "Product", productMenu],
            [1, "Teacher", teacherMenu],
            [2, "Student", studentMenu],
            [3, "STRE Exam", visibleStreMenu],
          ] as const).map(([refIndex, label, menu]) => (
            <details key={label} ref={setDetailsRef(refIndex)} className="group relative shrink-0" onPointerEnter={onDropdownPointerEnter} onPointerLeave={onDropdownPointerLeave} onPointerDown={onDropdownPointerDown}>
              <summary onClick={onDropdownClick} className="flex cursor-pointer list-none items-center justify-center gap-1 rounded-lg px-3.5 py-2 text-[13px] font-medium text-slate-600 transition hover:bg-indigo-50 hover:text-indigo-700 [&::-webkit-details-marker]:hidden">{label}<Icon name="chevronDown" className="transition-transform group-open:rotate-180" size={14} /></summary>
              <div className="site-header__menu absolute left-0 top-full z-50 w-72 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl shadow-slate-900/15">
                {menu.map((item) => <Link key={item.href + item.title} href={item.href} className="flex items-center gap-3 rounded-xl px-3 py-2.5 transition hover:bg-slate-50"><span className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg ${item.tone}`}><Icon name={item.icon} size={16} /></span><span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-slate-800">{item.title}</span>{item.text && <span className="block text-[11px] text-slate-500">{item.text}</span>}</span></Link>)}
              </div>
            </details>
          ))}
          <Link href="/notices" aria-current={pathname === "/notices" ? "page" : undefined} className={`shrink-0 rounded-lg px-3.5 py-2 text-center text-[13px] font-medium transition hover:bg-indigo-50 hover:text-indigo-700 ${pathname === "/notices" ? "bg-indigo-50 text-indigo-700" : "text-slate-600"}`}>Notice Board</Link>
          <Link href="/contact" className={`shrink-0 rounded-lg px-3.5 py-2 text-center text-[13px] font-medium transition hover:bg-indigo-50 hover:text-indigo-700 ${pathname === "/contact" ? "bg-indigo-50 text-indigo-700" : "text-slate-600"}`}>Contact us</Link>
        </nav>
        <div className="flex shrink-0 items-center justify-self-end gap-2">
          <LanguageToggle />{pathname === "/" && <ThemeToggle />}
          {user ? (
            <Link className="hidden min-h-10 items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 sm:inline-flex" href="/dashboard">Open dashboard<Icon name="external" size={15} /></Link>
          ) : (
            <details ref={setDetailsRef(4)} className="group relative hidden shrink-0 sm:block" onPointerEnter={onDropdownPointerEnter} onPointerLeave={onDropdownPointerLeave} onPointerDown={onDropdownPointerDown}>
              <summary onClick={onDropdownClick} className="flex min-h-10 cursor-pointer list-none items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 [&::-webkit-details-marker]:hidden"><Icon name="key" size={15} />Portal login<span className="ml-0.5 grid h-5 w-5 place-items-center rounded-full bg-white/15"><Icon name="chevronDown" className="transition-transform group-open:rotate-180" size={13} /></span></summary>
              <div className="site-header__menu absolute right-0 top-full z-50 w-64 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl shadow-slate-900/15">
                {loginPortals.map((portal) => <Link key={portal.href} href={portal.href} className="flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 hover:text-indigo-700"><span className={`grid h-8 w-8 place-items-center rounded-lg ${portal.tone}`}><Icon name={portal.icon} size={16} /></span><span className="flex-1">{portal.title}</span></Link>)}
              </div>
            </details>
          )}
          <button
            type="button"
            className="grid h-10 w-10 place-items-center rounded-xl border border-slate-200 bg-white text-slate-700 lg:hidden"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="site-mobile-menu"
            onClick={() => setOpen((value) => !value)}
          >
            <Icon name={open ? "close" : "menu"} />
          </button>
        </div>
      </div>

      {open && (
        <div id="site-mobile-menu" className="site-mobile-menu max-h-[calc(100dvh-4rem)] overflow-y-auto border-t border-slate-100 bg-white px-4 pb-6 pt-3 lg:hidden">
          <nav aria-label="Mobile navigation" className="grid grid-cols-2 gap-2">
            <Link href="/" onClick={() => setOpen(false)} className={`flex min-h-11 items-center rounded-xl border px-3 text-sm font-medium ${pathname === "/" ? "border-indigo-200 bg-indigo-100 text-indigo-800" : "border-slate-100 bg-slate-50 text-slate-700"}`}>Home</Link>
            <Link href="/about" onClick={() => setOpen(false)} className={`flex min-h-11 items-center rounded-xl border px-3 text-sm font-medium ${pathname === "/about" ? "border-indigo-200 bg-indigo-100 text-indigo-800" : "border-slate-100 bg-slate-50 text-slate-700"}`}>About Us</Link>
            <Link href="/demo" onClick={() => setOpen(false)} className={`flex min-h-11 items-center rounded-xl border px-3 text-sm font-semibold ${pathname === "/demo" ? "border-indigo-200 bg-indigo-100 text-indigo-800" : "border-indigo-100 bg-indigo-50 text-indigo-700"}`}>Interactive demo</Link>
            <Link href="/contact" onClick={() => setOpen(false)} className="flex min-h-11 items-center gap-2 rounded-xl border border-indigo-100 bg-indigo-50 px-3 text-sm font-semibold text-indigo-700"><Icon name="ticket" size={16} />Contact us</Link>
            <Link href="/notices" aria-current={pathname === "/notices" ? "page" : undefined} onClick={() => setOpen(false)} className={`col-span-2 flex min-h-11 items-center rounded-xl border px-3 text-sm font-medium ${pathname === "/notices" ? "border-indigo-200 bg-indigo-100 text-indigo-800" : "border-slate-100 bg-slate-50 text-slate-700"}`}>Notice Board</Link>
          </nav>
          {([
            [5, "Product", productMenu, "layers", "bg-indigo-50 text-indigo-600"],
            [6, "Teacher", teacherMenu, "teacher", "bg-emerald-50 text-emerald-600"],
            [7, "Student", studentMenu, "student", "bg-sky-50 text-sky-600"],
            [8, "STRE Exam", visibleStreMenu, "award", "bg-amber-50 text-amber-600"],
          ] as const).map(([refIndex, label, menu, icon, tone]) => (
            <details key={label} ref={setDetailsRef(refIndex)} className="mobile-menu-section group mt-2.5 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm open:border-indigo-200 open:shadow-md">
              <summary className="flex min-h-[54px] cursor-pointer list-none items-center gap-3 px-3 py-2 [&::-webkit-details-marker]:hidden"><span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${tone}`}><Icon name={icon} size={17} /></span><span className="flex-1 text-[15px] font-semibold text-slate-800">{label}</span><span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-500">{menu.length}</span><span className="grid h-7 w-7 place-items-center rounded-full bg-slate-100 text-slate-600 transition group-open:rotate-180 group-open:bg-indigo-600 group-open:text-white"><Icon name="chevronDown" size={15} /></span></summary>
              <div className="grid gap-1 border-t border-slate-100 bg-slate-50/60 p-2 sm:grid-cols-2">
                {menu.map((item) => (
                  <Link key={item.href + item.title} href={item.href} onClick={() => setOpen(false)} className="flex min-h-11 items-center gap-3 rounded-xl px-2 py-1.5 text-sm font-medium text-slate-700 hover:bg-white"><span className={`grid h-8 w-8 shrink-0 place-items-center rounded-lg ${item.tone}`}><Icon name={item.icon} size={16} /></span><span className="flex-1"><span className="block">{item.title}</span>{item.text && <span className="block text-[11px] font-normal text-slate-500">{item.text}</span>}</span></Link>
                ))}
              </div>
            </details>
          ))}
          {user ? (
            <>
              <p className="mb-2 mt-5 text-[10px] font-semibold uppercase tracking-[.16em] text-slate-400">Your workspace</p>
              <Link href="/dashboard" className="flex min-h-11 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 text-sm font-semibold text-white">Open dashboard<Icon name="external" size={15} /></Link>
            </>
          ) : (
            <details ref={setDetailsRef(9)} className="mobile-menu-section group mt-4 overflow-hidden rounded-2xl border border-indigo-200 bg-white shadow-sm open:shadow-md">
              <summary className="flex min-h-[54px] cursor-pointer list-none items-center gap-3 bg-indigo-600 px-3 py-2 text-white [&::-webkit-details-marker]:hidden"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white/15"><Icon name="key" size={17} /></span><span className="flex-1 text-[15px] font-semibold">Portal login</span><span className="grid h-7 w-7 place-items-center rounded-full bg-white/20 transition group-open:rotate-180"><Icon name="chevronDown" size={15} /></span></summary>
              <div className="grid gap-1 bg-slate-50/60 p-2">
                {loginPortals.map((portal) => (
                  <Link key={portal.href} href={portal.href} onClick={() => setOpen(false)} className="flex min-h-11 items-center gap-3 rounded-xl px-2 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"><span className={`grid h-8 w-8 place-items-center rounded-lg ${portal.tone}`}><Icon name={portal.icon} size={16} /></span><span className="flex-1">{portal.title}</span></Link>
                ))}
              </div>
            </details>
          )}
        </div>
      )}
    </header>
  );
}
