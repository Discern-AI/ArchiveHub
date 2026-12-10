/** Saved posts, replies to you, and a member's forum profile. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { ago, communitiesApi } from "../../lib/communities";
import { connectApi } from "../../lib/connect";
import { Page, secondary } from "../connect/ui";
import { Failed, Loading, Pager, PostList } from "./parts";

export function SavedPage() {
  const [page, setPage] = useState(1);
  const saved = useQuery({ queryKey: ["saved", page], queryFn: () => communitiesApi.saved(page) });
  return (
    <Page title="Saved posts" intro="Only you can see what you've saved.">
      <Link to="/forums" className="text-sm">
        ← Forums
      </Link>
      {saved.isPending ? (
        <Loading />
      ) : saved.isError ? (
        <Failed error={saved.error} />
      ) : (
        <>
          <PostList posts={saved.data.posts} showCommunity empty="You haven't saved any posts." />
          <Pager page={page} next={saved.data.next_page} onPage={setPage} />
        </>
      )}
    </Page>
  );
}

export function RepliesPage() {
  const replies = useQuery({ queryKey: ["replies"], queryFn: communitiesApi.replies });
  return (
    <Page title="Replies to you" intro="Comments on your posts and replies to your comments.">
      <Link to="/forums" className="text-sm">
        ← Forums
      </Link>
      {replies.isPending ? (
        <Loading />
      ) : replies.isError ? (
        <Failed error={replies.error} />
      ) : replies.data.length === 0 ? (
        <p className="m-0 text-muted">No replies yet.</p>
      ) : (
        <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Replies">
          {replies.data.map((r) => (
            <li
              key={r.id}
              className="flex flex-col gap-1 rounded-lg border border-line bg-surface p-3"
            >
              <p className="m-0 text-xs text-muted">
                <span className="font-semibold text-ink">{r.author}</span>{" "}
                {r.to_comment ? "replied to your comment on" : "commented on"}{" "}
                <Link to={`/forums/threads/${r.post_id}#comment-${r.id}`}>{r.post_title}</Link> ·{" "}
                {ago(r.created_at)}
              </p>
              <p className="m-0 line-clamp-4 text-sm whitespace-pre-wrap">{r.body}</p>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}

export function PersonPage() {
  const { userId = "" } = useParams();
  const qc = useQueryClient();
  const person = useQuery({
    queryKey: ["forum-person", userId],
    queryFn: () => communitiesApi.person(userId),
  });
  const block = useMutation({
    mutationFn: async () => {
      if (person.data?.blocked) await connectApi.unblock(userId);
      else await connectApi.block(userId);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["forum-person", userId] });
      qc.invalidateQueries({ queryKey: ["blocks"] });
    },
  });
  if (person.isPending) return <Loading />;
  if (person.isError) return <Failed error={person.error} />;
  const p = person.data;
  return (
    <Page
      title={p.name}
      intro={`${p.points} ${Math.abs(p.points) === 1 ? "point" : "points"} from votes on posts and comments`}
    >
      <Link to="/forums" className="text-sm">
        ← Forums
      </Link>
      {!p.me && (
        <div>
          <button
            type="button"
            className={secondary}
            disabled={block.isPending}
            onClick={() => {
              if (
                p.blocked ||
                window.confirm(
                  `Block ${p.name}? You won't see their posts and neither of you can contact the other.`,
                )
              )
                block.mutate();
            }}
          >
            {p.blocked ? `Unblock ${p.name}` : `Block ${p.name}`}
          </button>
        </div>
      )}
      <h2 className="m-0 text-lg font-semibold">Recent posts</h2>
      <PostList posts={p.posts} showCommunity empty="No posts you can see." />
    </Page>
  );
}
