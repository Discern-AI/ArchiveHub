/** Profile, credits and the moderators' queue. */
import { api } from "../../lib/api";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { useSession } from "../../lib/auth";
import { connectApi, type QueueItem } from "../../lib/connect";
import { Card, errorText, input, linkButton, Page, primary, secondary, when } from "./ui";

export function CreditsPage() {
  const credits = useQuery({ queryKey: ["credits"], queryFn: connectApi.credits });
  const buy = useMutation({ mutationFn: connectApi.buyCredits });
  if (credits.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (credits.isError) return <p className="p-8 text-warning">{errorText(credits.error)}</p>;
  const c = credits.data;
  return (
    <Page title="Credits" intro={c.note}>
      <Card label="Balance">
        <p className="m-0 text-2xl font-semibold">
          {c.balance} {c.balance === 1 ? "credit" : "credits"}
        </p>
        {c.can_buy ? (
          <div>
            <button type="button" className={primary} onClick={() => buy.mutate()}>
              Buy credits
            </button>
            {buy.isError && <p className="m-0 text-warning">{errorText(buy.error)}</p>}
          </div>
        ) : (
          <p className="m-0 text-sm text-muted">
            Buying credits isn't switched on yet: ArchiveHub hasn't set up a payment provider.
          </p>
        )}
      </Card>
      <section aria-label="History" className="flex flex-col gap-2">
        <h2 className="m-0 text-lg font-semibold">History</h2>
        {c.entries.length === 0 ? (
          <p className="m-0 text-muted">Nothing yet.</p>
        ) : (
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="text-left">
                <th className="py-1">Date</th>
                <th className="py-1">What</th>
                <th className="py-1">Reason</th>
                <th className="py-1 text-right">Credits</th>
              </tr>
            </thead>
            <tbody>
              {c.entries.map((e, i) => (
                <tr key={i} className="border-t border-line-soft">
                  <td className="py-1">{when(e.at)}</td>
                  <td className="py-1">{e.kind_label}</td>
                  <td className="py-1">{e.reason}</td>
                  <td className="py-1 text-right">{e.credits > 0 ? `+${e.credits}` : e.credits}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </Page>
  );
}

/** Your Archive is part of your profile: every file you've kept, by project. */
function ArchiveCard() {
  const projects = useQuery({ queryKey: ["projects"], queryFn: api.projects });
  return (
    <Card label="Archive">
      <h2 className="m-0 text-lg font-semibold">Your Archive</h2>
      <p className="m-0 text-muted">
        Your trees, letters, photos, recordings and documents, private unless you share them.
      </p>
      <ul className="m-0 flex flex-col gap-1 pl-5">
        <li>
          <Link to="/archive">Open your Archive</Link>
        </li>
        {projects.data?.map((p) => (
          <li key={p.id}>
            <Link to={`/archive?project=${p.id}`}>{p.title}</Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function ProfilePage() {
  const session = useSession();
  const qc = useQueryClient();
  const forums = useQuery({ queryKey: ["forums"], queryFn: connectApi.forums });
  const blocks = useQuery({ queryKey: ["blocks"], queryFn: connectApi.blocks });
  const [name, setName] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => connectApi.acceptRules(name ?? ""),
    onSuccess: () => {
      setName(null);
      qc.invalidateQueries({ queryKey: ["forums"] });
    },
  });
  const unblock = useMutation({
    mutationFn: (id: string) => connectApi.unblock(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["blocks"] }),
  });
  const current = forums.data?.public_name ?? "";
  return (
    <Page title="Profile">
      <ArchiveCard />
      <Card label="Public name">
        <h2 className="m-0 text-lg font-semibold">Your public name</h2>
        <p className="m-0 text-sm text-muted">
          Shown on forum posts, listings and enquiries. Your email address (
          {session.data?.email ?? "hidden"}) is never shown to other members.
        </p>
        {forums.data?.rules_accepted ? (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate();
            }}
          >
            <label className="flex flex-col gap-1 text-sm font-medium">
              Public name
              <input
                className={input}
                value={name ?? current}
                maxLength={60}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <button type="submit" className={secondary} disabled={name === null || save.isPending}>
              Save
            </button>
          </form>
        ) : (
          <p className="m-0">
            {current || "Not chosen yet."}{" "}
            <Link to="/forums">Choose it when you join the forums</Link>.
          </p>
        )}
        {save.isError && <p className="m-0 text-warning">{errorText(save.error)}</p>}
      </Card>
      <Card label="Connect">
        <h2 className="m-0 text-lg font-semibold">Connect</h2>
        <ul className="m-0 flex flex-col gap-1 pl-5">
          <li>
            <Link to="/directory/mine">Your directory listings</Link>
          </li>
          <li>
            <Link to="/directory/enquiries">Your enquiries</Link>
          </li>
          <li>
            <Link to="/credits">Credits</Link>
          </li>
          {forums.data?.moderator && (
            <li>
              <Link to="/moderation">Moderation</Link>
            </li>
          )}
        </ul>
      </Card>
      <Card label="Blocked">
        <h2 className="m-0 text-lg font-semibold">People you've blocked</h2>
        {blocks.data?.length ? (
          <ul className="m-0 flex list-none flex-col gap-1 p-0">
            {blocks.data.map((b) => (
              <li key={b.user_id} className="flex items-center gap-3">
                {b.name}
                <button
                  type="button"
                  className={linkButton}
                  onClick={() => unblock.mutate(b.user_id)}
                >
                  Unblock
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="m-0 text-muted">Nobody.</p>
        )}
      </Card>
    </Page>
  );
}

function QueueRow({ r }: { r: QueueItem }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const [days, setDays] = useState(7);
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["queue"] });
    qc.invalidateQueries({ queryKey: ["mod-log"] });
  };
  const act = useMutation({
    mutationFn: (action: string) =>
      action === "dismiss"
        ? connectApi.dismiss(r.id, reason)
        : action === "suspend"
          ? connectApi.suspend(r.item.author_id ?? "", days, reason)
          : connectApi.moderate(r.kind, r.object_id, action, reason),
    onSuccess: refresh,
  });
  const ready = reason.trim().length > 0 && !act.isPending;
  return (
    <li className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4">
      <p className="m-0 text-sm text-muted">
        {r.reason} · {r.kind} · reported {when(r.created_at)}
        {r.item.hidden && " · already hidden"}
      </p>
      <p className="m-0 font-semibold">
        {r.item.link ? <Link to={r.item.link}>{r.item.title}</Link> : r.item.title}
        {r.item.author && <span className="font-normal text-muted"> by {r.item.author}</span>}
      </p>
      {r.item.text && <p className="m-0 whitespace-pre-wrap text-sm">{r.item.text}</p>}
      {r.detail && <p className="m-0 text-sm">Reporter's note: {r.detail}</p>}
      {r.status === "open" ? (
        <>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Reason (recorded in the log; shown to members if you hide it)
            <input className={input} value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className={primary}
              disabled={!ready}
              onClick={() => act.mutate("hide")}
            >
              Hide
            </button>
            {r.kind === "thread" && (
              <button
                type="button"
                className={secondary}
                disabled={!ready}
                onClick={() => act.mutate("lock")}
              >
                Lock
              </button>
            )}
            <button
              type="button"
              className={secondary}
              disabled={!ready}
              onClick={() => act.mutate("dismiss")}
            >
              No action needed
            </button>
            {r.item.author_id && (
              <span className="flex items-center gap-2">
                <button
                  type="button"
                  className={secondary}
                  disabled={!ready}
                  onClick={() => act.mutate("suspend")}
                >
                  Pause their posting for
                </button>
                <label className="sr-only" htmlFor={`days-${r.id}`}>
                  Days
                </label>
                <input
                  id={`days-${r.id}`}
                  type="number"
                  min={1}
                  max={365}
                  className={`${input} w-20`}
                  value={days}
                  onChange={(e) => setDays(Number(e.target.value))}
                />
                days
              </span>
            )}
          </div>
          {act.isError && <p className="m-0 text-warning">{errorText(act.error)}</p>}
        </>
      ) : (
        <p className="m-0 text-sm">Outcome: {r.outcome}</p>
      )}
    </li>
  );
}

export function ModerationPage() {
  const [status, setStatus] = useState("open");
  const queue = useQuery({ queryKey: ["queue", status], queryFn: () => connectApi.queue(status) });
  const log = useQuery({ queryKey: ["mod-log"], queryFn: connectApi.log });
  return (
    <Page
      title="Moderation"
      intro="Reports from members. Every action is recorded with your name and reason."
    >
      <div className="flex gap-2" role="group" aria-label="Show">
        {[
          ["open", "Waiting"],
          ["actioned", "Action taken"],
          ["dismissed", "No action"],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            aria-pressed={status === key}
            className={status === key ? primary : secondary}
            onClick={() => setStatus(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {queue.isError && <p className="m-0 text-warning">{errorText(queue.error)}</p>}
      {queue.data?.length === 0 && <p className="m-0 text-muted">Nothing here.</p>}
      <ul aria-label="Reports" className="m-0 flex list-none flex-col gap-3 p-0">
        {queue.data?.map((r) => (
          <QueueRow key={r.id} r={r} />
        ))}
      </ul>
      {log.data && log.data.length > 0 && (
        <section aria-label="Moderation log" className="flex flex-col gap-2">
          <h2 className="m-0 text-lg font-semibold">Log</h2>
          <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
            {log.data.map((a, i) => (
              <li key={i}>
                {when(a.at)} · {a.moderator} · {a.action} {a.kind} · {a.reason}
              </li>
            ))}
          </ul>
        </section>
      )}
    </Page>
  );
}
