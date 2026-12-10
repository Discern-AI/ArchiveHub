/** Tools for a community's moderators: reports, settings, flairs, moderators, bans, log. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";
import {
  ago,
  communitiesApi,
  FLAIR_COLOURS,
  type CommunityDetail,
  type FlairColour,
  type Topic,
} from "../../lib/communities";
import {
  Card,
  errorText,
  input,
  linkButton,
  Page,
  primary,
  secondary,
  textarea,
  when,
} from "../connect/ui";
import { TOPICS } from "./Communities";
import { Failed, FlairChip, Loading } from "./parts";

type Tab = "reports" | "settings" | "flairs" | "people" | "log";
const TABS: Record<Tab, string> = {
  reports: "Reports",
  settings: "Settings",
  flairs: "Flairs",
  people: "Moderators and bans",
  log: "Log",
};

function Reports({ slug }: { slug: string }) {
  const qc = useQueryClient();
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const reports = useQuery({
    queryKey: ["community", slug, "reports"],
    queryFn: () => communitiesApi.reports(slug),
  });
  const done = () => {
    qc.invalidateQueries({ queryKey: ["community", slug] });
  };
  const hide = useMutation({
    mutationFn: ({ kind, id, reason }: { kind: "thread" | "post"; id: string; reason: string }) =>
      communitiesApi.moderate(slug, kind, id, "hide", reason),
    onSuccess: done,
  });
  const dismiss = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      communitiesApi.dismiss(slug, id, reason),
    onSuccess: done,
  });
  if (reports.isPending) return <Loading />;
  if (reports.isError) return <Failed error={reports.error} />;
  if (reports.data.length === 0) return <p className="m-0 text-muted">No open reports.</p>;
  return (
    <ul className="m-0 flex list-none flex-col gap-3 p-0" aria-label="Reports">
      {reports.data.map((r) => {
        const reason = reasons[r.id] ?? "";
        return (
          <li
            key={r.id}
            className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-3"
          >
            <p className="m-0 text-sm">
              <span className="font-semibold">{r.reason}</span> ·{" "}
              {r.kind === "thread" ? "post" : "comment"} · {ago(r.created_at)}
            </p>
            {r.detail && <p className="m-0 text-sm text-muted">“{r.detail}”</p>}
            <blockquote className="m-0 border-l-4 border-line pl-3 text-sm whitespace-pre-wrap">
              {r.text}
            </blockquote>
            <Link to={`/forums/threads/${r.post_id}`} className="text-sm">
              Open the post
            </Link>
            <label className="flex flex-col gap-1 text-sm font-medium">
              Reason (recorded in the log)
              <input
                className={input}
                value={reason}
                maxLength={300}
                onChange={(e) => setReasons({ ...reasons, [r.id]: e.target.value })}
              />
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                className={primary}
                disabled={!reason.trim() || hide.isPending}
                onClick={() => hide.mutate({ kind: r.kind, id: r.object_id, reason })}
              >
                Hide
              </button>
              <button
                type="button"
                className={secondary}
                disabled={!reason.trim() || dismiss.isPending}
                onClick={() => dismiss.mutate({ id: r.id, reason })}
              >
                Breaks no rule
              </button>
            </div>
          </li>
        );
      })}
      {(hide.isError || dismiss.isError) && (
        <p className="m-0 text-warning">{errorText(hide.error ?? dismiss.error)}</p>
      )}
    </ul>
  );
}

function Settings({ c }: { c: CommunityDetail }) {
  const qc = useQueryClient();
  const [description, setDescription] = useState(c.description);
  const [about, setAbout] = useState(c.about);
  const [rules, setRules] = useState(c.rules.join("\n"));
  const [topic, setTopic] = useState<Topic>((c.topic || "other") as Topic);
  const [restricted, setRestricted] = useState(c.restricted);
  const save = useMutation({
    mutationFn: () =>
      communitiesApi.edit(c.slug, {
        description,
        about,
        topic,
        restricted,
        rules: rules.split("\n").map((r) => r.trim()),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["community", c.slug] }),
  });
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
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
        What it's about
        <select className={input} value={topic} onChange={(e) => setTopic(e.target.value as Topic)}>
          {TOPICS.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-sm font-medium">
        About
        <textarea className={textarea} value={about} onChange={(e) => setAbout(e.target.value)} />
      </label>
      <label className="flex flex-col gap-1 text-sm font-medium">
        Rules, one per line
        <textarea className={textarea} value={rules} onChange={(e) => setRules(e.target.value)} />
      </label>
      <label className="flex items-center gap-2 text-sm font-medium">
        <input
          type="checkbox"
          className="size-5"
          checked={restricted}
          onChange={(e) => setRestricted(e.target.checked)}
        />
        Only moderators can start posts (everyone can still comment)
      </label>
      {save.isError && <p className="m-0 text-warning">{errorText(save.error)}</p>}
      {save.isSuccess && (
        <p className="m-0 text-sm text-muted" role="status">
          Saved.
        </p>
      )}
      <div>
        <button type="submit" className={primary} disabled={save.isPending}>
          Save settings
        </button>
      </div>
    </form>
  );
}

function Flairs({ c }: { c: CommunityDetail }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [colour, setColour] = useState<FlairColour>("green");
  const refresh = () => qc.invalidateQueries({ queryKey: ["community", c.slug] });
  const add = useMutation({
    mutationFn: () => communitiesApi.addFlair(c.slug, name, colour),
    onSuccess: () => {
      setName("");
      refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => communitiesApi.removeFlair(c.slug, id),
    onSuccess: refresh,
  });
  return (
    <div className="flex flex-col gap-3">
      <p className="m-0 text-sm text-muted">
        Flairs are labels people can put on posts, like "Solved" or "Help wanted".
      </p>
      {c.flairs.length > 0 && (
        <ul className="m-0 flex list-none flex-wrap gap-3 p-0" aria-label="Flairs">
          {c.flairs.map((f) => (
            <li key={f.id} className="flex items-center gap-1">
              <FlairChip flair={f} />
              <button
                type="button"
                className={linkButton}
                aria-label={`Remove ${f.name}`}
                onClick={() => remove.mutate(f.id)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          add.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          New flair
          <input
            className={input}
            value={name}
            maxLength={40}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Colour
          <select
            className={input}
            value={colour}
            onChange={(e) => setColour(e.target.value as FlairColour)}
          >
            {FLAIR_COLOURS.map((x) => (
              <option key={x} value={x}>
                {x[0].toUpperCase() + x.slice(1)}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className={secondary} disabled={!name.trim() || add.isPending}>
          Add flair
        </button>
      </form>
      {(add.isError || remove.isError) && (
        <p className="m-0 text-warning">{errorText(add.error ?? remove.error)}</p>
      )}
    </div>
  );
}

function People({ c }: { c: CommunityDetail }) {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [banning, setBanning] = useState<{ id: string; name: string } | null>(null);
  const [reason, setReason] = useState("");
  const [days, setDays] = useState("7");
  const members = useQuery({
    queryKey: ["community", c.slug, "members", q],
    queryFn: () => communitiesApi.members(c.slug, q),
  });
  const bans = useQuery({
    queryKey: ["community", c.slug, "bans"],
    queryFn: () => communitiesApi.bans(c.slug),
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["community", c.slug] });
  const promote = useMutation({
    mutationFn: (id: string) => communitiesApi.addModerator(c.slug, id),
    onSuccess: refresh,
  });
  const demote = useMutation({
    mutationFn: (id: string) => communitiesApi.removeModerator(c.slug, id),
    onSuccess: refresh,
  });
  const ban = useMutation({
    mutationFn: () =>
      communitiesApi.ban(c.slug, banning!.id, reason, days === "forever" ? null : Number(days)),
    onSuccess: () => {
      setBanning(null);
      setReason("");
      refresh();
    },
  });
  const unban = useMutation({
    mutationFn: (id: string) => communitiesApi.unban(c.slug, id),
    onSuccess: refresh,
  });
  const err = promote.error ?? demote.error ?? unban.error;
  return (
    <div className="flex flex-col gap-4">
      <label className="flex flex-col gap-1 text-sm font-medium">
        Find a member
        <input className={input} value={q} onChange={(e) => setQ(e.target.value)} />
      </label>
      {members.data && (
        <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Members">
          {members.data.map((m) => (
            <li key={m.id} className="flex flex-wrap items-center gap-3 text-sm">
              <Link to={`/forums/u/${m.id}`} className="font-medium">
                {m.name}
              </Link>
              <span className="text-muted">
                {m.role === "owner" ? "Founder" : m.role === "moderator" ? "Moderator" : "Member"}
              </span>
              {m.role === "member" && (
                <>
                  <button
                    type="button"
                    className={linkButton}
                    onClick={() => {
                      if (window.confirm(`Make ${m.name} a moderator of ${c.name}?`))
                        promote.mutate(m.id);
                    }}
                  >
                    Make moderator
                  </button>
                  <button
                    type="button"
                    className={linkButton}
                    onClick={() => setBanning({ id: m.id, name: m.name })}
                  >
                    Stop posting
                  </button>
                </>
              )}
              {m.role === "moderator" && (
                <button type="button" className={linkButton} onClick={() => demote.mutate(m.id)}>
                  Remove as moderator
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {banning && (
        <Card label="Stop someone posting">
          <form
            className="flex flex-col gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              ban.mutate();
            }}
          >
            <p className="m-0 font-semibold">
              Stop {banning.name} posting in {c.name}
            </p>
            <label className="flex flex-col gap-1 text-sm font-medium">
              Reason (they'll see it)
              <input
                className={input}
                value={reason}
                maxLength={300}
                onChange={(e) => setReason(e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1 text-sm font-medium">
              For
              <select className={input} value={days} onChange={(e) => setDays(e.target.value)}>
                <option value="1">A day</option>
                <option value="7">A week</option>
                <option value="30">30 days</option>
                <option value="forever">Until lifted</option>
              </select>
            </label>
            {ban.isError && <p className="m-0 text-warning">{errorText(ban.error)}</p>}
            <div className="flex gap-2">
              <button type="submit" className={primary} disabled={!reason.trim() || ban.isPending}>
                Stop posting
              </button>
              <button type="button" className={secondary} onClick={() => setBanning(null)}>
                Cancel
              </button>
            </div>
          </form>
        </Card>
      )}
      <h3 className="m-0 text-base font-semibold">Stopped from posting</h3>
      {bans.data?.length ? (
        <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Bans">
          {bans.data.map((b) => (
            <li key={b.user_id} className="flex flex-wrap items-center gap-3 text-sm">
              <span className="font-medium">{b.name}</span>
              <span className="text-muted">
                {b.reason} · {b.until ? `until ${when(b.until)}` : "until lifted"}
              </span>
              <button type="button" className={linkButton} onClick={() => unban.mutate(b.user_id)}>
                Lift
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="m-0 text-sm text-muted">No one.</p>
      )}
      {err && <p className="m-0 text-warning">{errorText(err)}</p>}
    </div>
  );
}

function Log({ slug }: { slug: string }) {
  const log = useQuery({
    queryKey: ["community", slug, "log"],
    queryFn: () => communitiesApi.log(slug),
  });
  if (log.isPending) return <Loading />;
  if (log.isError) return <Failed error={log.error} />;
  if (log.data.length === 0) return <p className="m-0 text-muted">Nothing yet.</p>;
  return (
    <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm" aria-label="Moderation log">
      {log.data.map((a, i) => (
        <li key={i}>
          <span className="text-muted">{ago(a.at)}</span> · {a.moderator} · {a.action}{" "}
          {a.kind === "thread" ? "post" : a.kind === "post" ? "comment" : a.kind}: {a.reason}
        </li>
      ))}
    </ul>
  );
}

export function ModToolsPage() {
  const { slug = "" } = useParams();
  const [tab, setTab] = useState<Tab>("reports");
  const community = useQuery({
    queryKey: ["community", slug],
    queryFn: () => communitiesApi.get(slug),
  });
  if (community.isPending) return <Loading />;
  if (community.isError) return <Failed error={community.error} />;
  const c = community.data;
  if (!c.can_moderate)
    return (
      <Page title="Moderator tools">
        <p className="m-0 text-muted">Only this community's moderators can use these tools.</p>
      </Page>
    );
  return (
    <Page title={`Moderating ${c.name}`}>
      <Link to={`/forums/${c.slug}`} className="text-sm">
        ← Back to {c.name}
      </Link>
      <div
        role="tablist"
        aria-label="Moderator tools"
        className="flex flex-wrap gap-1 border-b border-line"
      >
        {(Object.keys(TABS) as Tab[]).map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`min-h-11 cursor-pointer border-0 border-b-2 bg-transparent px-3 ${tab === t ? "border-accent font-semibold text-ink" : "border-transparent text-muted"}`}
          >
            {TABS[t]}
          </button>
        ))}
      </div>
      {tab === "reports" && <Reports slug={c.slug} />}
      {tab === "settings" && <Settings c={c} />}
      {tab === "flairs" && <Flairs c={c} />}
      {tab === "people" && <People c={c} />}
      {tab === "log" && <Log slug={c.slug} />}
    </Page>
  );
}
