/** Pieces shared by the community pages: votes, post cards, sorting, flairs. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import {
  ago,
  communitiesApi,
  SORT_LABELS,
  SPAN_LABELS,
  type Flair,
  type FlairColour,
  type PostSummary,
  type Sort,
  type Span,
} from "../../lib/communities";
import { connectApi } from "../../lib/connect";
import { errorText, input, linkButton } from "../connect/ui";

export function useForums() {
  return useQuery({ queryKey: ["forums"], queryFn: connectApi.forums });
}

/** Dark text on a pale tint: readable for every colour. */
const FLAIR_STYLE: Record<FlairColour, { background: string; color: string }> = {
  green: { background: "#dcefe4", color: "#14432f" },
  blue: { background: "#dde8f6", color: "#173b66" },
  plum: { background: "#eee2f3", color: "#4d2560" },
  rust: { background: "#f7e3d8", color: "#6b2a0b" },
  gold: { background: "#f6edc9", color: "#5a4300" },
  grey: { background: "#e6e9e8", color: "#2e3a37" },
};

export function FlairChip({ flair }: { flair: Flair }) {
  return (
    <span
      className="inline-block rounded-full px-2 py-0.5 text-xs font-semibold"
      style={FLAIR_STYLE[flair.colour] ?? FLAIR_STYLE.grey}
    >
      {flair.name}
    </span>
  );
}

/** Up and down arrows with the score between. Votes on your own words are switched off. */
export function VoteBox({
  kind,
  id,
  score,
  vote,
  disabled,
  row,
  onChange,
}: {
  kind: "thread" | "post";
  id: string;
  score: number;
  vote: -1 | 0 | 1;
  disabled?: boolean;
  row?: boolean;
  onChange?: (score: number, vote: -1 | 0 | 1) => void;
}) {
  const [state, setState] = useState({ score, vote });
  const [seen, setSeen] = useState({ score, vote });
  if (seen.score !== score || seen.vote !== vote) {
    setSeen({ score, vote });
    setState({ score, vote });
  }
  const cast = useMutation({
    mutationFn: (value: -1 | 0 | 1) => communitiesApi.vote(kind, id, value),
    onMutate: (value) => {
      const before = state;
      setState({ score: before.score - before.vote + value, vote: value });
      return before;
    },
    onError: (_e, _v, before) => before && setState(before),
    onSuccess: (r) => {
      setState({ score: r.score, vote: r.vote });
      onChange?.(r.score, r.vote);
    },
  });
  const press = (v: 1 | -1) => cast.mutate(state.vote === v ? 0 : v);
  const what = kind === "thread" ? "post" : "comment";
  const btn =
    "flex size-8 cursor-pointer items-center justify-center rounded border-0 bg-transparent text-lg leading-none hover:bg-tint disabled:cursor-default disabled:opacity-40";
  return (
    <div
      className={`flex items-center ${row ? "flex-row gap-1" : "flex-col"}`}
      aria-label={`Votes for this ${what}`}
      role="group"
    >
      <button
        type="button"
        className={`${btn} ${state.vote === 1 ? "text-accent" : "text-muted"}`}
        aria-label="Vote up"
        aria-pressed={state.vote === 1}
        disabled={disabled || cast.isPending}
        title={disabled ? "You can't vote on your own words" : "Vote up"}
        onClick={() => press(1)}
      >
        ▲
      </button>
      <span
        className={`min-w-6 text-center text-sm font-semibold ${state.vote === 1 ? "text-accent" : state.vote === -1 ? "text-warning" : ""}`}
        aria-label={`Score ${state.score}`}
      >
        {state.score}
      </span>
      <button
        type="button"
        className={`${btn} ${state.vote === -1 ? "text-warning" : "text-muted"}`}
        aria-label="Vote down"
        aria-pressed={state.vote === -1}
        disabled={disabled || cast.isPending}
        title={disabled ? "You can't vote on your own words" : "Vote down"}
        onClick={() => press(-1)}
      >
        ▼
      </button>
    </div>
  );
}

export function SaveButton({ id, saved }: { id: string; saved: boolean }) {
  const qc = useQueryClient();
  const [on, setOn] = useState(saved);
  const toggle = useMutation({
    mutationFn: () => (on ? communitiesApi.unsave(id) : communitiesApi.save(id)),
    onSuccess: (r) => {
      setOn(r.saved);
      qc.invalidateQueries({ queryKey: ["saved"] });
    },
  });
  return (
    <button
      type="button"
      className={linkButton}
      aria-pressed={on}
      disabled={toggle.isPending}
      onClick={() => toggle.mutate()}
    >
      {on ? "Saved" : "Save"}
    </button>
  );
}

