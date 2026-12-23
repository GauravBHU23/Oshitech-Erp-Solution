"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { QRCodeSVG } from "qrcode.react";
import PasswordInput from "@/components/PasswordInput";

export default function AdminMfaSettings() {
  const { user } = useAuth();
  const [enabled, setEnabled] = useState<boolean>();
  const [secret, setSecret] = useState("");
  const [codes, setCodes] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [managePassword, setManagePassword] = useState("");
  const qrValue = secret
    ? `otpauth://totp/${encodeURIComponent(`Oshitech:${user?.email || "Admin"}`)}?secret=${secret}&issuer=Oshitech&algorithm=SHA1&digits=6&period=30`
    : "";
  useEffect(() => {
    api<{ enabled: boolean }>("/auth/admin-mfa/").then((data) => setEnabled(data.enabled)).catch((err) => setError(err.message));
  }, []);

  async function setup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    try {
      const result = await api<{ secret?: string; enabled?: boolean; recovery_codes?: string[] }>("/auth/admin-mfa/", {
        method: "POST", body: Object.fromEntries(new FormData(form)), silent: true,
      });
      if (result.secret) setSecret(result.secret);
      if (result.enabled) {
        form.reset();
        setSecret("");
        setEnabled(true);
        setCodes(result.recovery_codes || []);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not set up your authenticator.");
    } finally {
      setBusy(false);
    }
  }

  async function regenerate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const result = await api<{ recovery_codes: string[] }>("/auth/admin-mfa/", { method: "POST", body: { password: managePassword, action: "regenerate" }, silent: true });
      setCodes(result.recovery_codes); setManagePassword("");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not regenerate recovery codes."); }
    finally { setBusy(false); }
  }

  async function disable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await api("/auth/admin-mfa/", { method: "DELETE", body: { password: managePassword }, silent: true });
      setEnabled(false); setManagePassword(""); setCodes([]);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not disable two-factor authentication."); }
    finally { setBusy(false); }
  }

  return <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
    <h2 className="font-semibold">Two-factor authentication</h2>
    {enabled === true && <p className="text-sm">Your authenticator is enabled.</p>}
    {enabled === false && <form onSubmit={(event) => void setup(event)} className="space-y-3">
      <label className="block text-sm">Current password<span className="block mt-1"><PasswordInput className="input" name="password" autoComplete="current-password" required /></span></label>
      {secret && <><p className="text-sm">Scan this QR code in Google Authenticator or Microsoft Authenticator. If scanning is unavailable, enter the setup key manually.</p><div className="inline-flex rounded-xl border border-slate-200 bg-white p-3"><QRCodeSVG value={qrValue} size={180} includeMargin aria-label="Authenticator setup QR code" /></div><code className="block break-all select-all text-sm">{secret}</code><label className="block text-sm">Authenticator code<input className="input mt-1" name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required /></label></>}
      <button className="btn-primary" disabled={busy}>{secret ? "Enable two-factor authentication" : "Set up authenticator"}</button>
      {secret && <button type="button" className="btn-ghost ml-2" disabled={busy} onClick={() => setSecret("")}>Start over</button>}
    </form>}
    {!!codes.length && <div className="space-y-2"><p className="text-sm">Save these one-time recovery codes somewhere private. They are shown only now.</p><ul className="grid gap-1 font-mono text-sm sm:grid-cols-2">{codes.map((code) => <li key={code} className="select-all">{code}</li>)}</ul><button className="btn-ghost" onClick={() => setCodes([])}>I saved my recovery codes</button></div>}
    {enabled === true && <div className="space-y-3 border-t border-slate-200 pt-4"><p className="text-sm text-slate-600">Lost your authenticator or used your recovery codes? Verify your password to manage 2FA.</p><PasswordInput className="input" placeholder="Current password" autoComplete="current-password" value={managePassword} onChange={(event) => setManagePassword(event.target.value)} /><div className="flex flex-wrap gap-2"><form onSubmit={(event) => void regenerate(event)}><button className="btn-ghost" disabled={busy || !managePassword}>Regenerate recovery codes</button></form><form onSubmit={(event) => void disable(event)}><button className="rounded-lg border border-red-200 px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50" disabled={busy || !managePassword}>Disable 2FA</button></form></div></div>}
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
  </section>;
}
