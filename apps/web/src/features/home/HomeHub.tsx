/**
 * Home: people's homepages and the forum groups in one place, with your own homepage on
 * the side. Homepages listed here are ones their owners have switched on and chosen to list.
 */
import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { communitiesApi } from "../../lib/communities";
import { homepageApi } from "../../lib/homepage";

const input = "min-h-11 w-full rounded-lg border border-control bg-surface px-3 text-base text-ink";

function Homepages() {
  const [text, setText] = useState("");
  const [q, setQ] = useState("");
  const list = useQuery({ queryKey: ["homepages", q], queryFn: () => homepageApi.list(q) });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setQ(text.trim());
  };
  return (
    <section aria-labelledby="homepages-h" className="flex flex-col gap-3">
      <h2 id="homepages-h" className="m-0 font-serif text-2xl font-semibold">
        Homepages
      </h2>
      <p className="m-0 text-muted">
        Historians, societies and families publishing their work on ArchiveHub.
      </p>
      <form role="search" onSubmit={submit} className="flex gap-2">
        <label className="flex-1">
          <span className="sr-only">Search homepages</span>
          <input
            className={input}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Search homepages: a place, a family, a subject"
          />
        </label>
        <button
          type="submit"
          className="min-h-11 cursor-pointer rounded-lg border-0 bg-accent px-4 font-semibold text-white"
        >
          Search
        </button>
      </form>
      {list.isPending && <p className="m-0 text-muted">Loading…</p>}
      {list.isError && <p className="m-0 text-warning">Homepages couldn't be loaded.</p>}
      {list.data?.length === 0 && (
        <p className="m-0 text-muted">
          {q ? `No homepages match “${q}”.` : "Nobody has listed a homepage yet."}
        </p>
      )}
      {!!list.data?.length && (
        <ul aria-label="Homepages" className="m-0 flex list-none flex-col gap-2 p-0">
          {list.data.map((h) => (
            <li key={h.slug} className="rounded-lg border border-line bg-surface p-3">
              <a href={h.url} className="text-lg font-semibold">
                {h.title}
              </a>
              {h.mine && <span className="ml-2 text-sm text-muted">Yours</span>}
              {h.tagline && <p className="m-0">{h.tagline}</p>}
              <p className="m-0 text-sm text-muted">
                {h.posts === 1 ? "1 post" : `${h.posts} posts`}
                {h.last_published &&
                  ` · last ${new Date(h.last_published).toLocaleDateString("en-GB", {
                    day: "numeric",
                    month: "short",
                    year: "numeric",
                  })}`}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function ForumGroups() {
  const groups = useQuery({
    queryKey: ["communities", {}],
    queryFn: () => communitiesApi.list(),
  });
  const shown = groups.data?.communities.filter((c) => !c.hidden) ?? [];
  return (
    <section aria-labelledby="forums-h" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="forums-h" className="m-0 font-serif text-2xl font-semibold">
          Forums
        </h2>
        <div className="flex flex-wrap gap-4 text-sm font-medium">
          <Link to="/forums">Latest posts</Link>
          <Link to="/forums/communities">All groups, or start one</Link>
        </div>
      </div>
      {groups.isPending && <p className="m-0 text-muted">Loading…</p>}
      {groups.isError && <p className="m-0 text-warning">The forums couldn't be loaded.</p>}
      <ul aria-label="Forum groups" className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2">
        {shown.map((c) => (
          <li key={c.slug} className="flex flex-col rounded-lg border border-line bg-surface p-3">
            <Link to={`/forums/${c.slug}`} className="font-semibold">
              {c.name}
            </Link>
            {c.description && <p className="m-0 text-sm">{c.description}</p>}
            <p className="m-0 mt-auto pt-1 text-sm text-muted">
              {c.members === 1 ? "1 member" : `${c.members} members`}
              {c.joined && " · Joined"}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function YourHomepage() {
  const mine = useQuery({ queryKey: ["homepage"], queryFn: homepageApi.get });
  const h = mine.data;
  return (
    <aside
      aria-label="Your homepage"
      className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4 lg:sticky lg:top-4"
    >
      <h2 className="m-0 text-lg font-semibold">Your homepage</h2>
      {mine.isPending ? (
        <p className="m-0 text-muted">Loading…</p>
      ) : h ? (
        <>
          <p className="m-0 font-medium">{h.title}</p>
          <p className="m-0 text-sm text-muted">
            {!h.live
              ? "Switched off: only you can see it."
              : h.listed
                ? "On, and listed here."
                : "On, but not listed here."}
          </p>
          <Link
            to="/homepage"
            className="flex min-h-11 items-center justify-center rounded-lg bg-accent px-4 font-semibold text-white no-underline hover:text-white"
          >
            View and edit my homepage
          </Link>
          {h.live && (
            <a href={h.url} className="text-sm font-medium">
              See it as visitors do
            </a>
          )}
        </>
      ) : (
        <>
          <p className="m-0 text-sm text-muted">
            A public home for your research: posts, articles, photos and wiki pages.
          </p>
          <Link
            to="/homepage"
            className="flex min-h-11 items-center justify-center rounded-lg bg-accent px-4 font-semibold text-white no-underline hover:text-white"
          >
            Set up my homepage
          </Link>
        </>
      )}
    </aside>
  );
}

export function HomeHub() {
  return (
    <div className="mx-auto flex w-full max-w-[1120px] flex-col gap-6 px-4 py-8 sm:px-12">
      <div>
        <h1 className="m-0 font-serif text-[34px] font-semibold">Home</h1>
        <p className="mt-1 mb-0 text-muted">
          Browse people's homepages and join the conversation in the forums.
        </p>
      </div>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_280px] lg:items-start">
        <div className="order-2 flex min-w-0 flex-col gap-10 lg:order-1">
          <Homepages />
          <ForumGroups />
        </div>
        <div className="order-1 lg:order-2">
          <YourHomepage />
        </div>
      </div>
    </div>
  );
}
