/** A post and its threaded comments. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import {
  ago,
  communitiesApi,
  RIGHTS_LABELS,
  type Comment,
  type CommentSort,
  type PostDetail,
} from "../../lib/communities";
import { connectApi } from "../../lib/connect";
import { RulesForm } from "../connect/Forums";
import {
  errorText,
  input,
  linkButton,
  primary,
  ReportButton,
  secondary,
  textarea,
} from "../connect/ui";
import { askReason, Failed, FlairChip, Loading, SaveButton, useForums, VoteBox } from "./parts";

const COMMENT_SORTS: Record<CommentSort, string> = {
  best: "Best",
  top: "Top",
  new: "Newest",
  old: "Oldest",
};

/** Deeper than this, replies carry on without more indenting, so phones stay readable. */
const MAX_INDENT = 5;

function CommentForm({
  label,
  onSend,
  onCancel,
  initial = "",
  submit,
}: {
  label: string;
  onSend: (body: string) => Promise<unknown>;
  onCancel?: () => void;
  initial?: string;
  submit: string;
}) {
  const [body, setBody] = useState(initial);
  const send = useMutation({
    mutationFn: () => onSend(body),
    onSuccess: () => setBody(""),
  });
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        send.mutate();
      }}
    >
      <label className="flex flex-col gap-1 text-sm font-medium">
        {label}
        <textarea
          className={textarea}
          value={body}
          maxLength={10000}
          onChange={(e) => setBody(e.target.value)}
        />
      </label>
      {send.isError && <p className="m-0 text-warning">{errorText(send.error)}</p>}
      <div className="flex gap-2">
        <button type="submit" className={primary} disabled={!body.trim() || send.isPending}>
          {submit}
        </button>
        {onCancel && (
          <button type="button" className={secondary} onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

function CommentItem({ c, post, canReply }: { c: Comment; post: PostDetail; canReply: boolean }) {
  const qc = useQueryClient();
  const [collapsed, setCollapsed] = useState(false);
  const [mode, setMode] = useState<"" | "reply" | "edit">("");
  const refresh = () => qc.invalidateQueries({ queryKey: ["post", post.id] });
  const withdraw = useMutation({
    mutationFn: () => communitiesApi.withdrawComment(c.id),
    onSuccess: refresh,
  });
  const block = useMutation({
    mutationFn: () => connectApi.block(c.author_id ?? ""),
    onSuccess: () => {
      refresh();
      qc.invalidateQueries({ queryKey: ["blocks"] });
    },
  });
  const moderate = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason: string }) =>
      communitiesApi.moderate(post.community, "post", c.id, action, reason),
    onSuccess: refresh,
  });
  const gone = c.from_blocked || (c.hidden && !c.body);
  const count = (x: Comment): number => x.replies.reduce((n, r) => n + 1 + count(r), 0);
  const indent = c.depth < MAX_INDENT;
  return (
    <li id={`comment-${c.id}`} className="flex flex-col gap-1">
      <div className="flex items-center gap-2 text-xs text-muted">
        <button
          type="button"
          className="flex size-6 cursor-pointer items-center justify-center rounded border border-line bg-surface p-0 text-xs"
          aria-expanded={!collapsed}
          aria-label={collapsed ? `Show comment by ${c.author}` : `Hide comment by ${c.author}`}
          onClick={() => setCollapsed(!collapsed)}
        >
          {collapsed ? "+" : "−"}
        </button>
        {c.author_id ? (
          <Link to={`/forums/u/${c.author_id}`} className="font-semibold text-ink">
            {c.author}
          </Link>
        ) : (
          <span className="font-semibold text-ink">{c.author}</span>
        )}
        {c.is_op && (
          <span className="rounded bg-tint px-1 font-semibold text-accent" title="Wrote the post">
            OP
          </span>
        )}
        <span aria-hidden>·</span>
        <time dateTime={c.created_at}>{ago(c.created_at)}</time>
        {c.edited && <span>· edited</span>}
        {collapsed && (
          <span>
            · {c.score} {Math.abs(c.score) === 1 ? "point" : "points"}
            {c.replies.length > 0 && ` · ${count(c)} more ${count(c) === 1 ? "reply" : "replies"}`}
          </span>
        )}
      </div>
      {!collapsed && (
        <div className="ml-3 flex flex-col gap-1 border-l-2 border-line-soft pl-3">
          {c.from_blocked ? (
            <p className="m-0 text-sm text-muted italic">A comment from someone you've blocked.</p>
          ) : c.hidden && !c.body ? (
            <p className="m-0 text-sm text-muted italic">{c.hidden_note}</p>
          ) : mode === "edit" ? (
            <CommentForm
              label="Edit your comment"
              initial={c.body}
              submit="Save"
              onCancel={() => setMode("")}
              onSend={async (body) => {
                await communitiesApi.editComment(c.id, body);
                setMode("");
                await refresh();
              }}
            />
          ) : (
            <>
              {c.hidden && <p className="m-0 text-sm text-warning">{c.hidden_note}</p>}
              <p className="m-0 text-[15px] whitespace-pre-wrap">{c.body}</p>
            </>
          )}
          {mode !== "edit" && (
            <div className="flex flex-wrap items-center gap-3">
              <VoteBox
                kind="post"
                id={c.id}
                score={c.score}
                vote={c.vote}
                disabled={c.mine || gone}
                row
              />
              {canReply && !gone && (
                <button type="button" className={linkButton} onClick={() => setMode("reply")}>
                  Reply
                </button>
              )}
              {c.mine && !c.hidden && (
                <>
                  <button type="button" className={linkButton} onClick={() => setMode("edit")}>
                    Edit
                  </button>
                  <button
                    type="button"
                    className={linkButton}
                    onClick={() => {
                      if (window.confirm("Take this comment down? Replies to it stay."))
                        withdraw.mutate();
                    }}
                  >
                    Take down
                  </button>
                </>
              )}
              {!c.mine && !gone && <ReportButton kind="post" id={c.id} />}
              {!c.mine && c.author_id && !c.from_blocked && (
                <button
                  type="button"
                  className={linkButton}
                  onClick={() => {
                    if (
                      window.confirm(
                        `Block ${c.author}? You won't see their posts and neither of you can contact the other.`,
                      )
                    )
                      block.mutate();
                  }}
                >
                  Block
                </button>
              )}
              {post.can_moderate && !c.from_blocked && (
                <button
                  type="button"
                  className={linkButton}
                  onClick={() => {
                    const action = c.hidden ? "restore" : "hide";
                    const reason = askReason(action, "comment");
                    if (reason) moderate.mutate({ action, reason });
                  }}
                >
                  {c.hidden ? "Restore (moderator)" : "Hide (moderator)"}
                </button>
              )}
            </div>
          )}
          {moderate.isError && <p className="m-0 text-warning">{errorText(moderate.error)}</p>}
          {mode === "reply" && (
            <CommentForm
              label={`Reply to ${c.author}`}
              submit="Post reply"
              onCancel={() => setMode("")}
              onSend={async (body) => {
                await communitiesApi.comment(post.id, body, c.id);
                setMode("");
                await refresh();
              }}
            />
          )}
          {c.replies.length > 0 && (
            <ol
              className={`m-0 flex list-none flex-col gap-3 p-0 ${indent ? "" : "-ml-3 border-l-0"}`}
            >
              {c.replies.map((r) => (
                <CommentItem key={r.id} c={r} post={post} canReply={canReply} />
              ))}
            </ol>
          )}
        </div>
      )}
    </li>
  );
}

