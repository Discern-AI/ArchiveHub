/**
 * The page a relative opens from the link they were sent. No account: they read the
 * questions, record or type answers, say who they are and send. Nothing is kept until
 * the person who asked has looked at it.
 */
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { useParams } from "react-router";
import { sendAnswers, viewQuestions } from "../../lib/stories";
import { AudioAnswer } from "./AudioAnswer";

type Answer = { text: string; audio: File | null };

const shell = "flex min-h-full justify-center bg-page px-4 py-8 sm:py-12";
const panel = "flex w-full max-w-[640px] flex-col gap-5";

export function TellPage() {
  const { token = "" } = useParams();
  const view = useQuery({
    queryKey: ["tell", token],
    queryFn: () => viewQuestions(token),
    retry: false,
  });
  const [name, setName] = useState("");
  const [consent, setConsent] = useState(false);
  const [given, setGiven] = useState<Record<number, Answer>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [thanks, setThanks] = useState("");

  const questions = view.data?.questions ?? [];
  const answers = questions.map((_, i) => given[i] ?? { text: "", audio: null });

  useEffect(() => {
    document.title = "A few questions — ArchiveHub";
  }, []);

  if (view.isPending)
    return (
      <div className={shell}>
        <p className="text-muted">Loading…</p>
      </div>
    );
  if (view.isError || !view.data)
    return (
      <div className={shell}>
        <div className={panel}>
          <h1 className="m-0 font-serif text-[28px] font-semibold">This link doesn&apos;t work</h1>
          <p className="m-0">{(view.error as Error)?.message}</p>
        </div>
      </div>
    );

  const v = view.data;
  if (v.state !== "open")
    return (
      <div className={shell}>
        <div className={panel}>
          <h1 className="m-0 font-serif text-[28px] font-semibold">Questions from {v.from_name}</h1>
          <p className="m-0">{v.reason}</p>
        </div>
      </div>
    );

  if (thanks)
    return (
      <div className={shell}>
        <div className={panel}>
          <h1 className="m-0 font-serif text-[28px] font-semibold">Sent</h1>
          <p role="status" className="m-0">
            {thanks}
          </p>
          <p className="m-0 text-muted">You can close this page.</p>
        </div>
      </div>
    );

  const answered = answers.filter((a) => a.text.trim() || a.audio).length;
  const set = (i: number, patch: Partial<Answer>) =>
    setGiven((all) => ({ ...all, [i]: { ...(all[i] ?? { text: "", audio: null }), ...patch } }));
  const tooBig = answers.find(
    (a) => a.audio && a.audio.size > (v.max_audio_mb ?? 15) * 1024 * 1024,
  );

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (!name.trim()) return setError("Add your name, so they know who answered.");
    if (!answered) return setError("Answer at least one question before sending.");
    if (!consent) return setError("Tick the box to say you're happy to send your answers.");
    setBusy(true);
    try {
      setThanks(await sendAnswers(token, name, answers));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={shell}>
      <form onSubmit={submit} className={panel} noValidate>
        <div>
          <div className="text-[13px] font-semibold tracking-wide text-muted uppercase">
            For {v.relative}
          </div>
          <h1 className="m-0 font-serif text-[30px] font-semibold">
            A few questions from {v.from_name}
          </h1>
        </div>
        {v.message && (
          <p className="m-0 rounded-lg border border-line bg-surface p-4 whitespace-pre-line">
            {v.message}
          </p>
        )}
        <p className="m-0 text-muted">
          Answer as many as you like, by speaking or typing. Nothing is sent until you press
          &ldquo;Send my answers&rdquo; at the bottom.
        </p>

        <ol className="m-0 flex list-none flex-col gap-4 p-0">
          {questions.map((q, i) => (
            <li
              key={i}
              className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4"
            >
              <h2 className="m-0 text-lg font-semibold">
                {i + 1}. {q}
              </h2>
              <AudioAnswer
                number={i + 1}
                maxMinutes={v.max_minutes ?? 10}
                onChange={(audio) => set(i, { audio })}
              />
              <label className="flex flex-col gap-1">
                <span className="text-sm text-muted">Or type your answer</span>
                <textarea
                  value={answers[i].text}
                  onChange={(e) => set(i, { text: e.target.value })}
                  rows={4}
                  maxLength={20000}
                  className="rounded-lg border border-control bg-surface p-2.5"
                />
              </label>
            </li>
          ))}
        </ol>

        <label className="flex flex-col gap-1">
          <span className="font-medium">Your name</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={120}
            autoComplete="name"
            className="min-h-11 rounded-lg border border-control bg-surface px-3"
          />
        </label>
        <label className="flex items-start gap-2.5">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="mt-1 size-5"
          />
          <span>
            I&apos;m happy to send these answers.{" "}
            <span className="text-muted">{v.consent_notice}</span>
          </span>
        </label>
        {tooBig && (
          <p role="alert" className="m-0 text-warning">
            A recording is over {v.max_audio_mb} MB. Record a shorter one, or split it across
            questions.
          </p>
        )}
        {error && (
          <p role="alert" className="m-0 text-warning">
            {error}
          </p>
        )}
        <div>
          <button
            type="submit"
            disabled={busy || !!tooBig}
            className="min-h-11 cursor-pointer rounded-lg bg-accent px-5 font-semibold text-white disabled:opacity-50"
          >
            {busy ? "Sending…" : "Send my answers"}
          </button>
        </div>
      </form>
    </div>
  );
}
