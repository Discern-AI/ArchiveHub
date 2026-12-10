/** Communities (WP15 stage 3): the feed, finding and starting communities, and a community's
 * own page with its posts, rules and moderators. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import {
  communitiesApi,
  type Community,
  type CommunityDetail,
  type Sort,
  type Span,
  type Topic,
} from "../../lib/communities";
import { RulesForm } from "../connect/Forums";
import { Card, errorText, input, primary, secondary, textarea, when } from "../connect/ui";
import { Composer } from "./Composer";
import { Failed, FlairChip, Loading, Pager, PostList, SortBar, useForums } from "./parts";

export const TOPICS: { value: Topic; label: string }[] = [
  { value: "place", label: "A place" },
  { value: "family", label: "A family or surname" },
  { value: "period", label: "A period or event" },
  { value: "records", label: "Records and research" },
  { value: "subject", label: "A subject" },
  { value: "other", label: "Something else" },
];

/** Two columns on wide screens: the posts, and a side panel. */
export function Layout({
  title,
  intro,
  side,
  children,
}: {
  title: ReactNode;
  intro?: ReactNode;
  side: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="mx-auto flex w-full max-w-[1100px] flex-col gap-5 px-3 py-6 sm:px-8">
      <div>
        <h1 className="m-0 font-serif text-[28px] font-semibold sm:text-[32px]">{title}</h1>
        {intro && <div className="mt-1 mb-0 text-muted">{intro}</div>}
      </div>
      <div className="flex flex-col gap-5 lg:flex-row lg:items-start">
        <div className="flex min-w-0 flex-1 flex-col gap-4">{children}</div>
        <aside className="flex w-full flex-col gap-4 lg:w-80 lg:shrink-0">{side}</aside>
      </div>
    </div>
  );
}

function ForumLinks() {
  const home = useForums();
  return (
    <Card label="Your forum">
      <nav aria-label="Forum" className="flex flex-col gap-2 text-sm">
        <Link to="/forums">Home feed</Link>
        <Link to="/forums/communities">Find or start a community</Link>
        <Link to="/forums/saved">Saved posts</Link>
        <Link to="/forums/replies">Replies to you</Link>
        <Link to="/directory">Find a historian or service</Link>
        {home.data?.moderator && <Link to="/moderation">Site moderation</Link>}
      </nav>
    </Card>
  );
}