export function SortBar({
  sort,
  span,
  onSort,
  onSpan,
}: {
  sort: Sort;
  span: Span;
  onSort: (s: Sort) => void;
  onSpan: (t: Span) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Sort posts">
      {(Object.keys(SORT_LABELS) as Sort[]).map((s) => (
        <button
          key={s}
          type="button"
          aria-pressed={sort === s}
          onClick={() => onSort(s)}
          className={`min-h-9 cursor-pointer rounded-full border px-3 text-sm ${sort === s ? "border-accent bg-accent font-semibold text-white" : "border-line bg-surface"}`}
        >
          {SORT_LABELS[s]}
        </button>
      ))}
      {sort === "top" && (
        <select
          aria-label="From"
          className={`${input} min-h-9 text-sm`}
          value={span}
          onChange={(e) => onSpan(e.target.value as Span)}
        >
          {(Object.keys(SPAN_LABELS) as Span[]).map((t) => (
            <option key={t} value={t}>
              {SPAN_LABELS[t]}
            </option>
          ))}
        </select>
      )}
    </div>
  );
}

export function Byline({
  post,
  showCommunity,
}: {
  post: Pick<PostSummary, "community" | "community_name" | "author" | "author_id" | "created_at">;
  showCommunity: boolean;
}) {
  return (
    <p className="m-0 flex flex-wrap gap-x-1 text-xs text-muted">
      {showCommunity && (
        <>
          <Link to={`/forums/${post.community}`} className="font-semibold text-ink">
            {post.community_name}
          </Link>
          <span aria-hidden>·</span>
        </>
      )}
      <span>
        Posted by{" "}
        {post.author_id ? (
          <Link to={`/forums/u/${post.author_id}`} className="text-muted">
            {post.author}
          </Link>
        ) : (
          post.author
        )}
      </span>
      <span aria-hidden>·</span>
      <time dateTime={post.created_at}>{ago(post.created_at)}</time>
    </p>
  );
}

/** One post in a list: votes on the left, the post on the right. */
export function PostCard({ post, showCommunity }: { post: PostSummary; showCommunity: boolean }) {
  const to = `/forums/threads/${post.id}`;
  return (
    <li className="flex gap-2 rounded-lg border border-line bg-surface p-2 sm:gap-3 sm:p-3">
      <VoteBox
        kind="thread"
        id={post.id}
        score={post.score}
        vote={post.vote}
        disabled={post.mine || post.hidden}
      />
      <article className="flex min-w-0 flex-1 flex-col gap-1">
        <Byline post={post} showCommunity={showCommunity} />
        <h3 className="m-0 text-base leading-snug font-semibold">
          {post.pinned && <span className="mr-1 text-xs font-semibold text-accent">Pinned</span>}
          {post.flair && (
            <span className="mr-1 align-middle">
              <FlairChip flair={post.flair} />
            </span>
          )}
          <Link to={to} className="text-ink no-underline hover:underline">
            {post.title}
          </Link>
          {post.link_host && (
            <a
              href={post.link_url}
              target="_blank"
              rel="noopener noreferrer nofollow ugc"
              className="ml-1 text-xs font-normal text-muted"
            >
              ({post.link_host} ↗)
            </a>
          )}
        </h3>
        {post.hidden && <p className="m-0 text-sm text-warning">{post.hidden_note}</p>}
        {post.media_url && post.media_kind === "image" && (
          <Link to={to} className="block max-w-md">
            <img
              src={post.media_url}
              alt=""
              loading="lazy"
              className="max-h-80 w-auto max-w-full rounded border border-line-soft"
            />
          </Link>
        )}
        {post.media_url && post.media_kind === "video" && (
          <p className="m-0 text-sm text-muted">Video</p>
        )}
        {post.excerpt && (
          <p className="m-0 line-clamp-3 text-sm whitespace-pre-wrap text-muted">{post.excerpt}</p>
        )}
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <Link to={to} className="text-muted">
            {post.comments} {post.comments === 1 ? "comment" : "comments"}
          </Link>
          <SaveButton id={post.id} saved={post.saved} />
          {post.locked && <span className="text-xs text-muted">Locked</span>}
        </div>
      </article>
    </li>
  );
}

export function PostList({
  posts,
  showCommunity,
  empty,
}: {
  posts: PostSummary[];
  showCommunity: boolean;
  empty: string;
}) {
  if (posts.length === 0) return <p className="m-0 text-muted">{empty}</p>;
  return (
    <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Posts">
      {posts.map((p) => (
        <PostCard key={p.id} post={p} showCommunity={showCommunity} />
      ))}
    </ul>
  );
}

export function Pager({
  page,
  next,
  onPage,
}: {
  page: number;
  next: number | null;
  onPage: (n: number) => void;
}) {
  if (page === 1 && !next) return null;
  const btn = "min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3";
  return (
    <div className="flex gap-2">
      {page > 1 && (
        <button type="button" className={btn} onClick={() => onPage(page - 1)}>
          Previous page
        </button>
      )}
      {next && (
        <button type="button" className={btn} onClick={() => onPage(next)}>
          Next page
        </button>
      )}
    </div>
  );
}

export function Loading() {
  return <p className="p-8 text-muted">Loading…</p>;
}

export function Failed({ error }: { error: unknown }) {
  return <p className="p-8 text-warning">{errorText(error)}</p>;
}

/** Moderators give a reason for every action; cancelling does nothing. */
export function askReason(action: string, what: string): string | null {
  const reason = window.prompt(`Reason to ${action} this ${what} (recorded in the log)`);
  return reason && reason.trim() ? reason.trim() : null;
}
