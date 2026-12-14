/** Where to look next for a person: records that could exist, who holds them, cost. */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { request } from "../../lib/api";

interface Route {
  title: string;
  holder: string;
  what_it_gives: string;
  access: "free" | "paid" | "visit" | "ask";
  cost: string;
  url: string;
  source: string;
  checked: boolean;
}

interface Site {
  key: string;
  name: string;
  url: string;
  searches: boolean;
  what: string;
  how: string;
  covers: string;
  cost: string;
  checked: boolean;
}

interface Search {
  countries: { code: string; name: string }[];
  links: Site[];
  archives: Site[];
  note: string;
}

interface Step {
  event: string;
  year: string;
  why: string;
  routes: Route[];
}

const ACCESS: Record<Route["access"], string> = {
  free: "Free",
  paid: "Paid",
  visit: "Visit or order",
  ask: "Ask",
};

export function WhereToLook({ projectId, personId }: { projectId: string; personId: string }) {
  const [open, setOpen] = useState(false);
  const guide = useQuery({
    queryKey: ["where-to-look", projectId, personId],
    queryFn: () =>
      request<{ steps: Step[]; note: string; search?: Search }>(
        "GET",
        `/api/v1/projects/${projectId}/people/${personId}/where-to-look`,
      ),
    enabled: open,
  });

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="min-h-11 cursor-pointer self-start rounded-lg border border-control bg-surface px-3 font-medium"
      >
        Where to look next
      </button>
    );
  }
  const d = guide.data;
  return (
    <section
      aria-label="Where to look next"
      className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4"
    >
      <h2 className="m-0 text-lg font-semibold">Where to look next</h2>
      {guide.isPending && <p className="m-0 text-muted">Working it out…</p>}
      {guide.isError && <p className="m-0 text-warning">{(guide.error as Error).message}</p>}
      {d && (
        <>
          <p className="m-0 text-sm text-muted">{d.note}</p>
          {d.steps.length === 0 && <p className="m-0">Nothing to suggest yet.</p>}
          <ol className="m-0 flex flex-col gap-3 pl-5">
            {d.steps.map((s, i) => (
              <li key={i}>
                <strong className="capitalize">{s.event}</strong>{" "}
                <span className="text-muted">({s.year})</span>
                <p className="m-0 text-sm">{s.why}</p>
                <ul className="m-0 mt-1 flex flex-col gap-1 pl-4 text-sm">
                  {s.routes.map((r) => (
                    <li key={r.title}>
                      <span className="mr-1 rounded-full bg-tint px-2 py-0.5 text-xs font-semibold">
                        {ACCESS[r.access]}
                      </span>
                      {r.url ? (
                        <a href={r.url} target="_blank" rel="noreferrer">
                          {r.title} ↗
                        </a>
                      ) : (
                        r.title
                      )}{" "}
                      <span className="text-muted">· {r.holder}</span>
                      <span className="block">{r.what_it_gives}</span>
                      {r.cost && <span className="block text-muted">{r.cost}</span>}
                      {!r.checked && (
                        <span className="block text-xs text-warning">
                          A lead: not yet checked against official guidance.
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
          {d.search && <SearchSites search={d.search} />}
        </>
      )}
    </section>
  );
}

function SiteItem({ site }: { site: Site }) {
  return (
    <li>
      <a href={site.url} target="_blank" rel="noreferrer">
        {site.searches ? `Search ${site.name}` : site.name} ↗
      </a>{" "}
      <span className="text-muted">
        · {site.covers}
        {site.cost !== "Unknown" && ` · ${site.cost}`}
      </span>
      {site.what && !site.searches && <span className="block">{site.what}</span>}
      {site.how && (
        <details className="text-muted">
          <summary className="cursor-pointer">How to search it</summary>
          {site.how}
        </details>
      )}
      {!site.checked && (
        <span className="block text-xs text-warning">
          From another project&apos;s catalogue: we haven&apos;t checked this site yet.
        </span>
      )}
    </li>
  );
}

const SHOWN = 8;

function SearchSites({ search }: { search: Search }) {
  const [all, setAll] = useState(false);
  const archives = all ? search.archives : search.archives.slice(0, SHOWN);
  const where = search.countries.map((c) => c.name).join(", ");
  return (
    <>
      <h3 className="m-0 mt-2 text-base font-semibold">Search these sites</h3>
      <p className="m-0 text-sm text-muted">{search.note}</p>
      {search.links.length === 0 ? (
        <p className="m-0 text-sm">No site here takes a search in its address.</p>
      ) : (
        <ul className="m-0 flex flex-col gap-1 pl-4 text-sm">
          {search.links.map((s) => (
            <SiteItem key={s.key} site={s} />
          ))}
        </ul>
      )}
      {search.archives.length > 0 && (
        <>
          <h3 className="m-0 mt-2 text-base font-semibold">More archives for {where}</h3>
          <ul className="m-0 flex flex-col gap-1 pl-4 text-sm">
            {archives.map((s) => (
              <SiteItem key={s.key} site={s} />
            ))}
          </ul>
          {search.archives.length > SHOWN && (
            <button
              type="button"
              onClick={() => setAll(!all)}
              className="min-h-11 cursor-pointer self-start rounded-lg border border-control bg-surface px-3 text-sm font-medium"
            >
              {all ? "Show fewer" : `Show all ${search.archives.length}`}
            </button>
          )}
        </>
      )}
    </>
  );
}