function MyCommunities() {
  const mine = useQuery({
    queryKey: ["communities", "mine"],
    queryFn: () => communitiesApi.list({ mine: true }),
  });
  const list = mine.data?.communities ?? [];
  return (
    <Card label="Your communities">
      <h2 className="m-0 text-base font-semibold">Your communities</h2>
      {list.length === 0 ? (
        <p className="m-0 text-sm text-muted">
          Join communities to see their posts here. <Link to="/forums/communities">Find some</Link>.
        </p>
      ) : (
        <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
          {list.map((c) => (
            <li key={c.slug}>
              <Link to={`/forums/${c.slug}`}>{c.name}</Link>
              {c.role && c.role !== "member" && (
                <span className="ml-1 text-xs text-muted">
                  ({c.role === "owner" ? "founder" : "moderator"})
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function useSortParams() {
  const [params, setParams] = useSearchParams();
  const sort = (params.get("sort") as Sort) || "hot";
  const span = (params.get("t") as Span) || "week";
  const page = Number(params.get("page") || 1);
  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    next.set(k, v);
    if (k !== "page") next.delete("page");
    setParams(next, { replace: true });
  };
  return { params, sort, span, page, set };
}

/** The home feed: posts from your communities, or from everywhere. */
export function FeedPage() {
  const home = useForums();
  const { params, sort, span, page, set } = useSortParams();
  const scope = (params.get("scope") as "mine" | "all") || "mine";
  const feed = useQuery({
    queryKey: ["feed", scope, sort, span, page],
    queryFn: () => communitiesApi.feed({ scope, sort, t: span, page }),
  });
  const h = home.data;
  const tab = (s: "mine" | "all", label: string) => (
    <button
      type="button"
      role="tab"
      aria-selected={scope === s}
      onClick={() => set("scope", s)}
      className={`min-h-11 cursor-pointer border-0 border-b-2 bg-transparent px-3 ${scope === s ? "border-accent font-semibold text-ink" : "border-transparent text-muted"}`}
    >
      {label}
    </button>
  );
  return (
    <Layout
      title="Forums"
      intro="Communities for places, families, periods and records. Posts are public to ArchiveHub members."
      side={
        <>
          <ForumLinks />
          <MyCommunities />
        </>
      }
    >
      {h?.suspended_until && (
        <p className="m-0 text-warning">
          Your posting is paused until {when(h.suspended_until)}. You can still read.
        </p>
      )}
      {h && !h.rules_accepted && <RulesForm home={h} />}
      <div role="tablist" aria-label="Feed" className="flex gap-1 border-b border-line">
        {tab("mine", "Your communities")}
        {tab("all", "Everything")}
      </div>
      <SortBar sort={sort} span={span} onSort={(s) => set("sort", s)} onSpan={(t) => set("t", t)} />
      {feed.isPending ? (
        <Loading />
      ) : feed.isError ? (
        <Failed error={feed.error} />
      ) : (
        <>
          <PostList
            posts={feed.data.posts}
            showCommunity
            empty={
              scope === "mine"
                ? "Nothing here yet. Join some communities, or look at everything."
                : "No posts yet."
            }
          />
          <Pager page={page} next={feed.data.next_page} onPage={(n) => set("page", String(n))} />
        </>
      )}
    </Layout>
  );
}

export function JoinButton({ c }: { c: Pick<Community, "slug" | "joined" | "role"> }) {
  const qc = useQueryClient();
  const change = useMutation({
    mutationFn: () => (c.joined ? communitiesApi.leave(c.slug) : communitiesApi.join(c.slug)),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["communities"] });
      qc.invalidateQueries({ queryKey: ["community", c.slug] });
      qc.invalidateQueries({ queryKey: ["feed"] });
    },
  });
  return (
    <span className="flex flex-col items-start gap-1">
      <button
        type="button"
        className={c.joined ? secondary : primary}
        disabled={change.isPending}
        onClick={() => change.mutate()}
      >
        {c.joined ? "Leave" : "Join"}
      </button>
      {change.isError && (
        <span className="text-sm text-warning" role="alert">
          {errorText(change.error)}
        </span>
      )}
    </span>
  );
}

function NewCommunity() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [topic, setTopic] = useState<Topic>("place");
  const [rules, setRules] = useState("");
  const create = useMutation({
    mutationFn: () =>
      communitiesApi.create({
        name,
        description,
        topic,
        rules: rules.split("\n").map((r) => r.trim()),
      }),
    onSuccess: (c) => navigate(`/forums/${c.slug}`),
  });
  if (!open)
    return (
      <div>
        <button type="button" className={primary} onClick={() => setOpen(true)}>
          Start a community
        </button>
      </div>
    );
  return (
    <Card label="Start a community">
      <h2 className="m-0 text-lg font-semibold">Start a community</h2>
      <p className="m-0 text-sm text-muted">
        You'll be its first moderator. The site's rules still apply, and you can add your own.
      </p>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Name
          <input
            className={input}
            value={name}
            maxLength={100}
            onChange={(e) => setName(e.target.value)}
          />
          <span className="font-normal text-muted">
            For example "Speen and Newbury" or "The Kimber family".
          </span>
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          What it's about
          <select
            className={input}
            value={topic}
            onChange={(e) => setTopic(e.target.value as Topic)}
          >
            {TOPICS.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          One-line description
          <input
            className={input}
            value={description}
            maxLength={300}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Your community's rules (optional, one per line)
          <textarea className={textarea} value={rules} onChange={(e) => setRules(e.target.value)} />
        </label>
        {create.isError && <p className="m-0 text-warning">{errorText(create.error)}</p>}
        <div className="flex gap-2">
          <button type="submit" className={primary} disabled={!name.trim() || create.isPending}>
            Start community
          </button>
          <button type="button" className={secondary} onClick={() => setOpen(false)}>
            Cancel
          </button>
        </div>
      </form>
    </Card>
  );
}

/** Find, join and start communities. */
export function CommunitiesPage() {
  const home = useForums();
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [topic, setTopic] = useState("");
  const list = useQuery({
    queryKey: ["communities", "find", search, topic],
    queryFn: () => communitiesApi.list({ q: search, topic }),
  });
  return (
    <Layout
      title="Communities"
      intro="Find people researching the same places, families and records."
      side={<ForumLinks />}
    >
      <form
        role="search"
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setSearch(q.trim());
        }}
      >
        <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm font-medium">
          Search communities
          <input className={input} value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          About
          <select className={input} value={topic} onChange={(e) => setTopic(e.target.value)}>
            <option value="">Anything</option>
            {TOPICS.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className={secondary}>
          Search
        </button>
      </form>
      {home.data && (home.data.rules_accepted ? <NewCommunity /> : <RulesForm home={home.data} />)}
      {list.isPending ? (
        <Loading />
      ) : list.isError ? (
        <Failed error={list.error} />
      ) : list.data.communities.length === 0 ? (
        <p className="m-0 text-muted">No communities match. You could start one.</p>
      ) : (
        <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Communities">
          {list.data.communities.map((c) => (
            <li
              key={c.slug}
              className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-surface p-3"
            >
              <div className="flex min-w-0 flex-1 flex-col">
                <Link to={`/forums/${c.slug}`} className="font-semibold">
                  {c.name}
                </Link>
                <p className="m-0 text-sm text-muted">{c.description}</p>
                <p className="m-0 text-xs text-muted">
                  {c.members} {c.members === 1 ? "member" : "members"}
                  {c.topic_label && ` · ${c.topic_label}`}
                  {c.official && " · Started by ArchiveHub"}
                </p>
              </div>
              <JoinButton c={c} />
            </li>
          ))}
        </ul>
      )}
    </Layout>
  );
}

function About({ c }: { c: CommunityDetail }) {
  return (
    <>
      <Card label="About this community">
        <h2 className="m-0 text-base font-semibold">About</h2>
        {c.description && <p className="m-0 text-sm">{c.description}</p>}
        {c.about && <p className="m-0 text-sm whitespace-pre-wrap text-muted">{c.about}</p>}
        <p className="m-0 text-sm text-muted">
          {c.members} {c.members === 1 ? "member" : "members"} · {c.posts}{" "}
          {c.posts === 1 ? "post" : "posts"} · started {when(c.created_at)}
        </p>
        {c.restricted && (
          <p className="m-0 text-sm text-muted">Only moderators can start posts here.</p>
        )}
        <div className="flex flex-wrap gap-2">
          <JoinButton c={c} />
          {c.can_moderate && (
            <Link to={`/forums/${c.slug}/mod`} className={`${secondary} inline-flex items-center`}>
              Moderator tools
            </Link>
          )}
        </div>
      </Card>
      {c.rules.length > 0 && (
        <Card label="Community rules">
          <h2 className="m-0 text-base font-semibold">Rules</h2>
          <ol className="m-0 list-decimal space-y-1 pl-5 text-sm">
            {c.rules.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ol>
          <p className="m-0 text-xs text-muted">The site's own rules apply too.</p>
        </Card>
      )}
      {c.moderators.length > 0 && (
        <Card label="Moderators">
          <h2 className="m-0 text-base font-semibold">Moderators</h2>
          <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
            {c.moderators.map((m) => (
              <li key={m.id}>
                <Link to={`/forums/u/${m.id}`}>{m.name}</Link>
                {m.role === "owner" && <span className="ml-1 text-xs text-muted">(founder)</span>}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

/** A community: its posts, with the composer, rules and moderators beside them. */
export function CommunityPage() {
  const { slug = "" } = useParams();
  const home = useForums();
  const { params, sort, span, page, set } = useSortParams();
  const flair = params.get("flair") || "";
  const [writing, setWriting] = useState(false);
  const community = useQuery({
    queryKey: ["community", slug],
    queryFn: () => communitiesApi.get(slug),
  });
  const posts = useQuery({
    queryKey: ["community", slug, "posts", sort, span, page, flair],
    queryFn: () => communitiesApi.posts(slug, { sort, t: span, page, flair }),
  });
  if (community.isPending) return <Loading />;
  if (community.isError) return <Failed error={community.error} />;
  const c = community.data;
  return (
    <Layout
      title={c.name}
      intro={
        <span className="flex flex-wrap items-center gap-2 text-sm">
          <Link to="/forums">← Forums</Link>
          {c.topic_label && <span>· {c.topic_label}</span>}
        </span>
      }
      side={<About c={c} />}
    >
      {c.banned && (
        <p className="m-0 text-warning" role="status">
          The moderators have stopped you posting here
          {c.banned.until ? ` until ${when(c.banned.until)}` : ""}: {c.banned.reason}
        </p>
      )}
      {home.data && !home.data.rules_accepted && <RulesForm home={home.data} />}
      {c.can_post &&
        (writing ? (
          <Composer community={c} onCancel={() => setWriting(false)} />
        ) : (
          <div>
            <button type="button" className={primary} onClick={() => setWriting(true)}>
              Create a post
            </button>
          </div>
        ))}
      <SortBar sort={sort} span={span} onSort={(s) => set("sort", s)} onSpan={(t) => set("t", t)} />
      {c.flairs.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-sm" aria-label="Filter by flair">
          <span className="text-muted">Show:</span>
          <button
            type="button"
            aria-pressed={!flair}
            className={`cursor-pointer rounded-full border px-2 py-0.5 ${!flair ? "border-accent" : "border-line"} bg-surface`}
            onClick={() => set("flair", "")}
          >
            All
          </button>
          {c.flairs.map((f) => (
            <button
              key={f.id}
              type="button"
              aria-pressed={flair === f.id}
              className={`cursor-pointer rounded-full border-2 bg-transparent p-0 ${flair === f.id ? "border-accent" : "border-transparent"}`}
              onClick={() => set("flair", f.id)}
            >
              <FlairChip flair={f} />
            </button>
          ))}
        </div>
      )}
      {posts.isPending ? (
        <Loading />
      ) : posts.isError ? (
        <Failed error={posts.error} />
      ) : (
        <>
          <PostList
            posts={posts.data.posts}
            showCommunity={false}
            empty="No posts yet. Start the first one."
          />
          <Pager page={page} next={posts.data.next_page} onPage={(n) => set("page", String(n))} />
        </>
      )}
    </Layout>
  );
}
