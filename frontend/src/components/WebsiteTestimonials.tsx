"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";
import TurnstileWidget from "@/components/TurnstileWidget";
import { imageErrorMessage, shrinkPhoto } from "@/lib/image";

type Testimonial = { id: string; name: string; designation: string; rating: number; message: string; photo_url?: string | null; created_at: string };
type FeedbackList = { count: number; average: number | null; results: Testimonial[] };

function Stars({ value, size = 14 }: { value: number; size?: number }) {
  return <span className="flex text-amber-400" aria-label={`${value} out of 5 stars`}>{Array.from({ length: 5 }, (_, i) => <Icon key={i} name="star" size={size} className={i < value ? "fill-current" : "text-slate-200"} />)}</span>;
}

function TestimonialCard({ item }: { item: Testimonial }) {
  const [expanded, setExpanded] = useState(false);
  const long = item.message.length > 180;
  return <article className="testimonial-card relative flex w-[300px] shrink-0 flex-col overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md sm:w-[340px]">
    <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-indigo-500 via-violet-500 to-amber-400" />
    <div className="flex items-center justify-between gap-3"><Stars value={item.rating} /><span aria-hidden="true" className="font-serif text-4xl leading-none text-indigo-100">&rdquo;</span></div>
    <p className={`mt-2 whitespace-pre-line break-words text-sm leading-6 text-slate-700 ${expanded ? "" : "line-clamp-5"}`}>{item.message}</p>
    {long && <button type="button" onClick={() => setExpanded((v) => !v)} className="mt-1 self-start text-xs font-semibold text-indigo-600 hover:underline">{expanded ? "Show less" : "Read more"}</button>}
    <span className="flex-1" />
    <div className="mt-4 flex items-center gap-3 border-t border-slate-100 pt-4">
      <span className="grid h-11 w-11 shrink-0 place-items-center overflow-hidden rounded-full border border-indigo-100 bg-gradient-to-br from-indigo-500 to-violet-500 text-sm font-semibold text-white shadow-sm">{item.photo_url ? <img src={item.photo_url} alt={`${item.name} photo`} loading="lazy" className="h-full w-full object-cover" /> : item.name.slice(0, 1).toUpperCase()}</span>
      <div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{item.name}</p>{item.designation && <p className="truncate text-xs text-slate-500">{item.designation}</p>}</div>
    </div>
  </article>;
}

function FeedbackForm({ onDone }: { onDone: (item: Testimonial) => void }) {
  const { user } = useAuth();
  const [name, setName] = useState("");
  const [designation, setDesignation] = useState("");
  const [rating, setRating] = useState(0);
  const [hover, setHover] = useState(0);
  const [message, setMessage] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState("");
  const [captcha, setCaptcha] = useState<CaptchaValue>({ captcha_id: "", captcha: "" });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => () => { if (photoPreview) URL.revokeObjectURL(photoPreview); }, [photoPreview]);

  const choosePhoto = async (file?: File) => {
    if (!file) return;
    try {
      const resized = await shrinkPhoto(file);
      setPhoto(resized);
      setPhotoPreview((old) => { if (old) URL.revokeObjectURL(old); return URL.createObjectURL(resized); });
      setError("");
    } catch (err) {
      setError(imageErrorMessage(err));
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    if (name.trim().length < 2) return setError("Enter your name.");
    if (rating < 1) return setError("Choose a star rating.");
    if (message.trim().length < 10) return setError("Write at least 10 characters.");
    if (!user && captcha.captcha.length !== 5) return setError("Type the 5 characters shown in the image.");
    if (!user && !turnstileToken) return setError("Please complete the verification check.");
    setSaving(true);
    try {
      const body = new FormData();
      body.append("name", name.trim());
      body.append("designation", designation.trim());
      body.append("rating", String(rating));
      body.append("message", message.trim());
      body.append("captcha_id", captcha.captcha_id);
      body.append("captcha", captcha.captcha);
      body.append("turnstile_token", turnstileToken);
      if (photo) body.append("photo", photo);
      const item = await api<Testimonial>("/website-feedback/", { method: "POST", body });
      toast.success("Thank you! Your feedback is now live.");
      onDone(item);
    } catch (err) {
      const data = err instanceof ApiError ? err.data as Record<string, unknown> | undefined : undefined;
      const first = data && Object.values(data).flat()[0];
      setError(typeof first === "string" ? first : err instanceof Error ? err.message : "Feedback could not be sent. Try again.");
      setTurnstileToken("");
      setReloadKey((k) => k + 1);
    } finally {
      setSaving(false);
    }
  };

  return <form onSubmit={submit} className="space-y-4">
    <div>
      <span className="text-sm font-medium text-slate-700">Your rating</span>
      <div className="mt-1.5 flex gap-1" role="radiogroup" aria-label="Rating" onMouseLeave={() => setHover(0)}>
        {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={rating === n} aria-label={`${n} star${n > 1 ? "s" : ""}`} onClick={() => setRating(n)} onMouseEnter={() => setHover(n)} className="rounded-md p-0.5 transition hover:scale-110 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500"><Icon name="star" size={30} className={n <= (hover || rating) ? "fill-current text-amber-400" : "text-slate-300"} /></button>)}
      </div>
    </div>
    <div className="grid gap-4 sm:grid-cols-2">
      <label className="block text-sm font-medium text-slate-700">Name<input className="input mt-1" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} placeholder="Your name" required /></label>
      <label className="block text-sm font-medium text-slate-700">You are <span className="font-normal text-slate-400">(optional)</span><input className="input mt-1" value={designation} onChange={(e) => setDesignation(e.target.value)} maxLength={100} placeholder="e.g. Parent, Varanasi" /></label>
    </div>
    <label className="block text-sm font-medium text-slate-700">Your feedback<textarea className="input mt-1 min-h-[110px]" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={600} placeholder="What did you like? What can we improve?" required /><span className="mt-1 block text-right text-[11px] font-normal text-slate-400">{message.length}/600</span></label>
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
      <label className="flex cursor-pointer items-center gap-3 text-sm font-medium text-slate-700">
        <span className="grid h-10 w-10 shrink-0 place-items-center overflow-hidden rounded-full border border-indigo-100 bg-white text-indigo-600">{photoPreview ? <img src={photoPreview} alt="Selected photo preview" className="h-full w-full object-cover" /> : <Icon name="student" size={18} />}</span>
        <span className="min-w-0 flex-1"><span className="block">Add your photo <span className="font-normal text-slate-400">(optional)</span></span><span className="mt-0.5 block text-xs font-normal text-slate-500">A clear face photo makes your testimonial more personal.</span></span>
        <span className="rounded-lg border border-indigo-200 bg-white px-3 py-2 text-xs font-semibold text-indigo-700">{photo ? "Change" : "Choose photo"}</span>
        <input className="sr-only" type="file" accept="image/jpeg,image/png,image/webp,image/gif" onChange={(event) => { const file = event.target.files?.[0]; event.currentTarget.value = ""; void choosePhoto(file); }} />
      </label>
      {photo && <button type="button" className="ml-[52px] mt-2 text-xs font-semibold text-red-600 hover:underline" onClick={() => { setPhoto(null); setPhotoPreview((old) => { if (old) URL.revokeObjectURL(old); return ""; }); }}>Remove photo</button>}
    </div>
    {!user && <StreCaptcha value={captcha} onChange={setCaptcha} reloadKey={reloadKey} />}
    {!user && <TurnstileWidget token={turnstileToken} onChange={setTurnstileToken} reloadKey={reloadKey} />}
    <p className="text-xs text-slate-500">Your name, rating and feedback will be shown publicly. Your photo appears with your review if you add one.</p>
    {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
    <button type="submit" disabled={saving} className="btn-primary w-full !py-3">{saving ? <><Spinner className="mr-2" />Sending…</> : <>Submit feedback<Icon name="arrow" size={16} className="ml-2" /></>}</button>
  </form>;
}

