/**
 * Write a post, add pictures with their rights, check it and publish it. Publishing needs
 * every blocker fixed, and each warning (a living person named, a private picture)
 * confirmed by you. Chat can draft a post, but only you can publish it.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api, ApiError, archiveApi, uploadFile } from "../../lib/api";
import {
  homepageApi,
  KIND_LABELS,
  previewHtml,
  RIGHTS_LABELS,
  SOURCE_LABELS,
  STATUS_LABELS,
  TOPIC_LABELS,
  type CheckResult,
  type PostKind,
  type Post,
  type PostImage,
  type Rights,
  type WikiTopic,
} from "../../lib/homepage";
import { VideoRecorder } from "./VideoRecorder";

const NOTE_LIMIT = 1000;
const BODY_LABEL: Record<PostKind, string> = {
  note: "What would you like to say?",
  article: "Article",
  photo: "Caption or story",
  video: "About this video",
  wiki: "Page",
};

const input = "min-h-11 rounded-lg border border-control bg-surface px-2 font-normal";
const primary = "min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white";
const secondary = "min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3";
const errorText = (e: unknown, fallback: string) => (e instanceof ApiError ? e.message : fallback);

type Fields = {
  title: string;
  summary: string;
  body: string;
  original_url: string;
  kind: PostKind;
  topic: WikiTopic;
  in_feed: boolean;
};

export function PostEditorPage() {
  const { postId = "" } = useParams();
  const post = useQuery({
    queryKey: ["homepage-post", postId],
    queryFn: () => homepageApi.post(postId),
  });
  if (post.isPending) return <p className="p-8 text-muted">Loading the post…</p>;
  if (post.isError) return <p className="p-8 text-warning">This post couldn&apos;t load.</p>;
  return <Editor key={post.data.id} post={post.data} />;
}

function Editor({ post }: { post: Post }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [edits, setEdits] = useState<Fields | null>(null);
  const [preview, setPreview] = useState(false);
  const [check, setCheck] = useState<CheckResult | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [note, setNote] = useState("");
  const form: Fields = edits ?? {
    title: post.title,
    summary: post.summary,
    body: post.body ?? "",
    original_url: post.original_url,
    kind: post.kind,
    topic: post.topic,
    in_feed: post.in_feed,
  };
  const set = <K extends keyof Fields>(k: K, v: Fields[K]) => setEdits({ ...form, [k]: v });
  const kind = form.kind;
  const words = form.body.length;
  const images = post.images ?? [];
  const refresh = (p?: Post) => {
    if (p) qc.setQueryData(["homepage-post", post.id], p);
    else qc.invalidateQueries({ queryKey: ["homepage-post", post.id] });
    qc.invalidateQueries({ queryKey: ["homepage-posts"] });
    setCheck(null);
    setConfirmed(false);
  };

  const save = useMutation({
    mutationFn: () => homepageApi.edit(post.id, form),
    onSuccess: (p) => {
      setEdits(null);
      refresh(p);
    },
  });
  const runCheck = useMutation({
    mutationFn: async () => {
      if (edits) {
        refresh(await homepageApi.edit(post.id, form));
        setEdits(null);
      }
      return homepageApi.check(post.id);
    },
    onSuccess: setCheck,
  });
  const publish = useMutation({
    mutationFn: () => homepageApi.publish(post.id, confirmed),
    onSuccess: (p) => {
      refresh(p);
      setNote(p.note ?? "Published.");
    },
  });
  const unpublish = useMutation({
    mutationFn: () => homepageApi.unpublish(post.id),
    onSuccess: (p) => {
      refresh(p);
      setNote("Taken down. Its address no longer shows the post.");
    },
  });
  const remove = useMutation({
    mutationFn: () => homepageApi.remove(post.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["homepage-posts"] });
      navigate("/homepage");
    },
  });
  const insert = (markdown: string) => set("body", `${form.body.trimEnd()}\n\n${markdown}\n`);

  return (
    <div className="mx-auto flex w-full max-w-[860px] flex-col gap-4 px-4 py-8 sm:px-10">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link to="/homepage">‹ Your homepage</Link>
        <span className="text-sm text-muted">
          {STATUS_LABELS[post.status]} · {SOURCE_LABELS[post.source]}
          {post.status === "published" && (
            <>
              {" · "}
              <a href={post.url} target="_blank" rel="noreferrer">
                View
              </a>
            </>
          )}
        </span>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm font-medium">
          Kind of post
          <select
            className={input}
            value={kind}
            onChange={(e) => set("kind", e.target.value as PostKind)}
          >
            {(Object.keys(KIND_LABELS) as PostKind[]).map((k) => (
              <option key={k} value={k}>
                {KIND_LABELS[k]}
              </option>
            ))}
          </select>
        </label>
        {kind === "wiki" && (
          <label className="flex flex-col gap-1 text-sm font-medium">
            About
            <select
              className={input}
              value={form.topic}
              onChange={(e) => set("topic", e.target.value as WikiTopic)}
            >
              <option value="">Choose…</option>
              {Object.entries(TOPIC_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        {kind === "article" && (
          <label className="flex min-h-11 items-center gap-2 text-sm font-medium">
            <input
              type="checkbox"
              className="size-5"
              checked={!form.in_feed}
              onChange={(e) => set("in_feed", !e.target.checked)}
            />
            Only on my Blog page (not in the homepage feed)
          </label>
        )}
      </div>
      {kind !== "note" && (
        <label className="flex flex-col gap-1 text-sm font-medium">
          Title
          <input
            className={`${input} font-serif text-xl`}
            value={form.title}
            onChange={(e) => set("title", e.target.value)}
          />
        </label>
      )}
      {kind !== "note" && (
        <label className="flex flex-col gap-1 text-sm font-medium">
          Summary (shown on your homepage and when shared)
          <input
            className={input}
            value={form.summary}
            onChange={(e) => set("summary", e.target.value)}
          />
        </label>
      )}
      <div className="flex flex-col gap-1">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm font-medium">{preview ? "Preview" : BODY_LABEL[kind]}</span>
          <button type="button" className={secondary} onClick={() => setPreview(!preview)}>
            {preview ? "Edit" : "Preview"}
          </button>
        </div>
        {preview ? (
          <article
            aria-label="Preview"
            className="post-preview rounded-lg border border-line bg-surface p-4 [&_blockquote]:border-l-4 [&_blockquote]:border-line [&_blockquote]:pl-3 [&_figure]:m-0 [&_img]:max-w-full"
            // previewHtml escapes everything first and only adds the subset's tags
            dangerouslySetInnerHTML={{ __html: previewHtml(form.body, images) }}
          />
        ) : (
          <textarea
            aria-label={BODY_LABEL[kind]}
            className={`${input} ${kind === "note" ? "min-h-32 text-lg" : kind === "photo" || kind === "video" ? "min-h-32" : "min-h-72"} p-3 leading-relaxed`}
            value={form.body}
            onChange={(e) => set("body", e.target.value)}
          />
        )}
        {kind === "note" && (
          <p
            role="status"
            className={`m-0 text-sm ${words > NOTE_LIMIT ? "font-semibold text-warning" : "text-muted"}`}
          >
            {words} of {NOTE_LIMIT} characters
            {words > 280 && words <= NOTE_LIMIT && " · longer than X allows, so X gets a link"}
          </p>
        )}
        <p className="m-0 text-xs text-muted">
          {kind === "wiki" && "[[Another wiki page]] links to it · "}
          ## Heading · ### Smaller heading · &gt; Quotation · - List item · **bold** · *italic* ·
          [link text](https://…)
        </p>
      </div>
      {kind !== "note" && (
        <label className="flex flex-col gap-1 text-sm font-medium">
          If this was first published elsewhere, its address there
          <input
            className={input}
            value={form.original_url}
            placeholder="https://"
            onChange={(e) => set("original_url", e.target.value)}
          />
          <span className="font-normal text-muted">
            Search engines are then told the original is the main copy.
          </span>
        </label>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className={secondary}
          disabled={!edits || save.isPending}
          onClick={() => save.mutate()}
        >
          {edits ? "Save draft" : "Saved"}
        </button>
        {save.isError && (
          <span role="alert" className="text-sm text-warning">
            {errorText(save.error, "Couldn't save.")}
          </span>
        )}
      </div>

      {kind === "wiki" && <WikiHistory postId={post.id} />}

      <Pictures
        post={post}
        kind={kind}
        images={images}
        onInsert={insert}
        onChange={() => refresh()}
      />

      <section
        aria-label="Check and publish"
        className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4"
      >
        <h2 className="m-0 text-lg font-semibold">Check and publish</h2>
        {post.status === "published" ? (
          <>
            <p className="m-0">
              This post is public. Editing it takes it back to a draft, so changes are checked too.
            </p>
            <div className="flex flex-wrap gap-3">
              <button type="button" className={secondary} onClick={() => unpublish.mutate()}>
                Take it down
              </button>
            </div>
            <SocialText postId={post.id} />
          </>
        ) : (
          <>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                className={secondary}
                disabled={runCheck.isPending}
                onClick={() => runCheck.mutate()}
              >
                Check before publishing
              </button>
            </div>
            {runCheck.isError && (
              <p role="alert" className="m-0 text-warning">
                {errorText(runCheck.error, "The check failed.")}
              </p>
            )}
            {check && <CheckList check={check} confirmed={confirmed} onConfirm={setConfirmed} />}
            {check?.ok && (
              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  className={primary}
                  disabled={(check.warnings.length > 0 && !confirmed) || publish.isPending}
                  onClick={() => publish.mutate()}
                >
                  Approve and publish
                </button>
              </div>
            )}
            {publish.isError && (
              <p role="alert" className="m-0 text-warning">
                {errorText(publish.error, "Couldn't publish.")}
              </p>
            )}
          </>
        )}
        {note && (
          <p role="status" className="m-0 font-medium text-accent">
            {note}
          </p>
        )}
      </section>

      <div>
        <button
          type="button"
          className={`${secondary} text-warning`}
          onClick={() => {
            if (window.confirm("Delete this post? This can't be undone.")) remove.mutate();
          }}
        >
          Delete post
        </button>
      </div>
    </div>
  );
}

function CheckList({
  check,
  confirmed,
  onConfirm,
}: {
  check: CheckResult;
  confirmed: boolean;
  onConfirm: (v: boolean) => void;
}) {
  return (
    <div className="flex flex-col gap-2">
      {check.blockers.length === 0 && check.warnings.length === 0 && (
        <p className="m-0 font-medium text-accent">Nothing to fix. Ready to publish.</p>
      )}
      {check.blockers.length > 0 && (
        <div>
          <h3 className="m-0 text-base font-semibold text-warning">Fix before publishing</h3>
          <ul className="m-0 pl-5">
            {check.blockers.map((b, i) => (
              <li key={i}>{b.text}</li>
            ))}
          </ul>
        </div>
      )}
      {check.warnings.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="m-0 text-base font-semibold">Check these</h3>
          <ul className="m-0 pl-5">
            {check.warnings.map((w, i) => (
              <li key={i}>{w.text}</li>
            ))}
          </ul>
          {check.ok && (
            <label className="flex items-center gap-2 font-medium">
              <input
                type="checkbox"
                className="size-5"
                checked={confirmed}
                onChange={(e) => onConfirm(e.target.checked)}
              />
              I&apos;ve checked these and want to publish
            </label>
          )}
        </div>
      )}
    </div>
  );
}

function Pictures({
  post,
  kind,
  images,
  onInsert,
  onChange,
}: {
  post: Post;
  kind: PostKind;
  images: PostImage[];
  onInsert: (markdown: string) => void;
  onChange: () => void;
}) {
  const [choosing, setChoosing] = useState(false);
  const [error, setError] = useState("");
  const attach = async (fileId: string, name: string) => {
    const r = await homepageApi.attach(post.id, {
      file_id: fileId,
      caption: "",
      rights: "unclear",
      credit: "",
    });
    // Pictures and videos posts show their media anyway; others place it in the words.
    if (kind !== "photo" && kind !== "video")
      onInsert(r.markdown.replace(/^!\[[^\]]*\]/, `![${name}]`));
    onChange();
  };
  const uploadAndAttach = async (file: File) => {
    const { id } = await homepageApi.uploadsProject();
    const f = await uploadFile(id, file);
    if (f.status === "failed")
      throw new ApiError(422, f.status_detail || "That file couldn't be used.");
    await attach(f.id, f.name);
  };
  const title = kind === "video" ? "Video" : "Pictures and videos";
  return (
    <section
      aria-label={title}
      className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="m-0 text-lg font-semibold">{title}</h2>
        <div className="flex flex-wrap gap-2">
          <label className={`${secondary} inline-flex items-center`}>
            Upload
            <input
              type="file"
              className="sr-only"
              accept={kind === "video" ? "video/*" : "image/*,video/*"}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f)
                  uploadAndAttach(f).catch((x) => setError(errorText(x, "The upload failed.")));
                e.target.value = "";
              }}
            />
          </label>
          <button type="button" className={secondary} onClick={() => setChoosing(!choosing)}>
            {choosing ? "Done" : "Choose from your Archive"}
          </button>
        </div>
      </div>
      <p className="m-0 text-sm text-muted">
        Say whose each picture or video is before publishing. Pictures are shown from a smaller copy
        with camera details (including any location) removed.
      </p>
      {(kind === "video" || kind === "note") && (
        <VideoRecorder
          onKeep={(file) =>
            uploadAndAttach(file).catch((x) => {
              setError(errorText(x, "The recording couldn't be saved."));
              throw x;
            })
          }
        />
      )}
      {error && (
        <p role="alert" className="m-0 text-sm text-warning">
          {error}
        </p>
      )}
      {images.map((i) => (
        <ImageRow key={i.id} postId={post.id} image={i} onInsert={onInsert} onChange={onChange} />
      ))}
      {choosing && <Chooser attached={new Set(images.map((i) => i.file_id))} onPick={attach} />}
    </section>
  );
}

function ImageRow({
  postId,
  image,
  onInsert,
  onChange,
}: {
  postId: string;
  image: PostImage;
  onInsert: (markdown: string) => void;
  onChange: () => void;
}) {
  const [edits, setEdits] = useState<{ caption: string; rights: Rights; credit: string } | null>(
    null,
  );
  const form = edits ?? { caption: image.caption, rights: image.rights, credit: image.credit };
  const save = useMutation({
    mutationFn: () => homepageApi.attach(postId, { file_id: image.file_id, ...form }),
    onSuccess: () => {
      setEdits(null);
      onChange();
    },
  });
  const detach = useMutation({
    mutationFn: () => homepageApi.detach(postId, image.id),
    onSuccess: onChange,
  });
  const needsCredit = form.rights === "permission" || form.rights === "public_domain";
  return (
    <div className="flex flex-wrap gap-3 border-t border-line-soft pt-3">
      {image.file_kind === "video" ? (
        <span
          className="flex h-24 w-24 items-center justify-center rounded bg-ink text-2xl text-white"
          aria-hidden
        >
          ▶
        </span>
      ) : (
        <Thumb fileId={image.file_id} />
      )}
      <div className="flex min-w-60 flex-1 flex-col gap-2">
        <span className="text-sm font-medium">
          {image.file_name}
          {image.visibility === "private" && (
            <span className="ml-2 text-private">Private in your Archive</span>
          )}
        </span>
        <input
          aria-label={`Caption for ${image.file_name}`}
          className={input}
          placeholder="Caption"
          value={form.caption}
          onChange={(e) => setEdits({ ...form, caption: e.target.value })}
        />
        <select
          aria-label={`Rights for ${image.file_name}`}
          className={input}
          value={form.rights}
          onChange={(e) => setEdits({ ...form, rights: e.target.value as Rights })}
        >
          {(Object.keys(RIGHTS_LABELS) as Rights[]).map((r) => (
            <option key={r} value={r}>
              {RIGHTS_LABELS[r]}
            </option>
          ))}
        </select>
        {needsCredit && (
          <input
            aria-label={`Credit for ${image.file_name}`}
            className={input}
            placeholder="Credit: who made it, and where it's from"
            value={form.credit}
            onChange={(e) => setEdits({ ...form, credit: e.target.value })}
          />
        )}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={secondary}
            disabled={!edits}
            onClick={() => save.mutate()}
          >
            Save picture details
          </button>
          <button
            type="button"
            className={secondary}
            onClick={() =>
              onInsert(`![${form.caption || image.file_name}](image:${image.file_id})`)
            }
          >
            Put in post
          </button>
          <button type="button" className={secondary} onClick={() => detach.mutate()}>
            Remove
          </button>
        </div>
      </div>
    </div>
  );
}

function Chooser({
  attached,
  onPick,
}: {
  attached: Set<string>;
  onPick: (fileId: string, name: string) => Promise<void>;
}) {
  const projects = useQuery({ queryKey: ["projects"], queryFn: api.projects });
  const [chosen, setChosen] = useState("");
  const projectId = chosen || projects.data?.[0]?.id || "";
  const files = useQuery({
    queryKey: ["archive-files", projectId, "all"],
    queryFn: () => archiveApi.files(projectId),
    enabled: !!projectId,
  });
  const pictures = (files.data ?? []).filter(
    (f) => ((f.has_preview && f.kind === "image") || f.kind === "video") && !attached.has(f.id),
  );
  const [error, setError] = useState("");
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-tint p-3">
      {(projects.data?.length ?? 0) > 1 && (
        <label className="flex flex-col gap-1 text-sm font-medium">
          Project
          <select className={input} value={projectId} onChange={(e) => setChosen(e.target.value)}>
            {projects.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        </label>
      )}
      {files.isSuccess && pictures.length === 0 && (
        <p className="m-0 text-sm text-muted">
          {(files.data ?? []).some((f) => attached.has(f.id))
            ? "Every picture here is already in this post."
            : "No pictures here yet. Upload them in the Archive first."}
        </p>
      )}
      <div className="grid grid-cols-3 gap-2 sm:grid-cols-5">
        {pictures.map((f) => (
          <button
            key={f.id}
            type="button"
            className="cursor-pointer rounded border border-line bg-surface p-1 text-left text-xs"
            onClick={() =>
              onPick(f.id, f.name).catch((e) => setError(errorText(e, "Couldn't add it.")))
            }
          >
            {f.kind === "video" ? (
              <span
                className="flex aspect-square w-full items-center justify-center rounded bg-ink text-2xl text-white"
                aria-hidden
              >
                ▶
              </span>
            ) : (
              <img
                src={`/api/v1/files/${f.id}/preview`}
                alt=""
                className="aspect-square w-full rounded object-cover"
              />
            )}
            <span className="block truncate">{f.name}</span>
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="m-0 text-sm text-warning">
          {error}
        </p>
      )}
    </div>
  );
}

function SocialText({ postId }: { postId: string }) {
  const social = useQuery({
    queryKey: ["homepage-social", postId],
    queryFn: () => homepageApi.social(postId),
  });
  const [copied, setCopied] = useState("");
  if (!social.data) return null;
  return (
    <div className="flex flex-col gap-2">
      <h3 className="m-0 text-base font-semibold">Share it</h3>
      <p className="m-0 text-sm text-muted">{social.data.note}</p>
      {social.data.posts.map((s) => (
        <div key={s.for} className="flex flex-col gap-1">
          <span className="text-sm font-medium">
            {s.for}
            {s.limit && (
              <span className="font-normal text-muted">
                {" "}
                · {s.text.length} of {s.limit} characters
              </span>
            )}
          </span>
          <textarea
            readOnly
            aria-label={s.for}
            className={`${input} min-h-20 p-2`}
            value={s.text}
          />
          <div>
            <button
              type="button"
              className={secondary}
              onClick={() => navigator.clipboard?.writeText(s.text).then(() => setCopied(s.for))}
            >
              {copied === s.for ? "Copied" : "Copy"}
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

function WikiHistory({ postId }: { postId: string }) {
  const [open, setOpen] = useState(false);
  const revs = useQuery({
    queryKey: ["homepage-revisions", postId],
    queryFn: () => homepageApi.revisions(postId),
    enabled: open,
  });
  return (
    <details
      onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}
      className="rounded-lg border border-line bg-surface p-3"
    >
      <summary className="cursor-pointer font-medium">Earlier versions</summary>
      {revs.data?.length === 0 && (
        <p className="m-0 text-sm text-muted">No earlier versions yet.</p>
      )}
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {revs.data?.map((r) => (
          <li key={r.id} className="border-t border-line-soft pt-2 text-sm">
            <strong>{new Date(r.at).toLocaleString("en-GB")}</strong>
            {r.by_chat && " · drafted in chat"}
            <pre className="m-0 mt-1 max-h-40 overflow-auto whitespace-pre-wrap font-sans">
              {r.body}
            </pre>
          </li>
        ))}
      </ul>
    </details>
  );
}

/** A new upload's preview is made in the background: until it exists, say so and retry. */
function Thumb({ fileId }: { fileId: string }) {
  const [tries, setTries] = useState(0);
  const [missing, setMissing] = useState(false);
  return (
    <span className="relative flex h-24 w-24 items-center justify-center rounded bg-tint text-center text-xs text-muted">
      {missing && "Preparing preview…"}
      <img
        key={tries}
        src={`/api/v1/files/${fileId}/preview${tries ? `?try=${tries}` : ""}`}
        alt=""
        onLoad={() => setMissing(false)}
        onError={() => {
          setMissing(true);
          if (tries < 10) window.setTimeout(() => setTries((t) => t + 1), 1500);
        }}
        className={`absolute inset-0 h-24 w-24 rounded object-cover ${missing ? "invisible" : ""}`}
      />
    </span>
  );
}
