/** How are we related? Worked out from the tree's parent and partner links (ADR-061). */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { archiveApi, request } from "../../lib/api";

interface Named {
  id: string;
  name: string;
}

interface Way {
  kind: "blood" | "partner" | "by marriage";
  term: string;
  summary: string;
  path: Named[];
  through: Named[];
}

interface Related {
  found: boolean;
  summary: string;
  ways: Way[];
  note: string;
}

export function HowRelated({
  projectId,
  personId,
  name,
}: {
  projectId: string;
  personId: string;
  name: string;
}) {
  const [other, setOther] = useState("");
  const people = useQuery({
    queryKey: ["people", projectId, ""],
    queryFn: () => archiveApi.people(projectId),
  });
  const related = useQuery({
    queryKey: ["relationship", projectId, personId, other],
    queryFn: () =>
      request<Related>(
        "GET",
        `/api/v1/projects/${projectId}/relationship?a=${personId}&b=${encodeURIComponent(other)}`,
      ),
    enabled: !!other,
  });
  const r = related.data;

  return (
    <details className="rounded-lg border border-line bg-surface p-3">
      <summary className="min-h-11 cursor-pointer py-2 font-medium">How are we related?</summary>
      <div className="flex flex-col gap-3 pt-2">
        <label className="flex flex-col gap-1">
          <span className="text-sm font-medium">How is {name} related to…</span>
          <select
            value={other}
            onChange={(e) => setOther(e.target.value)}
            className="min-h-11 max-w-full rounded-lg border border-control bg-surface px-3"
          >
            <option value="">Choose someone in this tree</option>
            {(people.data ?? [])
              .filter((x) => x.id !== personId)
              .map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
          </select>
        </label>
        {related.isPending && other && <p className="m-0 text-muted">Working it out…</p>}
        {related.isError && <p className="m-0 text-warning">{(related.error as Error).message}</p>}
        {r && (
          <div role="status" className="flex flex-col gap-2">
            <p className="m-0 text-lg font-semibold">
              {r.summary.endsWith(".") ? r.summary : `${r.summary}.`}
            </p>
            {r.ways.map((w, i) => (
              <div key={i} className="flex flex-col gap-1 border-t border-line-soft pt-2">
                {r.ways.length > 1 && (
                  <span className="text-sm text-muted">
                    {i === 0 ? "Closest link" : "Also"}: {w.term}
                  </span>
                )}
                <ol
                  aria-label={`The line from ${name}`}
                  className="m-0 flex list-none flex-wrap items-center gap-x-2 gap-y-1 p-0 text-sm"
                >
                  {w.path.map((step, j) => (
                    <li key={step.id} className="flex items-center gap-2">
                      {j > 0 && <span aria-hidden="true">→</span>}
                      <Link to={`/projects/${projectId}/people/${step.id}`}>{step.name}</Link>
                    </li>
                  ))}
                </ol>
                {w.kind === "blood" && w.through.length > 0 && (
                  <span className="text-sm text-muted">
                    Shared {w.through.length === 1 ? "ancestor" : "ancestors"}:{" "}
                    {w.through.map((x) => x.name).join(" and ")}
                  </span>
                )}
              </div>
            ))}
            <p className="m-0 text-sm text-muted">{r.note}</p>
          </div>
        )}
      </div>
    </details>
  );
}
