"use client";
import { useEffect, useRef, useState } from "react";

export type WarningKind = "no_face" | "multiple_faces" | "tab_switch" | "fullscreen_exit" | "camera_off";

// Face rules. A short look away is normal; only a sustained problem becomes a warning,
// and the same problem is not warned again until a cooldown has passed.
export const NO_FACE_MS = 5000;
export const MULTIPLE_FACES_MS = 3000;
export const FACE_COOLDOWN_MS = 15000;

/** Turns per-frame face counts into warnings. Pure, so it can be unit tested. */
export class FaceWatch {
  private noFaceSince: number | null = null;
  private multipleSince: number | null = null;
  private lastWarned: Partial<Record<WarningKind, number>> = {};

  observe(faces: number, now: number): WarningKind | null {
    this.noFaceSince = faces === 0 ? this.noFaceSince ?? now : null;
    this.multipleSince = faces >= 2 ? this.multipleSince ?? now : null;
    if (this.noFaceSince !== null && now - this.noFaceSince >= NO_FACE_MS) return this.fire("no_face", now);
    if (this.multipleSince !== null && now - this.multipleSince >= MULTIPLE_FACES_MS) return this.fire("multiple_faces", now);
    return null;
  }

  private fire(kind: WarningKind, now: number): WarningKind | null {
    const last = this.lastWarned[kind];
    if (last !== undefined && now - last < FACE_COOLDOWN_MS) return null;
    this.lastWarned[kind] = now;
    if (kind === "no_face") this.noFaceSince = now; else this.multipleSince = now;
    return kind;
  }
}

type Detector = { detectForVideo: (video: HTMLVideoElement, ts: number) => { detections: unknown[] }; close: () => void };
let detectorPromise: Promise<Detector> | null = null;

/** Loads the face model once (self-hosted files under /mediapipe). Safe to call early. */
export function loadFaceDetector(): Promise<Detector> {
  if (!detectorPromise) {
    detectorPromise = (async () => {
      const { FaceDetector, FilesetResolver } = await import("@mediapipe/tasks-vision");
      const files = await FilesetResolver.forVisionTasks("/mediapipe/wasm");
      return (await FaceDetector.createFromOptions(files, {
        baseOptions: { modelAssetPath: "/mediapipe/blaze_face_short_range.tflite", delegate: "CPU" },
        runningMode: "VIDEO",
        minDetectionConfidence: 0.5,
      })) as unknown as Detector;
    })();
    detectorPromise.catch(() => { detectorPromise = null; });
  }
  return detectorPromise;
}

export type FaceStatus = "loading" | "ok" | "none" | "multiple" | "unavailable";
const LABEL: Record<FaceStatus, string> = {
  loading: "Starting face check…",
  ok: "Face visible",
  none: "Face not visible",
  multiple: "More than one face",
  unavailable: "Face check not supported",
};

/** Small live camera preview for the exam header, with face checks once per second. */
export default function StreProctorCam({ camera, onWarning, onStatus }: { camera: MediaStream; onWarning: (kind: WarningKind) => void; onStatus?: (status: FaceStatus) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const warn = useRef(onWarning);
  warn.current = onWarning;
  const [status, setStatus] = useState<FaceStatus>("loading");
  const statusCb = useRef(onStatus);
  statusCb.current = onStatus;
  useEffect(() => { statusCb.current?.(status); }, [status]);

  useEffect(() => {
    const element = video.current!;
    element.srcObject = camera;
    void element.play().catch(() => {});
    const track = camera.getVideoTracks()[0];
    const ended = () => warn.current("camera_off");
    track?.addEventListener("ended", ended);
    let active = true;
    let timer: number | undefined;
    const watch = new FaceWatch();
    loadFaceDetector().then((detector) => {
      if (!active) return;
      setStatus("ok");
      timer = window.setInterval(() => {
        if (document.hidden || element.readyState < 2 || !element.videoWidth) return;
        let faces: number;
        try { faces = detector.detectForVideo(element, performance.now()).detections.length; } catch { return; }
        setStatus(faces === 0 ? "none" : faces > 1 ? "multiple" : "ok");
        const kind = watch.observe(faces, Date.now());
        if (kind) warn.current(kind);
      }, 1000);
    }, () => { if (active) setStatus("unavailable"); });
    return () => {
      active = false;
      window.clearInterval(timer);
      track?.removeEventListener("ended", ended);
      element.srcObject = null;
    };
  }, [camera]);

  const bad = status === "none" || status === "multiple";
  return (
    <figure className="flex shrink-0 flex-col items-center gap-1">
      <video ref={video} autoPlay playsInline muted aria-label="Your camera" className={`h-16 w-16 rounded-xl border-2 bg-slate-900 object-cover -scale-x-100 sm:h-20 sm:w-20 ${bad ? "border-red-500" : status === "ok" ? "border-emerald-500" : "border-slate-400"}`} />
      <figcaption role="status" className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[10px] font-semibold text-white ${bad ? "bg-red-600" : status === "ok" ? "bg-emerald-600" : "bg-slate-700"}`}>{LABEL[status]}</figcaption>
    </figure>
  );
}
