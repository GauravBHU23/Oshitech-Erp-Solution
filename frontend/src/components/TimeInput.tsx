"use client";

/** Time picker that always shows AM/PM (the browser's own time box follows the computer's
 *  24-hour setting). Value in and out is "HH:MM" (24-hour), as the API expects; "" means empty. */

type Props = {
  value: string | null | undefined;
  onChange: (value: string) => void;
  required?: boolean;
  id?: string;
  name?: string;
  className?: string;
  "aria-label"?: string;
  "aria-invalid"?: boolean;
  "aria-describedby"?: string;
};

export function splitTime(value: string | null | undefined) {
  const m = /^(\d{1,2}):(\d{2})/.exec(value || "");
  if (!m || Number(m[1]) > 23) return null;
  const h = Number(m[1]);
  return { hour: ((h + 11) % 12) + 1, minute: m[2], period: (h < 12 ? "AM" : "PM") as "AM" | "PM" };
}

export function joinTime(hour: number, minute: string, period: "AM" | "PM") {
  const h24 = (hour % 12) + (period === "PM" ? 12 : 0);
  return `${String(h24).padStart(2, "0")}:${minute}`;
}

const MINUTES = Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, "0"));

export default function TimeInput({ value, onChange, required, id, name, className = "", ...aria }: Props) {
  const parts = splitTime(value);
  const minutes = parts && !MINUTES.includes(parts.minute) ? [...MINUTES, parts.minute].sort() : MINUTES;
  const update = (next: Partial<{ hour: number; minute: string; period: "AM" | "PM" }>) => {
    const base = parts ?? { hour: 10, minute: "00", period: "AM" as const };
    onChange(joinTime(next.hour ?? base.hour, next.minute ?? base.minute, next.period ?? base.period));
  };
  const box = "input !w-auto !px-2.5 text-center";

  return <div role="group" aria-label={aria["aria-label"]} aria-describedby={aria["aria-describedby"]} className={`flex items-center gap-1.5 ${className}`}>
    <select id={id} name={name} className={box} aria-label="Hour" aria-invalid={aria["aria-invalid"]} required={required} value={parts ? String(parts.hour) : ""}
      onChange={(e) => e.target.value ? update({ hour: Number(e.target.value) }) : onChange("")}>
      <option value="">{required ? "Hour" : "--"}</option>
      {Array.from({ length: 12 }, (_, i) => i + 1).map((h) => <option key={h} value={h}>{h}</option>)}
    </select>
    <span className="font-semibold text-slate-400">:</span>
    <select className={box} aria-label="Minute" value={parts?.minute ?? ""} disabled={!parts} onChange={(e) => update({ minute: e.target.value })}>
      {!parts && <option value="">--</option>}
      {minutes.map((m) => <option key={m} value={m}>{m}</option>)}
    </select>
    <select className={`${box} font-semibold`} aria-label="AM or PM" value={parts?.period ?? ""} disabled={!parts} onChange={(e) => update({ period: e.target.value as "AM" | "PM" })}>
      {!parts && <option value="">--</option>}
      <option value="AM">AM</option>
      <option value="PM">PM</option>
    </select>
    {parts && !required && <button type="button" className="ml-1 text-[11px] font-semibold text-slate-400 hover:text-rose-600" onClick={() => onChange("")}>Clear</button>}
  </div>;
}