export default function WebsiteTestimonials() {
  const [data, setData] = useState<FeedbackList | null>(null);
  const [open, setOpen] = useState(false);
  const [unavailable, setUnavailable] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api<FeedbackList>("/website-feedback/")); } catch { setUnavailable(true); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const items = data?.results ?? [];
  if (unavailable) return null;
  const duration = `${Math.max(25, items.length * 7)}s`;

  return <section id="testimonials" className="scroll-mt-28 px-4 py-10 sm:px-8 sm:py-14">
    <div className="mx-auto max-w-7xl">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Testimonials</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">What people say about Oshitech.</h2>
          {data && data.count > 0 && data.average !== null && <div className="mt-2 flex items-center gap-2 text-sm text-slate-600"><Stars value={Math.round(data.average)} size={16} /><b className="text-slate-900">{data.average.toFixed(1)}</b><span>from {data.count} review{data.count === 1 ? "" : "s"}</span></div>}
        </div>
        <button type="button" onClick={() => setOpen(true)} className="btn-primary self-start !py-2.5 px-5 sm:self-auto"><Icon name="star" size={16} className="mr-2" />Give feedback</button>
      </div>
      {!data && <div className="mt-7 flex gap-4 overflow-hidden">{[0, 1, 2].map((i) => <div key={i} className="h-48 w-[320px] shrink-0 animate-pulse rounded-2xl border border-slate-200 bg-white" />)}</div>}
      {data && items.length === 0 && <div className="mt-7 rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center"><p className="text-sm font-medium text-slate-700">No feedback yet.</p><p className="mt-1 text-xs text-slate-500">Be the first to share your experience.</p></div>}
      {items.length > 0 && items.length <= 2 && <div className="mt-7 flex flex-wrap items-start gap-4">{items.map((item) => <TestimonialCard key={item.id} item={item} />)}</div>}
      {items.length > 2 && <div className="testimonial-marquee group relative mt-7 overflow-hidden py-1 [mask-image:linear-gradient(90deg,transparent,#000_6%,#000_94%,transparent)]">
        <div className="testimonial-marquee__track testimonial-marquee__track--animate flex w-max items-start gap-4" style={{ animationDuration: duration }}>
          {items.map((item) => <TestimonialCard key={item.id} item={item} />)}
          {items.map((item) => <div key={`dup-${item.id}`} aria-hidden="true" className="contents"><TestimonialCard item={item} /></div>)}
        </div>
      </div>}
    </div>
    {open && <Modal title="Share your feedback" onClose={() => setOpen(false)}><FeedbackForm onDone={(item) => { setOpen(false); setData((d) => d ? { ...d, count: d.count + 1, average: Math.round((((d.average ?? 0) * d.count) + item.rating) / (d.count + 1) * 10) / 10, results: [item, ...d.results] } : d); }} /></Modal>}
  </section>;
}
