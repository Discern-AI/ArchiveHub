/** Forums (SPEC §3.4): rules first, then categories, threads and replies. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { connectApi, type ForumPost, type ForumsHome } from "../../lib/connect";
import {
  Card,
  errorText,
  input,
  linkButton,
  Page,
  primary,
  ReportButton,
  secondary,
  textarea,
  when,
} from "./ui";

/** Moderators give a reason for every action; cancelling does nothing. */
function askReason(action: string, what: string): string | null {
  const reason = window.prompt(`Reason to ${action} this ${what} (recorded in the log)`);
  return reason && reason.trim() ? reason.trim() : null;
}

function useForums() {
  return useQuery({ queryKey: ["forums"], queryFn: connectApi.forums });
}

/** The rules, and the name people will see. Needed once before posting. */
export function RulesForm({ home }: { home: ForumsHome }) {
  const qc = useQueryClient();
  const [name, setName] = useState(home.public_name);
  const [agree, setAgree] = useState(false);
  const accept = useMutation({
    mutationFn: () => connectApi.acceptRules(name),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["forums"] }),
  });
  return (
    <Card label="Forum rules">
      <h2 className="m-0 text-lg font-semibold">Before you post</h2>
      <ol className="m-0 flex flex-col gap-1 pl-5">
        {home.rules.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ol>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          accept.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Your public name
          <input
            className={input}
            value={name}
            maxLength={60}
            onChange={(e) => setName(e.target.value)}
          />
          <span className="font-normal text-muted">
            Shown next to your posts. Your email address is never shown.
          </span>
        </label>
        <label className="flex items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            className="size-5"
            checked={agree}
            onChange={(e) => setAgree(e.target.checked)}
          />
          I've read the rules and will follow them
        </label>
        {accept.isError && <p className="m-0 text-warning">{errorText(accept.error)}</p>}
        <div>
          <button type="submit" className={primary} disabled={!agree || accept.isPending}>
            Accept and continue
          </button>
        </div>
      </form>
    </Card>
  );
}

