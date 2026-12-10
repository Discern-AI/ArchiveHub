/** Create a post in a community: text, a link, a picture or a video. */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import {
  communitiesApi,
  KIND_LABELS,
  RIGHTS_LABELS,
  type CommunityDetail,
  type PostKind,
  type Rights,
} from "../../lib/communities";
import { PicturePickerInline } from "../homepage/PicturePicker";
import { Card, errorText, input, primary, secondary, textarea } from "../connect/ui";

export function Composer({
  community,
  onCancel,
}: {
  community: CommunityDetail;
  onCancel: () => void;
}) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [kind, setKind] = useState<PostKind>("text");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [link, setLink] = useState("");
  const [file, setFile] = useState("");
  const [rights, setRights] = useState<Rights | "">("");
  const [credit, setCredit] = useState("");
  const [flair, setFlair] = useState("");
  const media = kind === "image" || kind === "video";
  const send = useMutation({
    mutationFn: () =>
      communitiesApi.newPost(community.slug, {
        title,
        kind,
        body,
        link_url: kind === "link" ? link.trim() : "",
        media_file_id: media ? file || null : null,
        media_rights: media ? rights : "",
        media_credit: media ? credit : "",
        flair_id: flair || null,
      }),
    onSuccess: (p) => {
      qc.invalidateQueries({ queryKey: ["community", community.slug] });
      qc.invalidateQueries({ queryKey: ["feed"] });
      navigate(`/forums/threads/${p.id}`);
    },
  });
  const ready =
    title.trim() &&
    (kind !== "link" || link.trim()) &&
    (!media || (file && rights && (rights === "own" || credit.trim())));
  return (
    <Card label="Create a post">
      <h2 className="m-0 text-lg font-semibold">Create a post in {community.name}</h2>
      <div role="tablist" aria-label="Kind of post" className="flex flex-wrap gap-1">
        {(Object.keys(KIND_LABELS) as PostKind[]).map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={kind === k}
            onClick={() => {
              setKind(k);
              setFile("");
            }}
            className={`min-h-10 cursor-pointer rounded-lg border px-3 text-sm ${kind === k ? "border-accent bg-selected font-semibold" : "border-line bg-surface"}`}
          >
            {KIND_LABELS[k]}
          </button>
        ))}
      </div>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          send.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Title
          <input
            className={input}
            value={title}
            maxLength={200}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        {kind === "link" && (
          <label className="flex flex-col gap-1 text-sm font-medium">
            Link
            <input
              className={input}
              type="url"
              inputMode="url"
              placeholder="https://"
              value={link}
              onChange={(e) => setLink(e.target.value)}
            />
          </label>
        )}
        {media && (
          <fieldset className="m-0 flex flex-col gap-2 rounded-lg border border-line-soft p-3">
            <legend className="px-1 text-sm font-medium">
              {kind === "image" ? "Picture" : "Video"}
            </legend>
            <PicturePickerInline value={file} onPick={setFile} accept={kind} />
            <label className="flex flex-col gap-1 text-sm font-medium">
              Can you share it?
              <select
                className={input}
                value={rights}
                onChange={(e) => setRights(e.target.value as Rights | "")}
              >
                <option value="">Choose…</option>
                {(Object.keys(RIGHTS_LABELS) as Rights[]).map((r) => (
                  <option key={r} value={r}>
                    {RIGHTS_LABELS[r]}
                  </option>
                ))}
              </select>
            </label>
            {rights && rights !== "own" && (
              <label className="flex flex-col gap-1 text-sm font-medium">
                Credit
                <input
                  className={input}
                  value={credit}
                  maxLength={300}
                  placeholder="Who made it, and where it's held"
                  onChange={(e) => setCredit(e.target.value)}
                />
              </label>
            )}
            <p className="m-0 text-xs text-muted">
              {kind === "image"
                ? "Pictures are shown without their camera and location data."
                : "Videos are shared as they are, and can carry the place they were recorded."}{" "}
              Check no one who may be living can be identified without their agreement.
            </p>
          </fieldset>
        )}
        <label className="flex flex-col gap-1 text-sm font-medium">
          {kind === "text" ? "Text" : "Text (optional)"}
          <textarea className={textarea} value={body} onChange={(e) => setBody(e.target.value)} />
          <span className="font-normal text-muted">
            Say how you know things, and leave out details of people who may be living.
          </span>
        </label>
        {community.flairs.length > 0 && (
          <label className="flex flex-col gap-1 text-sm font-medium">
            Flair
            <select className={input} value={flair} onChange={(e) => setFlair(e.target.value)}>
              <option value="">None</option>
              {community.flairs.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
          </label>
        )}
        {send.isError && <p className="m-0 text-warning">{errorText(send.error)}</p>}
        <div className="flex gap-2">
          <button type="submit" className={primary} disabled={!ready || send.isPending}>
            Post
          </button>
          <button type="button" className={secondary} onClick={onCancel}>
            Cancel
          </button>
        </div>
      </form>
    </Card>
  );
}
