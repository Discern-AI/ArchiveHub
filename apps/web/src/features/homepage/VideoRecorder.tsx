/**
 * Record a video with the camera and microphone, watch it back, then keep it or try again.
 * Nothing leaves the device until "Use this recording". The browser asks permission first.
 */
import { useRef, useState } from "react";

type Stage = "idle" | "asking" | "live" | "recording" | "done" | "error";

export function VideoRecorder({ onKeep }: { onKeep: (file: File) => Promise<void> }) {
  const [stage, setStage] = useState<Stage>("idle");
  const [error, setError] = useState("");
  const [clip, setClip] = useState<{ url: string; file: File } | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [saving, setSaving] = useState(false);
  const stream = useRef<MediaStream | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | null>(null);
  const live = useRef<HTMLVideoElement | null>(null);

  const supported =
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia &&
    typeof MediaRecorder !== "undefined";

  const stopCamera = () => {
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    if (timer.current) window.clearInterval(timer.current);
  };

  const start = async () => {
    setStage("asking");
    setError("");
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      if (live.current) live.current.srcObject = stream.current;
      setStage("live");
    } catch {
      setStage("error");
      setError("The camera couldn't be used. Check the browser's permission for this site.");
    }
  };

  const record = () => {
    if (!stream.current) return;
    const type = ["video/webm;codecs=vp9,opus", "video/webm", "video/mp4"].find((t) =>
      MediaRecorder.isTypeSupported(t),
    );
    const chunks: Blob[] = [];
    const r = new MediaRecorder(stream.current, type ? { mimeType: type } : undefined);
    r.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    r.onstop = () => {
      const mime = r.mimeType || "video/webm";
      const ext = mime.includes("mp4") ? "mp4" : "webm";
      const stamp = new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-");
      const file = new File(chunks, `recording-${stamp}.${ext}`, { type: mime });
      setClip({ url: URL.createObjectURL(file), file });
      stopCamera();
      setStage("done");
    };
    recorder.current = r;
    r.start(1000);
    setSeconds(0);
    timer.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    setStage("recording");
  };

  const again = () => {
    if (clip) URL.revokeObjectURL(clip.url);
    setClip(null);
    start();
  };

  if (!supported)
    return (
      <p className="m-0 text-sm text-muted">
        This browser can&apos;t record video. Record on your phone or camera and upload it.
      </p>
    );

  return (
    <div className="flex flex-col gap-2 rounded-lg bg-tint p-3">
      {(stage === "live" || stage === "recording" || stage === "asking") && (
        <video
          ref={live}
          autoPlay
          muted
          playsInline
          aria-label="Camera"
          className="w-full max-w-md rounded bg-black"
        />
      )}
      {stage === "done" && clip && (
        <video
          src={clip.url}
          controls
          aria-label="Your recording"
          className="w-full max-w-md rounded bg-black"
        />
      )}
      <div className="flex flex-wrap items-center gap-2">
        {(stage === "idle" || stage === "error") && (
          <button
            type="button"
            className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3"
            onClick={start}
          >
            Record a video
          </button>
        )}
        {stage === "live" && (
          <>
            <button
              type="button"
              className="min-h-11 cursor-pointer rounded-lg bg-live px-4 font-semibold text-white"
              onClick={record}
            >
              ● Start recording
            </button>
            <button
              type="button"
              className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3"
              onClick={() => {
                stopCamera();
                setStage("idle");
              }}
            >
              Cancel
            </button>
          </>
        )}
        {stage === "recording" && (
          <>
            <button
              type="button"
              className="min-h-11 cursor-pointer rounded-lg bg-ink px-4 font-semibold text-white"
              onClick={() => recorder.current?.stop()}
            >
              ■ Stop
            </button>
            <span role="status" className="font-medium text-live">
              Recording {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
            </span>
          </>
        )}
        {stage === "done" && clip && (
          <>
            <button
              type="button"
              disabled={saving}
              className="min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white disabled:opacity-50"
              onClick={async () => {
                setSaving(true);
                try {
                  await onKeep(clip.file);
                  URL.revokeObjectURL(clip.url);
                  setClip(null);
                  setStage("idle");
                } catch {
                  setError("The recording couldn't be saved. Try again, or download it first.");
                } finally {
                  setSaving(false);
                }
              }}
            >
              {saving ? "Saving…" : "Use this recording"}
            </button>
            <button
              type="button"
              className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3"
              onClick={again}
            >
              Record again
            </button>
            <a href={clip.url} download={clip.file.name} className="text-sm">
              Download a copy
            </a>
          </>
        )}
        {stage === "asking" && <span className="text-sm text-muted">Waiting for permission…</span>}
      </div>
      {error && (
        <p role="alert" className="m-0 text-sm text-warning">
          {error}
        </p>
      )}
    </div>
  );
}
