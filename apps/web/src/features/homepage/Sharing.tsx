/** Sharing elsewhere (WP15 stage 4): connected accounts, and one post written for each
 * place it can go. Nothing is posted without pressing Post and confirming. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { communitiesApi } from "../../lib/communities";
import {
  measure,
  shareUrl,
  sharingApi,
  type Account,
  type ShareOptions,
  type Version,
} from "../../lib/sharing";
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

const external = { target: "_blank", rel: "noopener noreferrer" } as const;

// --- Connected accounts ----------------------------------------------------------------

function ConnectBluesky() {
  const qc = useQueryClient();
  const [handle, setHandle] = useState("");
  const [password, setPassword] = useState("");
  const connect = useMutation({
    mutationFn: () => sharingApi.connectBluesky(handle, password),
    onSuccess: () => {
      setPassword("");
      qc.invalidateQueries({ queryKey: ["sharing-accounts"] });
    },
  });
  return (
    <Card label="Connect Bluesky">
      <h2 className="m-0 text-lg font-semibold">Bluesky</h2>
      <p className="m-0 text-sm text-muted">
        Use an <strong>app password</strong>, not your Bluesky password. Make one in Bluesky under
        Settings, Privacy and security, App passwords. ArchiveHub uses it once to connect and
        doesn't keep it; you can delete it in Bluesky at any time.
      </p>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          connect.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Your handle
          <input
            className={input}
            value={handle}
            placeholder="name.bsky.social"
            autoComplete="username"
            onChange={(e) => setHandle(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          App password
          <input
            className={input}
            type="password"
            value={password}
            placeholder="abcd-efgh-ijkl-mnop"
            autoComplete="off"
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {connect.isError && (
          <p className="m-0 text-warning" role="alert">
            {errorText(connect.error)}
          </p>
        )}
        <div>
          <button
            type="submit"
            className={primary}
            disabled={!handle.trim() || !password.trim() || connect.isPending}
          >
            Connect Bluesky
          </button>
        </div>
      </form>
    </Card>
  );
}

function ConnectMastodon() {
  const [server, setServer] = useState("");
  const start = useMutation({
    mutationFn: () => sharingApi.startMastodon(server),
    onSuccess: (r) => window.location.assign(r.url),
  });
  return (
    <Card label="Connect Mastodon">
      <h2 className="m-0 text-lg font-semibold">Mastodon</h2>
      <p className="m-0 text-sm text-muted">
        You'll sign in on your own server and allow ArchiveHub to post for you. It can't read your
        messages or follow anyone.
      </p>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          start.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Your server
          <input
            className={input}
            value={server}
            placeholder="mastodon.social"
            onChange={(e) => setServer(e.target.value)}
          />
        </label>
        {start.isError && (
          <p className="m-0 text-warning" role="alert">
            {errorText(start.error)}
          </p>
        )}
        <div>
          <button type="submit" className={primary} disabled={!server.trim() || start.isPending}>
            Sign in on Mastodon
          </button>
        </div>
      </form>
    </Card>
  );
}

export function AccountsPage() {
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const accounts = useQuery({ queryKey: ["sharing-accounts"], queryFn: sharingApi.accounts });
  const remove = useMutation({
    mutationFn: (id: string) => sharingApi.disconnect(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sharing-accounts"] }),
  });
  const connected = params.get("connected");
  const error = params.get("error");
  return (
    <Page
      title="Connected accounts"
      intro="Connect Bluesky or Mastodon to post your homepage posts there from ArchiveHub. Other sites open with your words filled in."
    >
      <Link to="/homepage" className="text-sm">
        ← Your homepage
      </Link>
      {connected && (
        <p className="m-0" role="status">
          Connected {connected}.
        </p>
      )}
      {error && (
        <p className="m-0 text-warning" role="alert">
          {error}
        </p>
      )}
      {accounts.data && !accounts.data.enabled && (
        <p className="m-0 text-muted">
          Connecting accounts isn't switched on for this site yet. You can still share by copying,
          or by opening each site with your words filled in.
        </p>
      )}
      {accounts.data && accounts.data.accounts.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-2 p-0" aria-label="Your accounts">
          {accounts.data.accounts.map((a) => (
            <li
              key={a.id}
              className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-surface p-3"
            >
              <span className="font-semibold">{a.platform_name}</span>
              {a.profile_url ? (
                <a href={a.profile_url} {...external}>
                  {a.handle}
                </a>
              ) : (
                <span>{a.handle}</span>
              )}
              {a.needs_reconnect && (
                <span className="text-sm text-warning">Needs connecting again</span>
              )}
              {a.last_used_at && (
                <span className="text-sm text-muted">Last used {when(a.last_used_at)}</span>
              )}
              <button
                type="button"
                className={`${linkButton} ml-auto`}
                onClick={() => {
                  if (
                    window.confirm(
                      `Disconnect ${a.handle}? ArchiveHub forgets its access; what you've posted stays there.`,
                    )
                  )
                    remove.mutate(a.id);
                }}
              >
                Disconnect
              </button>
            </li>
          ))}
        </ul>
      )}
      {accounts.data?.enabled && (
        <div className="grid gap-4 md:grid-cols-2">
          <ConnectBluesky />
          <ConnectMastodon />
        </div>
      )}
    </Page>
  );
}

// --- One post, for each place ------------------------------------------------------------

async function copyText(text: string, html?: string) {
  if (html && typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
    await navigator.clipboard.write([
      new ClipboardItem({
        "text/html": new Blob([html], { type: "text/html" }),
        "text/plain": new Blob([text], { type: "text/plain" }),
      }),
    ]);
    return;
  }
  await navigator.clipboard?.writeText(text);
}

function CopyButton({
  text,
  html,
  label = "Copy",
}: {
  text: string;
  html?: string;
  label?: string;
}) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className={secondary}
      onClick={() => copyText(text, html).then(() => setDone(true))}
    >
      {done ? "Copied" : label}
    </button>
  );
}

interface Choices {
  confirmWarnings: boolean;
  withPictures: boolean;
  picturesAllowed: boolean;
}

function DirectPost({
  postId,
  account,
  text,
  choices,
  already,
}: {
  postId: string;
  account: Account;
  text: string;
  choices: Choices;
  already: boolean;
}) {
  const qc = useQueryClient();
  const send = useMutation({
    mutationFn: () =>
      sharingApi.send(postId, {
        account_id: account.id,
        text,
        with_pictures: choices.withPictures,
        confirm: true,
        confirm_warnings: choices.confirmWarnings,
        pictures_allowed: choices.picturesAllowed,
        again: already,
      }),
    onSettled: () => qc.invalidateQueries({ queryKey: ["share-options", postId] }),
  });
  if (account.needs_reconnect)
    return (
      <Link to="/homepage/sharing" className="text-sm text-warning">
        Connect {account.handle} again to post
      </Link>
    );
  return (
    <span className="flex flex-col items-start gap-1">
      <button
        type="button"
        className={primary}
        disabled={send.isPending || !text.trim()}
        onClick={() => {
          const what = choices.withPictures ? "these words and pictures" : "these words";
          if (
            window.confirm(
              `${already ? "Post again" : "Post"} ${what} to ${account.platform_name} as ${account.handle} now? It will be public there.`,
            )
          )
            send.mutate();
        }}
      >
        {send.isPending ? "Posting…" : `${already ? "Post again" : "Post"} as ${account.handle}`}
      </button>
      {send.isSuccess && (
        <a href={send.data.url} {...external} className="text-sm">
          Posted: see it on {account.platform_name}
        </a>
      )}
      {send.isError && (
        <span className="text-sm text-warning" role="alert">
          {errorText(send.error)}
        </span>
      )}
    </span>
  );
}

function VersionCard({
  v,
  data,
  postId,
  choices,
  locked,
}: {
  v: Version;
  data: ShareOptions;
  postId: string;
  choices: Choices;
  locked: boolean;
}) {
  const [text, setText] = useState(v.text);
  const accounts = data.accounts.filter((a) => a.platform === v.platform);
  const urlChars = accounts[0]?.limits.url_chars ?? 23;
  const count = measure(v.platform, text, urlChars);
  const over = v.limit !== null && count > v.limit;
  const sentTo = new Set(data.shares.filter((s) => s.status === "sent").map((s) => s.destination));
  const share = shareUrl(v, text);
  return (
    <section
      aria-label={v.name}
      className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4"
    >
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="m-0 text-base font-semibold">{v.name}</h3>
        {v.limit !== null && (
          <span className={`text-sm ${over ? "font-semibold text-warning" : "text-muted"}`}>
            {count} of {v.limit}
          </span>
        )}
      </div>
      {v.title && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-medium">Title:</span> <span>{v.title}</span>
          <CopyButton text={v.title} label="Copy title" />
        </div>
      )}
      <label className="sr-only" htmlFor={`share-${v.platform}`}>
        Words for {v.name}
      </label>
      <textarea
        id={`share-${v.platform}`}
        className={textarea}
        rows={Math.min(v.platform === "substack" ? 20 : 12, text.split("\n").length + 2)}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      {over && (
        <p className="m-0 text-sm text-warning">
          Too long for {v.name}: shorten it by {count - (v.limit ?? 0)}.
        </p>
      )}
      <p className="m-0 text-sm text-muted">{v.note}</p>
      <div className="flex flex-wrap items-start gap-2">
        {v.direct &&
          !locked &&
          accounts.map((a) => (
            <DirectPost
              key={a.id}
              postId={postId}
              account={a}
              text={over ? "" : text}
              choices={choices}
              already={sentTo.has(a.handle)}
            />
          ))}
        {v.direct && accounts.length === 0 && data.connect_enabled && (
          <Link to="/homepage/sharing" className={`${secondary} inline-flex items-center`}>
            Connect {v.name}
          </Link>
        )}
        {share && (
          <a
            href={over ? undefined : share}
            aria-disabled={over}
            {...external}
            className={`${secondary} inline-flex items-center no-underline ${over ? "pointer-events-none opacity-60" : ""}`}
          >
            Open {v.name}
          </a>
        )}
        <CopyButton text={text} />
        {v.html && <CopyButton text={text} html={v.html} label="Copy as formatted text" />}
      </div>
    </section>
  );
}

function ToCommunity({ postId, title }: { postId: string; title: string }) {
  const communities = useQuery({
    queryKey: ["communities", "find", "", ""],
    queryFn: () => communitiesApi.list({}),
  });
  const [slug, setSlug] = useState("");
  const [heading, setHeading] = useState(title);
  const send = useMutation({ mutationFn: () => sharingApi.toCommunity(postId, slug, heading, "") });
  return (
    <Card label="Share to a community">
      <h2 className="m-0 text-lg font-semibold">Share to an ArchiveHub community</h2>
      <p className="m-0 text-sm text-muted">
        Posts a link to it in a community, where members can vote and comment.
      </p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="flex flex-col gap-1 text-sm font-medium">
          Community
          <select className={input} value={slug} onChange={(e) => setSlug(e.target.value)}>
            <option value="">Choose…</option>
            {communities.data?.communities.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm font-medium">
          Title there
          <input
            className={input}
            value={heading}
            maxLength={200}
            onChange={(e) => setHeading(e.target.value)}
          />
        </label>
        <button
          type="button"
          className={secondary}
          disabled={!slug || !heading.trim() || send.isPending}
          onClick={() => send.mutate()}
        >
          Share there
        </button>
      </div>
      {send.isSuccess && <Link to={send.data.url}>Shared: see it in the community</Link>}
      {send.isError && (
        <p className="m-0 text-warning" role="alert">
          {errorText(send.error)}
        </p>
      )}
    </Card>
  );
}

export function SharePage() {
  const { postId = "" } = useParams();
  const options = useQuery({
    queryKey: ["share-options", postId],
    queryFn: () => sharingApi.options(postId),
  });
  const [confirmWarnings, setConfirmWarnings] = useState(false);
  const [withPictures, setWithPictures] = useState(true);
  const [picturesAllowed, setPicturesAllowed] = useState(false);
  if (options.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (options.isError)
    return (
      <Page title="Share it elsewhere">
        <p className="m-0 text-warning">{errorText(options.error)}</p>
        <Link to={`/homepage/posts/${postId}`}>Back to the post</Link>
      </Page>
    );
  const d = options.data;
  const restricted = d.pictures.filter((p) => !p.open);
  const blocked = d.blockers.length > 0 || (d.warnings.length > 0 && !confirmWarnings);
  const choices = {
    confirmWarnings,
    withPictures: withPictures && d.pictures.length > 0,
    picturesAllowed,
  };
  return (
    <Page
      title="Share it elsewhere"
      intro="Each version is written for its site. Edit the words before you post or copy them."
    >
      <Link to={`/homepage/posts/${postId}`} className="text-sm">
        ← Back to the post
      </Link>
      {d.link ? (
        <p className="m-0 text-sm">
          Link back:{" "}
          <a href={d.link} {...external} className="break-all">
            {d.link}
          </a>
        </p>
      ) : (
        <p className="m-0 text-sm text-warning">{d.link_note}</p>
      )}
      {d.blockers.length > 0 && (
        <Card label="Fix first">
          <ul className="m-0 pl-5 text-warning">
            {d.blockers.map((b) => (
              <li key={b.text}>{b.text}</li>
            ))}
          </ul>
        </Card>
      )}
      {d.warnings.length > 0 && (
        <Card label="Check before sharing">
          <ul className="m-0 pl-5">
            {d.warnings.map((w) => (
              <li key={w.text}>{w.text}</li>
            ))}
          </ul>
          <label className="flex items-center gap-2 text-sm font-medium">
            <input
              type="checkbox"
              className="size-5"
              checked={confirmWarnings}
              onChange={(e) => setConfirmWarnings(e.target.checked)}
            />
            I've checked these, and they're fine to share on other sites too
          </label>
        </Card>
      )}
      {d.pictures.length > 0 && (
        <Card label="Pictures">
          <label className="flex items-center gap-2 text-sm font-medium">
            <input
              type="checkbox"
              className="size-5"
              checked={withPictures}
              onChange={(e) => setWithPictures(e.target.checked)}
            />
            Include the pictures when posting to Bluesky or Mastodon (up to 4, without camera or
            location data)
          </label>
          {withPictures && restricted.length > 0 && (
            <label className="flex items-center gap-2 text-sm font-medium">
              <input
                type="checkbox"
                className="size-5"
                checked={picturesAllowed}
                onChange={(e) => setPicturesAllowed(e.target.checked)}
              />
              The permission I have for {restricted.map((p) => `“${p.name}”`).join(", ")} covers
              posting on other sites too
            </label>
          )}
        </Card>
      )}
      {blocked && d.blockers.length === 0 && (
        <p className="m-0 text-sm text-muted">Tick the box above to post directly.</p>
      )}
      <div className="flex flex-col gap-4">
        {d.versions.map((v) => (
          <VersionCard
            key={v.platform}
            v={v}
            data={d}
            postId={postId}
            choices={choices}
            locked={blocked}
          />
        ))}
      </div>
      <ToCommunity postId={postId} title={d.title} />
      {d.shares.length > 0 && (
        <Card label="Posted from here">
          <h2 className="m-0 text-lg font-semibold">Posted from here</h2>
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
            {d.shares.map((s) => (
              <li key={s.id}>
                {when(s.created_at)} · {s.destination} ·{" "}
                {s.status === "sent" ? (
                  <a href={s.url} {...external}>
                    Posted
                  </a>
                ) : s.status === "failed" ? (
                  <span className="text-warning">Not posted: {s.error}</span>
                ) : (
                  "Sending"
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}
      <p className="m-0 text-sm">
        <Link to="/homepage/sharing">Connected accounts</Link>
      </p>
    </Page>
  );
}
