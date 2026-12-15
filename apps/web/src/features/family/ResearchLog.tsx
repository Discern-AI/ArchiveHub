/**
 * The research log for one person: every search, where, what for, how and what came of
 * it. "Nothing found" is worth keeping, but only with how the search was done.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { request } from "../../lib/api";

export interface LogEntry {
  id: string;
  person_id: string | null;
  where: string;
  source_key: string;
  searched_for: string;
  method: string;
  result: "found" | "unsure" | "nothing";
  result_label: string;
  found: number | null;
  url: string;
  note: string;
  searched_on: string;
  by_assistant: boolean;
}

const RESULTS = [
  ["nothing", "Nothing found"],
  ["found", "Found something"],
  ["unsure", "Found something, not sure it's them"],
] as const;

const field = "min-h-11 rounded-lg border border-control bg-surface px-3 font-normal";

export function ResearchLog({
  projectId,
  personId,
  name,
}: {
  projectId: string;
  personId: string;
  name: string;
}) {
  const qc = useQueryClient();
  const key = ["research-log", projectId, personId];
  const entries = useQuery({
    queryKey: key,
    queryFn: () =>
      request<LogEntry[]>(
        "GET",
        `/api/v1/projects/${projectId}/research-log?person_id=${personId}`,
      ),
  });
  const blank = {
    where: "",
    searched_for: name,
    method: "",
    result: "nothing" as LogEntry["result"],
    url: "",
    note: "",
    searched_on: "",
  };
  const [form, setForm] = useState(blank);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");

  async function save(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await request("POST", `/api/v1/projects/${projectId}/research-log`, {
        ...form,
        person_id: personId,
        searched_on: form.searched_on || null,
      });
      setForm(blank);
      setAdding(false);
      await qc.invalidateQueries({ queryKey: key });
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function remove(id: string) {
    try {
      await request("DELETE", `/api/v1/projects/${projectId}/research-log/${id}`);
      await qc.invalidateQueries({ queryKey: key });
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const list = entries.data ?? [];
  return (
    <section
      aria-labelledby="research-log"
      className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4"
    >
      <h2 id="research-log" className="m-0 text-lg font-semibold">
        Research log
      </h2>
      <p className="m-0 text-sm text-muted">
        Where you&apos;ve searched for {name}, including searches that found nothing, so
        they&apos;re not repeated. The assistant&apos;s own searches are added here too.
      </p>
      {list.length === 0 && !entries.isPending && (
        <p className="m-0 text-muted">Nothing logged yet.</p>
      )}
      {list.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {list.map((e) => (
            <li key={e.id} className="flex flex-col gap-0.5 border-t border-line pt-2">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <span className="font-medium">
                  {e.url ? (
                    <a href={e.url} target="_blank" rel="noreferrer">
                      {e.where} ↗
                    </a>
                  ) : (
                    e.where
                  )}
                  : {e.searched_for}
                </span>
                <span
                  className={`text-sm font-semibold ${e.result === "nothing" ? "text-muted" : "text-accent"}`}
                >
                  {e.result_label}
                  {e.found ? ` (${e.found})` : ""}
                </span>
              </div>
              {e.method && <div className="text-sm">How: {e.method}</div>}
              {e.note && <div className="text-sm text-muted">{e.note}</div>}
              <div className="flex flex-wrap items-center gap-3 text-sm text-muted">
                <span>
                  {new Date(e.searched_on).toLocaleDateString("en-GB", {
                    day: "numeric",
                    month: "short",
                    year: "numeric",
                  })}
                  {e.by_assistant ? ", by the assistant" : ""}
                </span>
                <button
                  type="button"
                  onClick={() => remove(e.id)}
                  aria-label={`Remove the log entry for ${e.where}`}
                  className="cursor-pointer border-0 bg-transparent p-0 text-accent"
                >
                  Remove
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {!adding ? (
        <button
          type="button"
          onClick={() => setAdding(true)}
          className="min-h-11 cursor-pointer self-start rounded-lg border border-control bg-surface px-3"
        >
          Log a search
        </button>
      ) : (
        <form onSubmit={save} className="flex flex-col gap-2 rounded-lg bg-tint p-3">
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm font-medium">
              Where you searched
              <input
                required
                value={form.where}
                placeholder="FreeBMD, the county record office…"
                onChange={(e) => setForm({ ...form, where: e.target.value })}
                className={field}
              />
            </label>
            <label className="flex flex-col gap-1 text-sm font-medium">
              What you looked for
              <input
                required
                value={form.searched_for}
                onChange={(e) => setForm({ ...form, searched_for: e.target.value })}
                className={field}
              />
            </label>
          </div>
          <label className="flex flex-col gap-1 text-sm font-medium">
            How you searched
            <textarea
              value={form.method}
              rows={2}
              placeholder="Names and spellings tried, years, places, index or images"
              onChange={(e) => setForm({ ...form, method: e.target.value })}
              className="rounded-lg border border-control bg-surface p-2.5 font-normal"
            />
          </label>
          <fieldset className="m-0 flex flex-col gap-1 border-0 p-0 text-sm">
            <legend className="mb-1 font-medium">What came of it</legend>
            {RESULTS.map(([v, label]) => (
              <label key={v} className="flex min-h-9 items-center gap-2">
                <input
                  type="radio"
                  name="result"
                  checked={form.result === v}
                  onChange={() => setForm({ ...form, result: v })}
                />
                {label}
              </label>
            ))}
          </fieldset>
          {form.result === "nothing" && (
            <p className="m-0 text-sm">
              Say how you searched: &ldquo;nothing found&rdquo; only means something for the names,
              years and places you tried.
            </p>
          )}
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm font-medium">
              Link (optional)
              <input
                type="url"
                value={form.url}
                onChange={(e) => setForm({ ...form, url: e.target.value })}
                className={field}
              />
            </label>
            <label className="flex flex-col gap-1 text-sm font-medium">
              When (if not today)
              <input
                type="date"
                value={form.searched_on}
                onChange={(e) => setForm({ ...form, searched_on: e.target.value })}
                className={field}
              />
            </label>
          </div>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Note (optional)
            <input
              value={form.note}
              onChange={(e) => setForm({ ...form, note: e.target.value })}
              className={field}
            />
          </label>
          {error && (
            <p role="alert" className="m-0 text-warning">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              className="min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white"
            >
              Save to the log
            </button>
            <button
              type="button"
              onClick={() => setAdding(false)}
              className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3"
            >
              Cancel
            </button>
          </div>
        </form>
      )}
      {error && !adding && (
        <p role="alert" className="m-0 text-warning">
          {error}
        </p>
      )}
    </section>
  );
}
