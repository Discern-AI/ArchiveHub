/**
 * Stories from relatives: write a few questions, get a link to send yourself, and
 * review what comes back before any of it joins the project's archive.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useParams } from "react-router";
import { api } from "../../lib/api";
import { useSession } from "../../lib/auth";
import { type StoryReply, type StoryRequest, storiesApi } from "../../lib/stories";

const card = "flex flex-col gap-3 rounded-lg border border-line bg-surface p-4";
const button = "min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3";
const primary =
  "min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white disabled:opacity-50";

const STATE_TEXT: Record<StoryRequest["state"], string> = {
  open: "Link open",
  closed: "Link turned off",
  expired: "Link expired",
  full: "Link used up",
};

export function linkFor(r: StoryRequest) {
  return `${window.location.origin}${r.path}`;
}

export function StoriesPage() {
  const { projectId = "" } = useParams();
  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.project(projectId),
  });
  const requests = useQuery({
    queryKey: ["story-requests", projectId],
    queryFn: () => storiesApi.list(projectId),
  });
  const [made, setMade] = useState<StoryRequest | null>(null);

  const waiting = (requests.data ?? []).flatMap((r) =>
    r.replies.filter((x) => x.status === "waiting").map((x) => ({ request: r, reply: x })),
  );

  return (
    <div className="mx-auto flex w-full max-w-[860px] flex-col gap-6 px-4 py-8 sm:px-12">
      <div>
        <Link to={`/projects/${projectId}`} className="text-sm">
          ← {project.data?.title ?? "Project"}
        </Link>
        <h1 className="m-0 mt-1 font-serif text-[34px] font-semibold">Stories from relatives</h1>
        <p className="m-0 mt-1 text-muted">
          Send a relative a few questions. They answer by speaking or typing, on a phone or
          computer, without an account. Nothing joins the archive until you&apos;ve looked at it.
        </p>
      </div>

      {requests.isError && (
        <p role="alert" className="m-0 text-warning">
          {(requests.error as Error).message}
        </p>
      )}

      {waiting.length > 0 && (
        <section className="flex flex-col gap-3" aria-labelledby="waiting">
          <h2 id="waiting" className="m-0 text-xl font-semibold">
            Waiting for you ({waiting.length})
          </h2>
          {waiting.map(({ request, reply }) => (
            <ReplyCard key={reply.id} projectId={projectId} request={request} reply={reply} />
          ))}
        </section>
      )}

      {made ? (
        <LinkReady request={made} onDone={() => setMade(null)} />
      ) : (
        <AskForm projectId={projectId} onMade={setMade} />
      )}

      {(requests.data?.length ?? 0) > 0 && (
        <section className="flex flex-col gap-3" aria-labelledby="sent">
          <h2 id="sent" className="m-0 text-xl font-semibold">
            Questions you&apos;ve sent
          </h2>
          {requests.data!.map((r) => (
            <RequestRow key={r.id} projectId={projectId} request={r} />
          ))}
        </section>
      )}
    </div>
  );
}

function AskForm({ projectId, onMade }: { projectId: string; onMade: (r: StoryRequest) => void }) {
  const qc = useQueryClient();
  const session = useSession();
  const suggestions = useQuery({ queryKey: ["story-questions"], queryFn: storiesApi.suggestions });
  const max = suggestions.data?.max ?? 5;
  const [relative, setRelative] = useState("");
  const [fromName, setFromName] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [questions, setQuestions] = useState<string[]>([""]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const from = fromName ?? session.data?.display ?? "";
  const filled = questions.filter((q) => q.trim());

  const add = (q: string) =>
    setQuestions((all) => {
      const blank = all.findIndex((x) => !x.trim());
      if (blank >= 0) return all.map((x, i) => (i === blank ? q : x));
      return all.length < max ? [...all, q] : all;
    });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await storiesApi.create(projectId, {
        relative,
        from_name: from,
        message,
        questions: filled,
      });
      await qc.invalidateQueries({ queryKey: ["story-requests", projectId] });
      setRelative("");
      setMessage("");
      setQuestions([""]);
      onMade(r);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className={card} aria-labelledby="ask">
      <h2 id="ask" className="m-0 text-xl font-semibold">
        Ask a relative
      </h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1">
          <span className="font-medium">Who it&apos;s for</span>
          <input
            value={relative}
            onChange={(e) => setRelative(e.target.value)}
            placeholder="Aunt Jean"
            maxLength={120}
            className="min-h-11 rounded-lg border border-control bg-surface px-3"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="font-medium">From (how they know you)</span>
          <input
            value={from}
            onChange={(e) => setFromName(e.target.value)}
            maxLength={120}
            className="min-h-11 rounded-lg border border-control bg-surface px-3"
          />
        </label>
      </div>
      <label className="flex flex-col gap-1">
        <span className="font-medium">A note to go with it (optional)</span>
        <textarea
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          rows={2}
          maxLength={1000}
          className="rounded-lg border border-control bg-surface p-2.5"
        />
      </label>
      <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
        <legend className="mb-1 font-medium">Questions (up to {max})</legend>
        {questions.map((q, i) => (
          <div key={i} className="flex gap-2">
            <input
              value={q}
              aria-label={`Question ${i + 1}`}
              onChange={(e) =>
                setQuestions((all) => all.map((x, j) => (j === i ? e.target.value : x)))
              }
              maxLength={300}
              className="min-h-11 flex-1 rounded-lg border border-control bg-surface px-3"
            />
            {questions.length > 1 && (
              <button
                type="button"
                aria-label={`Remove question ${i + 1}`}
                onClick={() => setQuestions((all) => all.filter((_, j) => j !== i))}
                className={button}
              >
                ✕
              </button>
            )}
          </div>
        ))}
        {questions.length < max && (
          <div>
            <button
              type="button"
              onClick={() => setQuestions((all) => [...all, ""])}
              className={button}
            >
              Add a question
            </button>
          </div>
        )}
      </fieldset>
      {suggestions.data && filled.length < max && (
        <div className="flex flex-col gap-1.5">
          <span className="text-sm text-muted">Ideas to start from:</span>
          <div className="flex flex-wrap gap-2">
            {suggestions.data.questions
              .filter((s) => !questions.includes(s))
              .map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => add(s)}
                  className="min-h-9 cursor-pointer rounded-full border border-line bg-tint px-3 text-left text-sm"
                >
                  + {s}
                </button>
              ))}
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="m-0 text-warning">
          {error}
        </p>
      )}
      <div>
        <button type="submit" disabled={busy} className={primary}>
          {busy ? "Making the link…" : "Make a link to send"}
        </button>
      </div>
    </form>
  );
}

function CopyLink({ request }: { request: StoryRequest }) {
  const [copied, setCopied] = useState(false);
  const url = linkFor(request);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <input
        readOnly
        value={url}
        aria-label={`Link for ${request.relative}`}
        onFocus={(e) => e.target.select()}
        className="min-h-11 min-w-0 flex-1 rounded-lg border border-control bg-tint px-3 text-sm"
      />
      <button
        type="button"
        className={button}
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(url);
            setCopied(true);
          } catch {
            setCopied(false);
          }
        }}
      >
        {copied ? "Copied" : "Copy link"}
      </button>
    </div>
  );
}

function LinkReady({ request, onDone }: { request: StoryRequest; onDone: () => void }) {
  const url = linkFor(request);
  const body = `${request.message ? `${request.message}\n\n` : ""}I've got a few questions about the family. You can answer by speaking or typing, here:\n${url}\n\n${request.from_name}`;
  return (
    <section className={`${card} border-accent`} aria-labelledby="ready">
      <h2 id="ready" className="m-0 text-xl font-semibold">
        Your link for {request.relative} is ready
      </h2>
      <p className="m-0">
        Send it to them yourself: by email, text or message. Anyone with the link can answer, so
        send it only to them. It works for 60 days, or until you turn it off.
      </p>
      <CopyLink request={request} />
      <div className="flex flex-wrap gap-2">
        <a
          href={`mailto:?subject=${encodeURIComponent("A few questions about the family")}&body=${encodeURIComponent(body)}`}
          className={`${button} flex items-center no-underline`}
        >
          Write an email
        </a>
        <button type="button" onClick={onDone} className={button}>
          Done
        </button>
      </div>
    </section>
  );
}

function RequestRow({ projectId, request: r }: { projectId: string; request: StoryRequest }) {
  const qc = useQueryClient();
  const [error, setError] = useState("");
  const accepted = r.replies.filter((x) => x.status === "accepted").length;
  return (
    <div className={card}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="m-0 text-lg font-semibold">For {r.relative}</h3>
        <span className="text-sm text-muted">
          {STATE_TEXT[r.state]} ·{" "}
          {r.replies.length === 1 ? "1 reply" : `${r.replies.length} replies`}
          {accepted > 0 && `, ${accepted} in the archive`}
        </span>
      </div>
      <ol className="m-0 pl-5 text-muted">
        {r.questions.map((q, i) => (
          <li key={i}>{q}</li>
        ))}
      </ol>
      {r.state === "open" && (
        <>
          <CopyLink request={r} />
          <div>
            <button
              type="button"
              className={button}
              onClick={async () => {
                try {
                  await storiesApi.close(r.id);
                  await qc.invalidateQueries({ queryKey: ["story-requests", projectId] });
                } catch (err) {
                  setError((err as Error).message);
                }
              }}
            >
              Turn off this link
            </button>
          </div>
        </>
      )}
      {error && (
        <p role="alert" className="m-0 text-warning">
          {error}
        </p>
      )}
    </div>
  );
}

function ReplyCard({
  projectId,
  request,
  reply,
}: {
  projectId: string;
  request: StoryRequest;
  reply: StoryReply;
}) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");

  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await fn();
      await qc.invalidateQueries({ queryKey: ["story-requests", projectId] });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
      setConfirming(false);
    }
  }

  return (
    <article className={`${card} border-accent`} aria-label={`Answers from ${reply.answered_by}`}>
      <div>
        <h3 className="m-0 text-lg font-semibold">Answers from {reply.answered_by}</h3>
        <p className="m-0 text-sm text-muted">
          To your questions for {request.relative}, sent{" "}
          {new Date(reply.created_at).toLocaleDateString("en-GB", {
            day: "numeric",
            month: "long",
            year: "numeric",
          })}
          . They gave their name themselves; check it&apos;s who you expect.
        </p>
      </div>
      {reply.answers.map((a) => (
        <div key={a.id} className="flex flex-col gap-1.5 border-t border-line pt-3">
          <div className="font-medium">
            {a.number}. {a.question}
          </div>
          {a.has_audio && (
            <audio
              controls
              preload="none"
              src={storiesApi.audioUrl(a.id)}
              aria-label={`Recording for question ${a.number}`}
              className="max-w-full"
            />
          )}
          {a.text && <p className="m-0 whitespace-pre-line">{a.text}</p>}
        </div>
      ))}
      {error && (
        <p role="alert" className="m-0 text-warning">
          {error}
        </p>
      )}
      {!confirming ? (
        <div className="flex flex-wrap gap-2 border-t border-line pt-3">
          <button
            type="button"
            disabled={busy}
            className={primary}
            onClick={() => act(() => storiesApi.accept(reply.id))}
          >
            {busy ? "Adding…" : "Add to the archive"}
          </button>
          <button
            type="button"
            disabled={busy}
            className={button}
            onClick={() => setConfirming(true)}
          >
            Decline…
          </button>
        </div>
      ) : (
        <div
          role="alertdialog"
          aria-label="Confirm declining these answers"
          className="flex flex-wrap items-center gap-3 rounded-lg border-2 border-warning bg-surface p-3.5"
        >
          <span className="flex-1">
            Delete these answers and recordings? They won&apos;t be kept anywhere. This can&apos;t
            be undone.
          </span>
          <button type="button" className={button} onClick={() => setConfirming(false)}>
            Keep them
          </button>
          <button
            type="button"
            disabled={busy}
            className="min-h-11 cursor-pointer rounded-lg bg-warning px-4 font-semibold text-white"
            onClick={() => act(() => storiesApi.decline(reply.id))}
          >
            Delete them
          </button>
        </div>
      )}
    </article>
  );
}