export function ForumsPage() {
  const home = useForums();
  if (home.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (home.isError) return <p className="p-8 text-warning">{errorText(home.error)}</p>;
  const h = home.data;
  return (
    <Page
      title="Forums"
      intro="Ask questions, share what you've found and help others. Posts are public to ArchiveHub members."
    >
      <div className="flex flex-wrap gap-3 text-sm">
        <Link to="/directory">Find a historian or service</Link>
        {h.moderator && <Link to="/moderation">Moderation</Link>}
      </div>
      {h.suspended_until && (
        <p className="m-0 text-warning">
          Your posting is paused until {when(h.suspended_until)}. You can still read.
        </p>
      )}
      {!h.rules_accepted && <RulesForm home={h} />}
      <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2">
        {h.categories.map((c) => (
          <li key={c.slug} className="rounded-lg border border-line bg-surface p-4">
            <Link to={`/forums/${c.slug}`} className="font-semibold">
              {c.name}
            </Link>
            <p className="m-0 text-sm text-muted">{c.description}</p>
            <p className="m-0 text-sm">
              {c.threads} {c.threads === 1 ? "thread" : "threads"}
            </p>
          </li>
        ))}
      </ul>
    </Page>
  );
}

function NewThread({ slug }: { slug: string }) {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const start = useMutation({
    mutationFn: () => connectApi.startThread(slug, title, body),
    onSuccess: (t) => navigate(`/forums/threads/${t.id}`),
  });
  return (
    <Card label="Start a thread">
      <h2 className="m-0 text-lg font-semibold">Start a thread</h2>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          start.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Title
          <input
            className={input}
            value={title}
            maxLength={200}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Your post
          <textarea className={textarea} value={body} onChange={(e) => setBody(e.target.value)} />
          <span className="font-normal text-muted">
            Say how you know things, and leave out details of people who may be living.
          </span>
        </label>
        {start.isError && <p className="m-0 text-warning">{errorText(start.error)}</p>}
        <div>
          <button type="submit" className={primary} disabled={start.isPending}>
            Post thread
          </button>
        </div>
      </form>
    </Card>
  );
}

export function CategoryPage() {
  const { slug = "" } = useParams();
  const [page, setPage] = useState(1);
  const home = useForums();
  const cat = useQuery({
    queryKey: ["forum", slug, page],
    queryFn: () => connectApi.category(slug, page),
  });
  if (cat.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (cat.isError) return <p className="p-8 text-warning">{errorText(cat.error)}</p>;
  const c = cat.data;
  return (
    <Page title={c.category.name} intro={c.category.description}>
      <Link to="/forums" className="text-sm">
        ← All forums
      </Link>
      {c.threads.length === 0 ? (
        <p className="m-0 text-muted">No threads yet. Start the first one.</p>
      ) : (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {c.threads.map((t) => (
            <li key={t.id} className="rounded-lg border border-line bg-surface p-3">
              <Link to={`/forums/threads/${t.id}`} className="font-medium">
                {t.title}
              </Link>
              <p className="m-0 text-sm text-muted">
                {t.author} · {t.posts} {t.posts === 1 ? "post" : "posts"} · last post{" "}
                {when(t.last_post_at)}
                {t.locked && " · Locked"}
              </p>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        {page > 1 && (
          <button type="button" className={secondary} onClick={() => setPage(page - 1)}>
            Newer
          </button>
        )}
        {c.next_page && (
          <button type="button" className={secondary} onClick={() => setPage(page + 1)}>
            Older
          </button>
        )}
      </div>
      {home.data &&
        (home.data.rules_accepted ? <NewThread slug={slug} /> : <RulesForm home={home.data} />)}
    </Page>
  );
}

function Post({ p, threadId, moderator }: { p: ForumPost; threadId: string; moderator: boolean }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(p.body);
  const refresh = () => qc.invalidateQueries({ queryKey: ["thread", threadId] });
  const save = useMutation({
    mutationFn: () => connectApi.editPost(p.id, text),
    onSuccess: () => {
      setEditing(false);
      refresh();
    },
  });
  const withdraw = useMutation({
    mutationFn: () => connectApi.withdrawPost(p.id),
    onSuccess: refresh,
  });
  const block = useMutation({
    mutationFn: () => connectApi.block(p.author_id ?? ""),
    onSuccess: () => {
      refresh();
      qc.invalidateQueries({ queryKey: ["blocks"] });
    },
  });
  const moderate = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason: string }) =>
      connectApi.moderate("post", p.id, action, reason),
    onSuccess: refresh,
  });

  return (
    <li
      id={`post-${p.id}`}
      className="flex flex-col gap-1 rounded-lg border border-line bg-surface p-3"
    >
      <p className="m-0 text-sm text-muted">
        <span className="font-semibold text-ink">{p.author}</span> · {when(p.created_at)}
        {p.edited && " · edited"}
      </p>
      {p.from_blocked ? (
        <p className="m-0 text-muted italic">A post from someone you've blocked.</p>
      ) : p.hidden && !p.body ? (
        <p className="m-0 text-muted italic">{p.hidden_note}</p>
      ) : editing ? (
        <form
          className="flex flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <label className="sr-only" htmlFor={`edit-${p.id}`}>
            Edit your post
          </label>
          <textarea
            id={`edit-${p.id}`}
            className={textarea}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          {save.isError && <p className="m-0 text-warning">{errorText(save.error)}</p>}
          <div className="flex gap-2">
            <button type="submit" className={primary}>
              Save
            </button>
            <button type="button" className={secondary} onClick={() => setEditing(false)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          {p.hidden && <p className="m-0 text-sm text-warning">{p.hidden_note}</p>}
          <p className="m-0 whitespace-pre-wrap">{p.body}</p>
        </>
      )}
      {!editing && (
        <div className="flex flex-wrap gap-3">
          {p.mine && !p.hidden && (
            <>
              <button type="button" className={linkButton} onClick={() => setEditing(true)}>
                Edit
              </button>
              <button
                type="button"
                className={linkButton}
                onClick={() => {
                  if (window.confirm("Take this post down? Its place stays in the thread."))
                    withdraw.mutate();
                }}
              >
                Take down
              </button>
            </>
          )}
          {!p.mine && !p.from_blocked && !p.hidden && <ReportButton kind="post" id={p.id} />}
          {!p.mine && p.author_id && !p.from_blocked && (
            <button
              type="button"
              className={linkButton}
              onClick={() => {
                if (
                  window.confirm(
                    `Block ${p.author}? You won't see their posts and neither of you can contact the other.`,
                  )
                )
                  block.mutate();
              }}
            >
              Block {p.author}
            </button>
          )}
          {moderator && (
            <button
              type="button"
              className={linkButton}
              onClick={() => {
                const action = p.hidden ? "restore" : "hide";
                const reason = askReason(action, "post");
                if (reason) moderate.mutate({ action, reason });
              }}
            >
              {p.hidden ? "Restore (moderator)" : "Hide (moderator)"}
            </button>
          )}
        </div>
      )}
    </li>
  );
}

export function ThreadPage() {
  const { threadId = "" } = useParams();
  const qc = useQueryClient();
  const home = useForums();
  const thread = useQuery({
    queryKey: ["thread", threadId],
    queryFn: () => connectApi.thread(threadId),
  });
  const [body, setBody] = useState("");
  const reply = useMutation({
    mutationFn: () => connectApi.reply(threadId, body),
    onSuccess: () => {
      setBody("");
      qc.invalidateQueries({ queryKey: ["thread", threadId] });
    },
  });
  const moderate = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason: string }) =>
      connectApi.moderate("thread", threadId, action, reason),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["thread", threadId] }),
  });
  if (thread.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (thread.isError) return <p className="p-8 text-warning">{errorText(thread.error)}</p>;
  const t = thread.data;
  const moderator = !!home.data?.moderator;
  return (
    <Page title={t.title}>
      <p className="m-0 text-sm">
        <Link to={`/forums/${t.category}`}>← {t.category_name}</Link>
        {t.locked && <span className="ml-3 text-muted">Locked: no new replies.</span>}
      </p>
      <div className="flex flex-wrap gap-3">
        {!t.hidden && <ReportButton kind="thread" id={t.id} />}
        {moderator && (
          <>
            <button
              type="button"
              className={linkButton}
              onClick={() => {
                const action = t.locked ? "unlock" : "lock";
                const reason = askReason(action, "thread");
                if (reason) moderate.mutate({ action, reason });
              }}
            >
              {t.locked ? "Unlock (moderator)" : "Lock (moderator)"}
            </button>
            <button
              type="button"
              className={linkButton}
              onClick={() => {
                const action = t.hidden ? "restore" : "hide";
                const reason = askReason(action, "thread");
                if (reason) moderate.mutate({ action, reason });
              }}
            >
              {t.hidden ? "Restore thread (moderator)" : "Hide thread (moderator)"}
            </button>
          </>
        )}
      </div>
      {moderate.isError && <p className="m-0 text-warning">{errorText(moderate.error)}</p>}
      <ol className="m-0 flex list-none flex-col gap-3 p-0">
        {t.posts.map((p) => (
          <Post key={p.id} p={p} threadId={t.id} moderator={moderator} />
        ))}
      </ol>
      {t.can_reply && home.data && !home.data.rules_accepted && <RulesForm home={home.data} />}
      {t.can_reply && home.data?.rules_accepted && (
        <form
          aria-label="Reply"
          className="flex flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            reply.mutate();
          }}
        >
          <label className="flex flex-col gap-1 text-sm font-medium">
            Your reply
            <textarea className={textarea} value={body} onChange={(e) => setBody(e.target.value)} />
          </label>
          {reply.isError && <p className="m-0 text-warning">{errorText(reply.error)}</p>}
          <div>
            <button type="submit" className={primary} disabled={!body.trim() || reply.isPending}>
              Post reply
            </button>
          </div>
        </form>
      )}
    </Page>
  );
}
