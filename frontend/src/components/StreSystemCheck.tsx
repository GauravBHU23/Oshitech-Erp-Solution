"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api";

type Props = {
  confirm?: () => Promise<void>;
  resume?: boolean;
  onReady: (camera: MediaStream) => void;
};

export function stopMedia(stream: MediaStream | null) {
  stream?.getTracks().forEach((track) => track.stop());
}

async function connectionCheck(signal: AbortSignal) {
  const samples: number[] = [];
  for (let i = 0; i < 3; i++) {
    const start = performance.now();
    const response = await fetch("/api/health/", { cache: "no-store", signal });
    if (!response.ok || !(await response.json()).status) throw new Error("Service unavailable");
    samples.push(Math.round(performance.now() - start));
  }
  return Math.round(samples.reduce((sum, ms) => sum + ms, 0) / samples.length);
}

export default function StreSystemCheck({ confirm, resume = false, onReady }: Props) {
  const preview = useRef<HTMLVideoElement>(null);
  const meter = useRef<HTMLMeterElement>(null);
  const cleanup = useRef<() => void>(() => {});
  const [running, setRunning] = useState(false);
  const [cameraReady, setCameraReady] = useState(false);
  const [micReady, setMicReady] = useState(false);
  const [latency, setLatency] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => () => cleanup.current(), []);
  const [blocked, setBlocked] = useState(false);
  const retry = useRef<() => void>(() => {});
  retry.current = () => { setBlocked(false); void check(); };
  // When the candidate allows the camera in site settings, start the check again without a reload.
  useEffect(() => {
    if (!blocked || !navigator.permissions?.query) return;
    const watched: PermissionStatus[] = [];
    let alive = true;
    const names = (resume ? ["camera"] : ["camera", "microphone"]) as PermissionName[];
    Promise.all(names.map((n) => navigator.permissions.query({ name: n }).catch(() => null))).then((list) => {
      if (!alive) return;
      for (const st of list) {
        if (!st) continue;
        watched.push(st);
        st.onchange = () => {
          if (watched.every((w) => w.state !== "denied")) retry.current();
        };
      }
    });
    return () => { alive = false; watched.forEach((w) => { w.onchange = null; }); };
  }, [blocked, resume]);

  async function check() {
    cleanup.current();
    setRunning(true);
    setError("");
    setCameraReady(false);
    setMicReady(false);
    setLatency(null);
    let stream: MediaStream | null = null;
    let audio: AudioContext | undefined;
    let frame = 0;
    let timeout = 0;
    const controller = new AbortController();
    const { signal } = controller;
    const video = preview.current!;
    const dispose = () => {
      controller.abort();
      window.clearTimeout(timeout);
      cancelAnimationFrame(frame);
      video.srcObject = null;
      stopMedia(stream);
      stream = null;
      if (audio) void audio.close().catch(() => {});
      audio = undefined;
    };
    cleanup.current = dispose;
    function fail(message: string) {
      if (signal.aborted) return;
      dispose();
      setError(message);
      setRunning(false);
      setCameraReady(false);
      setMicReady(false);
      if (meter.current) meter.current.value = 0;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      fail("Open the exam in a supported browser over HTTPS to use your camera and microphone.");
      return;
    }
    try {
      if (!resume) {
        audio = new AudioContext();
        void audio.resume().catch(() => fail("Enable microphone access and retry."));
      }
      const media = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: !resume,
      });
      if (signal.aborted) { stopMedia(media); return; }
      stream = media;
      for (const track of media.getTracks()) {
        track.addEventListener("ended", () => fail("A device disconnected. Reconnect it and retry."), { signal });
      }
      video.srcObject = media;
      timeout = window.setTimeout(() => fail("No camera frame or microphone signal. Check your devices, speak near the microphone and retry."), 30000);
      await video.play();
      if (signal.aborted) return;
      const analyser = audio?.createAnalyser();
      if (analyser && audio) {
        analyser.fftSize = 512;
        audio.createMediaStreamSource(media).connect(analyser);
      }
      const wave = new Uint8Array(512);
      let heard = resume;
      let seen = false;
      let networkReady = false;
      let sending = false;
      const finish = async () => {
        if (!seen || !heard || !networkReady || sending || signal.aborted) return;
        sending = true;
        try {
          if (confirm) await confirm();
          if (signal.aborted) return;
          if (media.getTracks().some((track) => track.readyState !== "live" || track.muted)) {
            fail("Your camera or microphone stopped. Please retry.");
            return;
          }
          // Transfer only the camera to the exam. Audio never leaves the device.
          const camera = new MediaStream(media.getVideoTracks());
          media.getAudioTracks().forEach((track) => track.stop());
          stream = null;
          dispose();
          onReady(camera);
        } catch (reason) {
          fail(reason instanceof ApiError ? reason.message : "Could not confirm the system check. Retry.");
        }
      };
      const sample = () => {
        if (signal.aborted) return;
        if (!seen && video.readyState >= 2 && video.videoWidth > 0 && video.currentTime > 0 && !media.getVideoTracks()[0]?.muted) {
          seen = true;
          setCameraReady(true);
        }
        if (analyser) {
          analyser.getByteTimeDomainData(wave);
          const peak = wave.reduce((max, value) => Math.max(max, Math.abs(value - 128)), 0);
          if (meter.current) meter.current.value = Math.min(1, peak / 40);
          if (!heard && peak >= 3) { heard = true; setMicReady(true); }
        }
        void finish();
        if (!sending) frame = requestAnimationFrame(sample);
      };
      frame = requestAnimationFrame(sample);
      if (resume) networkReady = true;
      else {
        try {
          const ms = await connectionCheck(signal);
          if (signal.aborted) return;
          setLatency(ms);
          networkReady = true;
        } catch {
          fail("Could not reach the exam server. Check your connection and retry.");
        }
      }
    } catch (reason) {
      const name = reason instanceof Error ? reason.name : "";
      const text = reason instanceof Error ? reason.message.toLowerCase() : "";
      const devices = resume ? "camera" : "camera and microphone";
      if (name === "NotAllowedError" || name === "SecurityError") {
        if (text.includes("system")) {
          fail(`Your computer is blocking the ${devices}. Open Windows Settings → Privacy & security → Camera (and Microphone), turn on access for your browser, then press Retry.`);
        } else if (text.includes("dismissed")) {
          fail(`The permission box was closed. Press Retry and choose “Allow” for the ${devices}.`);
        } else {
          setBlocked(true);
          fail(`Your browser has blocked the ${devices} for this site. Click the lock icon at the left of the address bar → Site settings → set Camera${resume ? "" : " and Microphone"} to “Allow”. The check starts again by itself.`);
        }
      } else if (name === "NotReadableError" || name === "AbortError") {
        fail(`Your ${devices} is being used by another app or tab (Zoom, Meet, another exam tab). Close it, then press Retry.`);
      } else if (name === "NotFoundError" || name === "OverconstrainedError") {
        fail(`No ${devices} was found. Connect one, then press Retry.`);
      } else {
        fail("Could not open your devices. Close other apps using them, check the connection and retry.");
      }
    }
  }

  function status(label: string, passed: boolean) {
    return <div className={passed ? "font-medium text-emerald-700" : "text-slate-600"}>
      <span aria-hidden="true">{passed ? "✓ " : "○ "}</span>{label}{passed && <span className="sr-only"> passed</span>}
    </div>;
  }

  return (
    <section className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm">
      <h2 className="font-semibold text-slate-900">{resume ? "Reconnect your camera" : "System check"}</h2>
      <p className="leading-5 text-slate-600">
        During your exam, a camera photo is saved every 30 seconds for exam administrators to review.
        {resume ? " Your timer is still running." : " Speak briefly to test your microphone. Audio is never recorded or uploaded."}
      </p>
      <div className="grid items-center gap-4 sm:grid-cols-2">
        <video ref={preview} autoPlay playsInline muted aria-label="Camera preview" className="aspect-video w-full rounded-xl bg-slate-900 object-cover" />
        <div className="space-y-2" aria-live="polite">
          {status("Camera", cameraReady)}
          {!resume && <>
            {status("Microphone", micReady)}
            <meter ref={meter} aria-label="Microphone level" className="block w-full" min={0} max={1} value={0} />
            {status(latency === null ? "Internet connection" : "Connection · " + latency + " ms average", latency !== null)}
          </>}
        </div>
      </div>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      <button className="btn-ghost w-full" type="button" disabled={running} onClick={() => void check()}>
        {running ? "Checking devices…" : error ? "Retry check" : resume ? "Reconnect camera" : "Check camera, microphone and connection"}
      </button>
    </section>
  );
}

