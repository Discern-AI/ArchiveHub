/**
 * The evidence behind one answer, and a way to back it with something saved.
 * Linking a record to a person needs two facts besides the name to agree (ADR-059);
 * copies of the same original (an index, a transcript, an image) can be marked so they
 * count once.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, request } from "../../lib/api";

export interface EvidenceItem {
  id?: string;
  copy_group?: string | null;
  agreeing?: string[];
  title: string;
  url: string;
  what_it_says: string;
  source?: string;
  stance?: string;
}

interface Match {
  facts: string[];
  suggested: string[];
  needed: number;
  note: string;
}

type Stance = "supports" | "disputes" | "mentions";

const STANCE: Record<Stance, string> = {
  supports: "It's about them and backs this",
  disputes: "It's about them and says otherwise",
  mentions: "It only mentions them, or might",
};

export function AnswerEvidence({
  projectId,
  personId,
  claimId,
  evidence,
}: {
  projectId: string;
  personId: string;
  claimId: string;
  evidence: EvidenceItem[];
}) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [choice, setChoice] = useState("");
  const [note, setNote] = useState("");
  const [stance, setStance] = useState<Stance>("supports");
  const [ticked, setTicked] = useState<string[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const basket = useQuery({
    queryKey: ["basket", projectId],
    queryFn: () => api.basket(projectId),
    enabled: open,
  });
  const match = useQuery({
    queryKey: ["match", projectId, personId, choice],
    queryFn: () =>
      request<Match>(
        "GET",
        `/api/v1/projects/${projectId}/people/${personId}/match?basket_item_id=${choice}`,
      ),
    enabled: open && !!choice,
  });
  const agreeing = ticked ?? match.data?.suggested ?? [];
  const needed = match.data?.needed ?? 2;
  const ready = !!choice && (stance === "mentions" || agreeing.length >= needed);
  const refresh = () => qc.invalidateQueries({ queryKey: ["person", projectId, personId] });

  async function attach() {
    if (!ready) return;
    try {
      await request("POST", `/api/v1/projects/${projectId}/claims/${claimId}/evidence`, {
        basket_item_id: choice,
        note,
        stance,
        agreeing: stance === "mentions" ? [] : agreeing,
      });
      setOpen(false);
      setChoice("");
      setNote("");
      setTicked(null);
      setStance("supports");
      setMsg(null);
      await refresh();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function markCopy(id: string, copyOf: string) {
    try {
      await request("PATCH", `/api/v1/projects/${projectId}/evidence/${id}`, {
        copy_of: copyOf || null,
      });
      await refresh();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  const groupOf = (e: EvidenceItem) =>
    e.copy_group ? evidence.find((x) => x.copy_group === e.copy_group && x.id !== e.id) : undefined;

  return (
    <div className="mt-0.5 flex flex-col gap-1 text-sm font-normal">
      {evidence.length > 0 && (
        <ul aria-label="Evidence" className="m-0 flex flex-col gap-1 pl-4">
          {evidence.map((e, i) => {
            const twin = groupOf(e);
            return (
              <li key={e.id ?? i} className="text-muted">
                {e.stance === "disputes" && (
                  <strong className="text-warning">Says otherwise: </strong>
                )}
                {e.stance === "mentions" && <strong>Mentions: </strong>}
                {e.url ? (
                  <a href={e.url} target="_blank" rel="noreferrer">
                    {e.title} ↗
                  </a>
                ) : (
                  e.title
                )}
                {e.what_it_says && <span>: {e.what_it_says}</span>}
                {e.agreeing && e.agreeing.length > 0 && (
                  <div>Agrees on: {e.agreeing.join(", ")}</div>
                )}
                {twin && <div>A copy of the same original as {twin.title}, so they count once</div>}
                {e.id && evidence.length > 1 && (
                  <label className="mt-0.5 flex flex-wrap items-center gap-1.5">
                    <span>Same original record as</span>
                    <select
                      value={twin?.id ?? ""}
                      onChange={(ev) => markCopy(e.id!, ev.target.value)}
                      className="min-h-9 max-w-full rounded border border-control bg-surface px-1"
                    >
                      <option value="">None: it stands alone</option>
                      {evidence
                        .filter((x) => x.id && x.id !== e.id)
                        .map((x) => (
                          <option key={x.id} value={x.id}>
                            {x.title}
                          </option>
                        ))}
                    </select>
                  </label>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="cursor-pointer self-start border-0 bg-transparent p-0 text-accent"
        >
          Back this with a saved find
        </button>
      ) : (
        <div className="flex flex-col gap-2 rounded-lg bg-tint p-2">
          {basket.data?.length === 0 ? (
            <span>
              Nothing saved yet. Save a record from Search, the map or the Explorer first.
            </span>
          ) : (
            <>
              <label className="flex flex-col gap-1">
                Saved find
                <select
                  value={choice}
                  onChange={(e) => {
                    setChoice(e.target.value);
                    setTicked(null);
                  }}
                  className="min-h-11 rounded-lg border border-control bg-surface px-2"
                >
                  <option value="">Choose…</option>
                  {basket.data?.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.title}
                    </option>
                  ))}
                </select>
              </label>
              <fieldset className="m-0 flex flex-col gap-1 border-0 p-0">
                <legend className="mb-1">What is it?</legend>
                {(Object.keys(STANCE) as Stance[]).map((s) => (
                  <label key={s} className="flex min-h-9 items-center gap-2">
                    <input
                      type="radio"
                      name={`stance-${claimId}`}
                      checked={stance === s}
                      onChange={() => setStance(s)}
                    />
                    {STANCE[s]}
                  </label>
                ))}
              </fieldset>
              {choice && stance !== "mentions" && match.data && (
                <fieldset className="m-0 flex flex-col gap-1 border-0 p-0">
                  <legend className="mb-1">
                    Which facts besides the name agree? At least {needed}.
                  </legend>
                  <span className="text-muted">{match.data.note}</span>
                  <div className="grid gap-x-3 sm:grid-cols-2">
                    {match.data.facts.map((f) => (
                      <label key={f} className="flex min-h-9 items-center gap-2">
                        <input
                          type="checkbox"
                          checked={agreeing.includes(f)}
                          onChange={(e) =>
                            setTicked(
                              e.target.checked ? [...agreeing, f] : agreeing.filter((x) => x !== f),
                            )
                          }
                        />
                        {f}
                        {match.data.suggested.includes(f) && (
                          <span className="text-muted">(suggested)</span>
                        )}
                      </label>
                    ))}
                  </div>
                  {agreeing.length < needed && (
                    <span role="status">
                      A name alone isn&apos;t enough to say it&apos;s them. If fewer than {needed}{" "}
                      facts agree, save it as a mention.
                    </span>
                  )}
                </fieldset>
              )}
              <label className="flex flex-col gap-1">
                What it says (optional)
                <input
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  className="min-h-11 rounded-lg border border-control bg-surface px-2"
                />
              </label>
              <button
                type="button"
                onClick={attach}
                disabled={!ready}
                className="min-h-11 cursor-pointer self-start rounded-lg border-0 bg-accent px-3 font-medium text-white disabled:opacity-50"
              >
                Add as evidence
              </button>
            </>
          )}
          {msg && <span className="text-warning">{msg}</span>}
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="cursor-pointer self-start border-0 bg-transparent p-0 text-accent"
          >
            Cancel
          </button>
        </div>
      )}
    </div>
  );
}
