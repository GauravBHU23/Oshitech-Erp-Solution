"use client";

import { useState } from "react";
import { api } from "@/lib/api";

interface Snapshot { id: string; captured_at: string; url: string }

export default function StreSnapshotGallery({ registration }: { registration: string }) {
  const [open, setOpen] = useState(false);
  const [photos, setPhotos] = useState<Snapshot[] | null>(null);
  const [error, setError] = useState(false);
  async function load() {
    setError(false);
    setPhotos(null);
    try {
      setPhotos(await api<Snapshot[]>(`/stre/admin/registrations/${registration}/snapshots/`, { silent: true }));
    } catch { setError(true); }
  }

  return (
    <section className="rounded-xl border border-slate-200 p-3 text-sm">
      <button type="button" className="flex w-full items-center justify-between font-semibold text-indigo-700"
        aria-expanded={open} onClick={() => { if (!open) void load(); setOpen(!open); }}>
        Proctoring snapshots <span>{open ? "Hide" : "View"}</span>
      </button>
      {open && (
        <div className="mt-3">
          {error ? <button type="button" className="text-red-700" onClick={() => void load()}>Could not load photos. Retry</button>
            : !photos ? <p role="status">Loading photos…</p>
            : !photos.length ? <p className="text-slate-500">No snapshots captured.</p>
            : <>
              <p className="mb-2 text-xs text-slate-500">{photos.length} photos · India Standard Time</p>
              <div className="grid max-h-96 grid-cols-2 gap-3 overflow-y-auto sm:grid-cols-3">
                {photos.map((photo) => {
                  const time = new Date(photo.captured_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "medium" });
                  return (
                    <a key={photo.id} href={photo.url} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-200 p-1.5">
                      {/* Authenticated files must be fetched directly with the admin's cookies. */}
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img loading="lazy" src={photo.url} alt={`Exam camera at ${time}`} className="aspect-video w-full rounded bg-slate-100 object-contain" />
                      <time className="mt-1 block text-xs text-slate-600" dateTime={photo.captured_at}>{time}</time>
                    </a>
                  );
                })}
              </div>
            </>}
        </div>
      )}
    </section>
  );
}