// The capture loop is independent of the exam clock and never queues pending frames.
export function StreCameraMonitor({ camera, token }: { camera: MediaStream; token: string }) {
  const video = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const element = video.current!;
    element.srcObject = camera;
    void element.play().catch(() => {});
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d");
    let active = true;
    let busy = false;
    let pending: AbortController | undefined;
    const timer = window.setInterval(() => {
      if (!context || busy || element.readyState < 2 || !element.videoWidth || !element.videoHeight) return;
      const scale = Math.min(1, 640 / Math.max(element.videoWidth, element.videoHeight));
      canvas.width = Math.round(element.videoWidth * scale);
      canvas.height = Math.round(element.videoHeight * scale);
      busy = true;
      try {
        context.drawImage(element, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(async (blob) => {
          if (!active || !blob) { busy = false; return; }
          const form = new FormData();
          form.append("token", token);
          form.append("image", blob, "snapshot.jpg");
          const request = new AbortController();
          pending = request;
          const deadline = window.setTimeout(() => request.abort(), 15000);
          try {
            await fetch("/api/v1/stre/exam/snapshot/", {
              method: "POST", body: form, cache: "no-store", signal: request.signal,
              credentials: "omit", redirect: "error",
            });
          } catch { /* A missed photo must never interrupt an answer. */ }
          finally { window.clearTimeout(deadline); busy = false; }
        }, "image/jpeg", 0.6);
      } catch { busy = false; }
    }, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
      pending?.abort();
      element.srcObject = null;
    };
  }, [camera, token]);
  return <video ref={video} autoPlay playsInline muted aria-hidden="true" className="pointer-events-none absolute h-px w-px opacity-0" />;
}
