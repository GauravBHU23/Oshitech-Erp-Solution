"use client";
import { useEffect, useRef, useState } from "react";
import Icon from "@/components/Icon";

/** Finds the certificate number in a scanned QR: our verify link, or the bare 10-character code. */
export function certificateCodeFromQr(text: string): string | null {
  const value = text.trim();
  const link = value.match(/\/stre\/verify-certificate\/([0-9a-f]{10})\b/i);
  if (link) return link[1].toUpperCase();
  return /^[0-9a-f]{10}$/i.test(value) ? value.toUpperCase() : null;
}

type Decode = (data: Uint8ClampedArray, width: number, height: number) => { data: string } | null;
async function loadDecoder(): Promise<Decode> {
  const mod = await import("jsqr");
  return mod.default as unknown as Decode;
}

/** Camera QR scanner (with a photo upload fallback). Calls onCode with the certificate number. */
export default function CertificateQrScanner({ onCode }: { onCode: (code: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState("");
  const done = useRef(onCode);
  done.current = onCode;

  const handle = (text: string) => {
    const code = certificateCodeFromQr(text);
    if (code) { done.current(code); return true; }
    setError("This QR code is not from an STRE certificate.");
    return false;
  };

  useEffect(() => {
    if (!scanning) return;
    let stream: MediaStream | null = null;
    let timer: number | undefined;
    let stopped = false;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    (async () => {
      try {
        const decode = await loadDecoder();
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
        if (stopped) return;
        const el = video.current!;
        el.srcObject = stream;
        await el.play().catch(() => {});
        timer = window.setInterval(() => {
          if (!ctx || el.readyState < 2 || !el.videoWidth) return;
          const scale = Math.min(1, 720 / Math.max(el.videoWidth, el.videoHeight));
          canvas.width = Math.round(el.videoWidth * scale);
          canvas.height = Math.round(el.videoHeight * scale);
          ctx.drawImage(el, 0, 0, canvas.width, canvas.height);
          const found = decode(ctx.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height);
          if (found?.data && handle(found.data)) setScanning(false);
        }, 250);
      } catch {
        setError("Could not open the camera. Allow camera access in your browser, or upload a photo of the QR code.");
        setScanning(false);
      }
    })();
    return () => {
      stopped = true;
      window.clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scanning]);

  const fromPhoto = async (file: File | undefined) => {
    if (!file) return;
    setError("");
    try {
      const [decode, bitmap] = await Promise.all([loadDecoder(), createImageBitmap(file)]);
      const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(bitmap.width * scale);
      canvas.height = Math.round(bitmap.height * scale);
      const ctx = canvas.getContext("2d")!;
      ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      const found = decode(ctx.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height);
      if (!found?.data) { setError("No QR code was found in this photo. Take a clear, close photo of the QR code."); return; }
      handle(found.data);
    } catch {
      setError("Could not read this photo.");
    }
  };

  return (
    <div>
      <div className={`relative mx-auto aspect-square w-full max-w-[280px] overflow-hidden rounded-2xl border border-slate-200 ${scanning ? "bg-slate-900" : "border-dashed bg-slate-50"}`}>
        {scanning ? (
          <>
            <video ref={video} playsInline muted className="h-full w-full object-cover" />
            <div aria-hidden="true" className="pointer-events-none absolute inset-8 rounded-xl border-2 border-white/80 shadow-[0_0_0_999px_rgba(15,23,42,.45)]" />
            <p className="absolute inset-x-0 bottom-3 text-center text-xs font-semibold text-white">Point the camera at the QR code</p>
          </>
        ) : (
          <div className="grid h-full place-items-center p-6 text-center text-slate-500">
            <div><Icon name="qr" size={44} className="mx-auto opacity-80" /><p className="mt-3 text-xs">The QR code is printed at the bottom of the certificate.</p></div>
          </div>
        )}
      </div>
      <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:justify-center">
        <button type="button" className="btn-primary !py-2.5" onClick={() => { setError(""); setScanning((s) => !s); }}>
          <Icon name="camera" size={16} className="mr-2" />{scanning ? "Stop camera" : "Scan with camera"}
        </button>
        <label className="btn-ghost cursor-pointer !py-2.5">
          <Icon name="upload" size={16} className="mr-2" />Upload QR photo
          <input type="file" accept="image/*" className="sr-only" onChange={(e) => { void fromPhoto(e.target.files?.[0]); e.target.value = ""; }} />
        </label>
      </div>
      {error && <p role="alert" className="mt-3 text-center text-xs font-medium text-red-600">{error}</p>}
    </div>
  );
}
