/** The settings form for one widget, built from the server's description of its fields. */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  homepageApi,
  KIND_LABELS,
  TOPIC_LABELS,
  type FieldSpec,
  type PostKind,
  type Widget,
  type WidgetSpec,
} from "../../lib/homepage";
import { PicturePickerInline } from "./PicturePicker";

const input = "min-h-10 rounded-lg border border-control bg-surface px-2 font-normal";

const NAMES: Record<string, string> = {
  heading: "Heading",
  text: "Words",
  photo: "Photo",
  kinds: "Kinds of post to show",
  limit: "How many to show",
  show_summaries: "Show summaries",
  columns: "Columns",
  topic: "Only this topic",
  post: "Post to feature",
  items: "Items",
};

type Link = { label: string; url: string };
type Moment = { when: string; text: string };

export function WidgetSettings({
  widget,
  spec,
  onSave,
  onClose,
}: {
  widget: Widget;
  spec: WidgetSpec | undefined;
  onSave: (settings: Record<string, unknown>) => void;
  onClose: () => void;
}) {
  const [values, setValues] = useState<Record<string, unknown>>(() =>
    structuredClone(widget.settings),
  );
  const [dirty, setDirty] = useState(false);
  if (!spec) return <p className="m-0">This widget can&apos;t be changed here.</p>;
  const set = (k: string, v: unknown) => {
    setValues({ ...values, [k]: v });
    setDirty(true);
  };
  return (
    <form
      aria-label={`${spec.label} settings`}
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        onSave(values);
        setDirty(false);
      }}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="m-0 text-lg font-semibold">{spec.label}</h2>
        <button
          type="button"
          onClick={onClose}
          className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm"
        >
          Close
        </button>
      </div>
      <p className="m-0 text-sm text-muted">{spec.help}</p>
      {Object.entries(spec.fields).map(([k, f]) => (
        <Field key={k} name={k} spec={f} value={values[k]} onChange={(v) => set(k, v)} />
      ))}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={!dirty}
          className="min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white disabled:opacity-50"
        >
          {dirty ? "Save widget" : "Saved"}
        </button>
      </div>
    </form>
  );
}

