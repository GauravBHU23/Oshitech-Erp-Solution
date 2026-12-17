"use client";

import { useEffect, useState } from "react";

type Language = "en" | "hi";
const KEY = "oshitech:language";

export default function LanguageToggle() {
  const [language, setLanguage] = useState<Language>("en");
  useEffect(() => {
    const saved = window.localStorage.getItem(KEY);
    const next: Language = saved === "hi" ? "hi" : "en";
    setLanguage(next);
    document.documentElement.lang = next;
  }, []);
  const toggle = () => {
    const next: Language = language === "en" ? "hi" : "en";
    setLanguage(next);
    window.localStorage.setItem(KEY, next);
    document.documentElement.lang = next;
    window.dispatchEvent(new CustomEvent("oshitech:language-change", { detail: next }));
  };
  return <button type="button" onClick={toggle} aria-label={`Switch language to ${language === "en" ? "Hindi" : "English"}`} title={language === "en" ? "हिन्दी में बदलें" : "Switch to English"} className="inline-flex h-10 min-w-10 items-center justify-center rounded-xl border border-slate-200 bg-white px-2 text-xs font-bold text-slate-700 shadow-sm transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700">{language === "en" ? "हि" : "EN"}</button>;
}
