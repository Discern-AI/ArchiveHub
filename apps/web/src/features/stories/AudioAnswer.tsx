/**
 * Record a spoken answer, listen back, then keep it or record again. Nothing is sent
 * until the whole form is. The browser asks for the microphone first.
 */
import { useEffect, useRef, useState } from "react";

type Stage = "idle" | "asking" | "recording" | "done" | "error";

const TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

export function AudioAnswer({
  number,
  maxMinutes,
  onChange,
}: {
  number: number;
  maxMinutes: number;
  onChange: (file: File | null) => void;
}) {
  const [stage, setStage] = useState<Stage>("idle");
  const [error, setError] = useState("");
  const [clip, setClip] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const stream = useRef<MediaStream | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | null>(null);

  const supported =
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia &&
    typeof MediaRecorder !== "undefined";

  const stopMic = () => {
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    if (timer.current) window.clearInterval(timer.current);
    timer.current = null;
  };

  useEffect(() => stopMic, []);
  useEffect(() => () => void (clip && URL.revokeObjectURL(clip)), [clip]);

  const start = async () => {
    setStage("asking");
    setError("");
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setStage("error");
      setError(
        "The microphone couldn't be used. Check this site is allowed to use it, or type instead.",
      );
      return;
    }
    const type = TYPES.find((t) => MediaRecorder.isTypeSupported(t));
    const chunks: Blob[] = [];
    const r = new MediaRecorder(stream.current, type ? { mimeType: type } : undefined);
    r.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    r.onstop = () => {
      const mime = r.mimeType || "audio/webm";
      const ext = mime.includes("mp4") ? "m4a" : mime.includes("ogg") ? "ogg" : "webm";
      const file = new File(chunks, `answer-${number}.${ext}`, { type: mime });
      setClip(URL.createObjectURL(file));
      onChange(file);
      stopMic();
      setStage("done");
    };
    recorder.current = r;
    r.start(1000);
    setSeconds(0);
    let elapsed = 0;
    timer.current = window.setInterval(() => {
      elapsed += 1;
      setSeconds(elapsed);
      if (elapsed >= maxMinutes * 60 && r.state === "recording") r.stop();
    }, 1000);
    setStage("recording");
  };

  const remove = () => {
    setClip(null);
    onChange(null);
    setStage("idle");
  };

  if (!supported)
    return (
      <p className="m-0 text-sm text-muted">
        This browser can&apos;t record. Type your answer instead.
      </p>
    );

  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        {(stage === "idle" || stage === "error") && (
          <button
            type="button"
            onClick={start}
            className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3 font-medium"
          >
            ● Record your answer
          </button>
        )}
        {stage === "asking" && (
          <span className="text-sm text-muted">Waiting for the microphone…</span>
        )}
        {stage === "recording" && (
          <>
            <button
              type="button"
              onClick={() => recorder.current?.stop()}
              className="min-h-11 cursor-pointer rounded-lg bg-ink px-4 font-semibold text-white"
            >
              ■ Stop
            </button>
            <span role="status" className="font-medium text-live">
              Recording {clock} (up to {maxMinutes} minutes)
            </span>
          </>
        )}
        {stage === "done" && clip && (
          <>
            <audio src={clip} controls aria-label={`Your recording for question ${number}`} />
            <button
              type="button"
              onClick={() => {
                remove();
                start();
              }}
              className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3"
            >
              Record again
            </button>
            <button
              type="button"
              onClick={remove}
              className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3"
            >
              Remove
            </button>
          </>
        )}
      </div>
      {error && (
        <p role="alert" className="m-0 text-sm text-warning">
          {error}
        </p>
      )}
    </div>
  );
}