function Field({
  name,
  spec,
  value,
  onChange,
}: {
  name: string;
  spec: FieldSpec;
  value: unknown;
  onChange: (v: unknown) => void;
}) {
  const label = NAMES[name] ?? name;
  switch (spec.type) {
    case "str":
      return (
        <label className="flex flex-col gap-1 text-sm font-semibold">
          {label}
          <input
            className={input}
            value={String(value ?? "")}
            onChange={(e) => onChange(e.target.value)}
          />
        </label>
      );
    case "text":
      return (
        <label className="flex flex-col gap-1 text-sm font-semibold">
          {label}
          <textarea
            className={`${input} min-h-32 p-2`}
            value={String(value ?? "")}
            onChange={(e) => onChange(e.target.value)}
          />
          <span className="font-normal text-muted">
            **bold**, *italic*, [link](https://…), [[Wiki page]]
          </span>
        </label>
      );
    case "int":
      return (
        <label className="flex flex-col gap-1 text-sm font-semibold">
          {label}
          <input
            type="number"
            min={1}
            className={input}
            value={Number(value ?? 1)}
            onChange={(e) => onChange(Number(e.target.value))}
          />
        </label>
      );
    case "bool":
      return (
        <label className="flex items-center gap-2 text-sm font-semibold">
          <input
            type="checkbox"
            className="size-5"
            checked={!!value}
            onChange={(e) => onChange(e.target.checked)}
          />
          {label}
        </label>
      );
    case "choice":
      return (
        <label className="flex flex-col gap-1 text-sm font-semibold">
          {label}
          <select
            className={input}
            value={String(value ?? "")}
            onChange={(e) => onChange(e.target.value)}
          >
            {(spec.options ?? []).map((o) => (
              <option key={o} value={o}>
                {o ? (TOPIC_LABELS[o as keyof typeof TOPIC_LABELS] ?? o) : "Any"}
              </option>
            ))}
          </select>
        </label>
      );
    case "kinds": {
      const chosen = Array.isArray(value) ? (value as string[]) : [];
      return (
        <fieldset className="m-0 flex flex-col gap-1 border-0 p-0">
          <legend className="text-sm font-semibold">{label}</legend>
          {(Object.keys(KIND_LABELS) as PostKind[]).map((k) => (
            <label key={k} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-5"
                checked={chosen.includes(k)}
                onChange={(e) =>
                  onChange(e.target.checked ? [...chosen, k] : chosen.filter((c) => c !== k))
                }
              />
              {KIND_LABELS[k]}
            </label>
          ))}
        </fieldset>
      );
    }
    case "file":
      return (
        <div className="flex flex-col gap-1">
          <span className="text-sm font-semibold">{label}</span>
          <PicturePickerInline value={String(value ?? "")} onPick={onChange} />
        </div>
      );
    case "post":
      return <PostChoice label={label} value={String(value ?? "")} onChange={onChange} />;
    case "links":
      return <LinksEditor items={(value as Link[]) ?? []} onChange={onChange} />;
    case "timeline":
      return <TimelineEditor items={(value as Moment[]) ?? []} onChange={onChange} />;
  }
}

function PostChoice({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  const posts = useQuery({ queryKey: ["homepage-posts"], queryFn: homepageApi.posts });
  const published = (posts.data ?? []).filter((p) => p.status === "published");
  return (
    <label className="flex flex-col gap-1 text-sm font-semibold">
      {label}
      <select className={input} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose a published post</option>
        {published.map((p) => (
          <option key={p.id} value={p.id}>
            {p.title} ({KIND_LABELS[p.kind]})
          </option>
        ))}
      </select>
    </label>
  );
}

function LinksEditor({ items, onChange }: { items: Link[]; onChange: (v: Link[]) => void }) {
  const set = (i: number, k: keyof Link, v: string) =>
    onChange(items.map((it, n) => (n === i ? { ...it, [k]: v } : it)));
  return (
    <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
      <legend className="text-sm font-semibold">Links</legend>
      {items.map((it, i) => (
        <div key={i} className="flex flex-col gap-1 rounded border border-line p-2">
          <input
            aria-label={`Link ${i + 1} words`}
            placeholder="Words, e.g. My Bluesky"
            className={input}
            value={it.label}
            onChange={(e) => set(i, "label", e.target.value)}
          />
          <input
            aria-label={`Link ${i + 1} address`}
            placeholder="https://"
            className={input}
            value={it.url}
            onChange={(e) => set(i, "url", e.target.value)}
          />
          <button
            type="button"
            className="self-start text-sm text-warning"
            onClick={() => onChange(items.filter((_, n) => n !== i))}
          >
            Remove
          </button>
        </div>
      ))}
      <button
        type="button"
        className="min-h-9 cursor-pointer self-start rounded border border-control bg-surface px-2 text-sm"
        onClick={() => onChange([...items, { label: "", url: "" }])}
      >
        + Add a link
      </button>
    </fieldset>
  );
}

function TimelineEditor({ items, onChange }: { items: Moment[]; onChange: (v: Moment[]) => void }) {
  const set = (i: number, k: keyof Moment, v: string) =>
    onChange(items.map((it, n) => (n === i ? { ...it, [k]: v } : it)));
  return (
    <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
      <legend className="text-sm font-semibold">Dates and events</legend>
      {items.map((it, i) => (
        <div key={i} className="flex flex-wrap gap-1 rounded border border-line p-2">
          <input
            aria-label={`Event ${i + 1} date`}
            placeholder="1851"
            className={`${input} w-24`}
            value={it.when}
            onChange={(e) => set(i, "when", e.target.value)}
          />
          <input
            aria-label={`Event ${i + 1} text`}
            placeholder="What happened"
            className={`${input} min-w-0 flex-1`}
            value={it.text}
            onChange={(e) => set(i, "text", e.target.value)}
          />
          <button
            type="button"
            aria-label={`Remove event ${i + 1}`}
            className="text-sm text-warning"
            onClick={() => onChange(items.filter((_, n) => n !== i))}
          >
            ✕
          </button>
        </div>
      ))}
      <button
        type="button"
        className="min-h-9 cursor-pointer self-start rounded border border-control bg-surface px-2 text-sm"
        onClick={() => onChange([...items, { when: "", text: "" }])}
      >
        + Add a date
      </button>
    </fieldset>
  );
}
