"use client";
import { useId } from "react";
export default function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  const titleId = useId();
  return (
    <div className="fixed inset-0 z-[100] flex items-start justify-center overflow-y-auto bg-black/60 p-4 no-print">
      <div role="dialog" aria-modal="true" aria-labelledby={titleId} className="my-6 min-w-0 w-full max-w-xl rounded-xl border border-slate-200 bg-white p-5 text-slate-800 shadow-xl sm:my-10">
        <div className="mb-4 flex items-center justify-between">
          <h2 id={titleId} className="min-w-0 break-words text-lg font-semibold">{title}</h2>
          <button type="button" onClick={onClose} className="grid h-10 w-10 shrink-0 place-items-center rounded-lg text-slate-600 hover:bg-slate-100" aria-label="Close">
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