function PostBody({ p }: { p: PostDetail }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: ["post", p.id] });
  const withdraw = useMutation({
    mutationFn: () => communitiesApi.withdrawPost(p.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["feed"] });
      navigate(`/forums/${p.community}`);
    },
  });
  const block = useMutation({
    mutationFn: () => connectApi.block(p.author_id ?? ""),
    onSuccess: () => navigate("/forums"),
  });
  const moderate = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason: string }) =>
      communitiesApi.moderate(p.community, "thread", p.id, action, reason),
    onSuccess: refresh,
  });
  const mod = (action: string, label: string) => (
    <button
      type="button"
      className={linkButton}
      onClick={() => {
        const reason = askReason(action, "post");
        if (reason) moderate.mutate({ action, reason });
      }}
    >
      {label}
    </button>
  );
  return (
    <article className="flex gap-2 rounded-lg border border-line bg-surface p-3 sm:gap-3 sm:p-4">
      <VoteBox
        kind="thread"
        id={p.id}
        score={p.score}
        vote={p.vote}
        disabled={p.mine || p.hidden}
      />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <p className="m-0 flex flex-wrap gap-x-1 text-xs text-muted">
          <Link to={`/forums/${p.community}`} className="font-semibold text-ink">
            {p.community_name}
          </Link>
          <span aria-hidden>·</span>
          <span>
            Posted by{" "}
            {p.author_id ? <Link to={`/forums/u/${p.author_id}`}>{p.author}</Link> : p.author}
          </span>
          <span aria-hidden>·</span>
          <time dateTime={p.created_at}>{ago(p.created_at)}</time>
          {p.edited && <span>· edited</span>}
        </p>
        <h1 className="m-0 font-serif text-2xl leading-tight font-semibold">
          {p.flair && (
            <span className="mr-2 align-middle">
              <FlairChip flair={p.flair} />
            </span>
          )}
          {p.title}
        </h1>
        <p className="m-0 flex flex-wrap gap-2 text-xs text-muted">
          {p.pinned && <span className="font-semibold text-accent">Pinned by the moderators</span>}
          {p.locked && <span>Locked: no new comments.</span>}
        </p>
        {p.hidden && <p className="m-0 text-sm text-warning">{p.hidden_note}</p>}
        {p.link_url && (
          <a
            href={p.link_url}
            target="_blank"
            rel="noopener noreferrer nofollow ugc"
            className="break-all"
          >
            {p.link_host} ↗
          </a>
        )}
        {p.media_url && p.media_kind === "image" && (
          <figure className="m-0 flex flex-col gap-1">
            <img
              src={p.media_url}
              alt={p.title}
              className="max-h-[70vh] w-auto max-w-full self-start rounded border border-line-soft"
            />
            {(p.media_credit || p.media_rights) && (
              <figcaption className="text-xs text-muted">
                {p.media_credit || (p.media_rights ? RIGHTS_LABELS[p.media_rights] : "")}
              </figcaption>
            )}
          </figure>
        )}
        {p.media_url && p.media_kind === "video" && (
          <figure className="m-0 flex flex-col gap-1">
            <video
              src={p.media_url}
              controls
              preload="metadata"
              className="max-h-[70vh] max-w-full rounded"
            >
              <track kind="captions" />
            </video>
            {p.media_credit && (
              <figcaption className="text-xs text-muted">{p.media_credit}</figcaption>
            )}
          </figure>
        )}
        {editing ? (
          <CommentForm
            label="Edit your post"
            initial={p.body}
            submit="Save"
            onCancel={() => setEditing(false)}
            onSend={async (body) => {
              await communitiesApi.editPost(p.id, { body });
              setEditing(false);
              await refresh();
            }}
          />
        ) : (
          p.body && <div className="text-[15px] whitespace-pre-wrap">{p.body}</div>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm text-muted">
            {p.comments} {p.comments === 1 ? "comment" : "comments"}
          </span>
          <SaveButton id={p.id} saved={p.saved} />
          {p.mine && !p.hidden && (
            <>
              {!editing && (
                <button type="button" className={linkButton} onClick={() => setEditing(true)}>
                  Edit
                </button>
              )}
              <button
                type="button"
                className={linkButton}
                onClick={() => {
                  if (
                    window.confirm("Take this post down? No one else will see it or its comments.")
                  )
                    withdraw.mutate();
                }}
              >
                Take down
              </button>
            </>
          )}
          {!p.mine && !p.hidden && <ReportButton kind="thread" id={p.id} />}
          {!p.mine && p.author_id && (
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
          {p.can_moderate && (
            <>
              {mod(p.pinned ? "unpin" : "pin", p.pinned ? "Unpin" : "Pin")}
              {mod(p.locked ? "unlock" : "lock", p.locked ? "Unlock" : "Lock")}
              {mod(p.hidden ? "restore" : "hide", p.hidden ? "Restore post" : "Hide post")}
            </>
          )}
        </div>
        {(moderate.isError || withdraw.isError) && (
          <p className="m-0 text-warning">{errorText(moderate.error ?? withdraw.error)}</p>
        )}
      </div>
    </article>
  );
}

export function PostPage() {
  const { threadId = "" } = useParams();
  const qc = useQueryClient();
  const home = useForums();
  const [sort, setSort] = useState<CommentSort>("best");
  const post = useQuery({
    queryKey: ["post", threadId, sort],
    queryFn: () => communitiesApi.post(threadId, sort),
  });
  const { hash } = useLocation();
  const loaded = post.isSuccess;
  useEffect(() => {
    // Links from replies and reports point at one comment: show it once the comments load.
    if (loaded && hash.startsWith("#comment-"))
      document.getElementById(hash.slice(1))?.scrollIntoView({ block: "center" });
  }, [loaded, hash]);
  if (post.isPending) return <Loading />;
  if (post.isError) return <Failed error={post.error} />;
  const p = post.data;
  const accepted = !!home.data?.rules_accepted;
  const canReply = p.can_comment && accepted;
  return (
    <div className="mx-auto flex w-full max-w-[900px] flex-col gap-4 px-3 py-6 sm:px-8">
      <p className="m-0 text-sm">
        <Link to={`/forums/${p.community}`}>← {p.community_name}</Link>
      </p>
      <PostBody p={p} />
      {p.can_comment && home.data && !accepted && <RulesForm home={home.data} />}
      {canReply && (
        <CommentForm
          label="Add a comment"
          submit="Comment"
          onSend={async (body) => {
            await communitiesApi.comment(p.id, body);
            await qc.invalidateQueries({ queryKey: ["post", p.id] });
          }}
        />
      )}
      {!p.can_comment && !p.hidden && (
        <p className="m-0 text-sm text-muted">
          {p.locked ? "This post is locked: no new comments." : "You can't comment here."}
        </p>
      )}
      <section aria-label="Comments" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="m-0 text-lg font-semibold">Comments</h2>
          <label className="ml-auto flex items-center gap-2 text-sm">
            Sort by
            <select
              className={`${input} min-h-9`}
              value={sort}
              onChange={(e) => setSort(e.target.value as CommentSort)}
            >
              {(Object.keys(COMMENT_SORTS) as CommentSort[]).map((s) => (
                <option key={s} value={s}>
                  {COMMENT_SORTS[s]}
                </option>
              ))}
            </select>
          </label>
        </div>
        {p.comment_list.length === 0 ? (
          <p className="m-0 text-muted">No comments yet.</p>
        ) : (
          <ol className="m-0 flex list-none flex-col gap-4 p-0">
            {p.comment_list.map((c) => (
              <CommentItem key={c.id} c={c} post={p} canReply={canReply} />
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
