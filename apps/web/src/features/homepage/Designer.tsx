/**
 * The homepage designer: pages along the top, the page's widgets in a grid you can drag
 * (with a mouse, touch, or the keyboard: focus a handle, press Space, use the arrows),
 * settings for the chosen widget, and the look. Everything changes a draft, which you
 * preview and then publish. Chat changes the same draft, and every change can be undone.
 */
import {
  closestCenter,
  DndContext,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  arrayMove,
  rectSortingStrategy,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { ApiError } from "../../lib/api";
import {
  homepageApi,
  newWidget,
  type Design,
  type Layout,
  type Widget,
  type WidgetSpec,
  type Width,
} from "../../lib/homepage";
import { PicturePickerInline } from "./PicturePicker";
import { WidgetSettings } from "./WidgetSettings";

const primary =
  "min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white disabled:opacity-50";
const secondary =
  "min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3 disabled:opacity-50";
const SPAN: Record<Width, string> = {
  full: "sm:col-span-6",
  half: "sm:col-span-3",
  third: "sm:col-span-2",
};
const ACCENTS: Record<string, string> = {
  green: "#1f5c4d",
  blue: "#24507a",
  plum: "#6b3fa0",
  rust: "#9a4614",
  ink: "#14322c",
};

export function DesignerPage() {
  const design = useQuery({ queryKey: ["homepage-design"], queryFn: homepageApi.design });
  if (design.isPending) return <p className="p-8 text-muted">Loading your design…</p>;
  if (design.isError)
    return (
      <p className="p-8">
        Set up your homepage first, on <Link to="/homepage">Your homepage</Link>.
      </p>
    );
  return <Designer design={design.data} />;
}

function Designer({ design }: { design: Design }) {
  const qc = useQueryClient();
  const [pageSlug, setPageSlug] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [panel, setPanel] = useState<"add" | "look" | "pages" | "history">("add");
  const [message, setMessage] = useState("");
  const draft = design.draft;
  const page = draft.pages.find((p) => p.slug === pageSlug) ?? draft.pages[0];
  const specs = Object.fromEntries(design.catalogue.map((c) => [c.type, c]));
  const widget = page.widgets.find((w) => w.id === selected) ?? null;

  const done = (d: Design) => qc.setQueryData(["homepage-design"], d);
  const fail = (e: unknown) =>
    setMessage(e instanceof ApiError ? e.message : "That change couldn't be saved.");
  const save = useMutation({
    mutationFn: ({ layout, note }: { layout: Layout; note: string }) =>
      homepageApi.saveDesign(layout, note),
    onMutate: ({ layout }) => {
      // Show the change straight away; the server's checked version replaces it.
      qc.setQueryData(["homepage-design"], { ...design, draft: layout, unpublished_changes: true });
      setMessage("");
    },
    onSuccess: done,
    onError: (e) => {
      qc.invalidateQueries({ queryKey: ["homepage-design"] });
      fail(e);
    },
  });
  const action = (fn: () => Promise<Design>, after?: (d: Design) => void) => () =>
    fn()
      .then((d) => {
        done(d);
        setMessage(d.note ?? "");
        after?.(d);
      })
      .catch(fail);

  const change = (note: string, edit: (l: Layout) => void) => {
    const layout = structuredClone(draft);
    edit(layout);
    save.mutate({ layout, note });
  };
  const onPage = (l: Layout) => l.pages.find((p) => p.slug === page.slug)!;

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 200, tolerance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const onDragEnd = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return;
    change("Moved a widget", (l) => {
      const p = onPage(l);
      const from = p.widgets.findIndex((w) => w.id === active.id);
      const to = p.widgets.findIndex((w) => w.id === over.id);
      p.widgets = arrayMove(p.widgets, from, to);
    });
  };

  const addWidget = (spec: WidgetSpec) => {
    const w = newWidget(spec);
    change(`Added ${spec.label}`, (l) => onPage(l).widgets.push(w));
    setSelected(w.id);
  };

  return (
    <div className="flex w-full flex-col gap-4 px-4 py-6 sm:px-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col">
          <Link to="/homepage" className="text-sm">
            ‹ Your homepage
          </Link>
          <h1 className="m-0 font-serif text-[28px] font-semibold">Design your homepage</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span role="status" className="text-sm text-muted">
            {save.isPending
              ? "Saving…"
              : design.unpublished_changes
                ? "Draft has changes not yet published"
                : "Everything is published"}
          </span>
          <button
            type="button"
            className={secondary}
            disabled={!design.history.some((h) => !h.published)}
            onClick={action(homepageApi.undoDesign)}
          >
            Undo
          </button>
          <a
            href={design.preview_url}
            target="_blank"
            rel="noreferrer"
            className={`${secondary} inline-flex items-center no-underline`}
          >
            Preview
          </a>
          <button
            type="button"
            className={secondary}
            disabled={!design.unpublished_changes}
            onClick={() => {
              if (window.confirm("Throw away the changes since you last published?"))
                action(homepageApi.discardDesign)();
            }}
          >
            Discard changes
          </button>
          <button
            type="button"
            className={primary}
            disabled={!design.unpublished_changes || save.isPending}
            onClick={action(homepageApi.publishDesign, (d) =>
              setMessage(d.note ?? "Published. Your homepage now looks like this."),
            )}
          >
            Publish design
          </button>
        </div>
      </header>
      {message && (
        <p role="alert" className="m-0 rounded-lg bg-tint p-2 text-sm">
          {message}
        </p>
      )}

      <nav aria-label="Pages to design" className="flex flex-wrap gap-1 border-b border-line">
        {draft.pages.map((p) => (
          <button
            key={p.slug || "home"}
            type="button"
            aria-pressed={p.slug === page.slug}
            onClick={() => {
              setPageSlug(p.slug);
              setSelected(null);
            }}
            className={`min-h-11 cursor-pointer border-0 border-b-[3px] bg-transparent px-3 font-medium ${
              p.slug === page.slug ? "border-accent text-ink" : "border-transparent text-muted"
            }`}
          >
            {p.title}
          </button>
        ))}
      </nav>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <section aria-label={`Widgets on ${page.title}`} className="flex flex-col gap-2">
          <p className="m-0 text-sm text-muted">
            Drag widgets to move them. Choose one to change it.
          </p>
          <div
            className="rounded-lg border border-dashed border-line p-3"
            style={{ borderTop: `4px solid ${ACCENTS[draft.theme.accent] ?? ACCENTS.green}` }}
          >
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
              <SortableContext items={page.widgets.map((w) => w.id)} strategy={rectSortingStrategy}>
                <ul className="m-0 grid list-none grid-cols-1 gap-3 p-0 sm:grid-cols-6">
                  {page.widgets.map((w) => (
                    <WidgetCard
                      key={w.id}
                      w={w}
                      spec={specs[w.type]}
                      selected={w.id === selected}
                      onSelect={() => setSelected(w.id === selected ? null : w.id)}
                      onWidth={(width) =>
                        change("Changed a widget's width", (l) => {
                          const x = onPage(l).widgets.find((v) => v.id === w.id);
                          if (x) x.width = width;
                        })
                      }
                      onRemove={() => {
                        change(`Removed ${specs[w.type]?.label ?? w.type}`, (l) => {
                          const p = onPage(l);
                          p.widgets = p.widgets.filter((v) => v.id !== w.id);
                        });
                        setSelected(null);
                      }}
                    />
                  ))}
                </ul>
              </SortableContext>
            </DndContext>
            {page.widgets.length === 0 && (
              <p className="m-0 p-6 text-center text-muted">
                This page is empty. Add a widget from the panel.
              </p>
            )}
          </div>
        </section>

        <aside className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-3">
          {widget ? (
            <WidgetSettings
              key={widget.id}
              widget={widget}
              spec={specs[widget.type]}
              onClose={() => setSelected(null)}
              onSave={(settings) =>
                change(`Changed ${specs[widget.type]?.label ?? widget.type}`, (l) => {
                  const x = onPage(l).widgets.find((v) => v.id === widget.id);
                  if (x) x.settings = settings;
                })
              }
            />
          ) : (
            <>
              <div role="tablist" className="flex flex-wrap gap-1">
                {(
                  [
                    ["add", "Add"],
                    ["pages", "Pages"],
                    ["look", "Look"],
                    ["history", "History"],
                  ] as const
                ).map(([k, label]) => (
                  <button
                    key={k}
                    role="tab"
                    type="button"
                    aria-selected={panel === k}
                    onClick={() => setPanel(k)}
                    className={`min-h-10 cursor-pointer rounded-lg px-3 font-medium ${
                      panel === k ? "bg-accent text-white" : "bg-tint text-ink"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {panel === "add" && <AddWidget catalogue={design.catalogue} onAdd={addWidget} />}
              {panel === "pages" && (
                <Pages
                  layout={draft}
                  onChange={change}
                  onOpen={(slug) => {
                    setPageSlug(slug);
                    setPanel("add");
                  }}
                />
              )}
              {panel === "look" && (
                <Look
                  theme={draft.theme}
                  options={design.theme_options}
                  onChange={(theme) =>
                    change("Changed the look", (l) => {
                      l.theme = { ...l.theme, ...theme };
                    })
                  }
                />
              )}
              {panel === "history" && <History design={design} />}
              <p className="m-0 text-xs text-muted">
                You can also ask in chat, for example: “Add a timeline of my grandfather’s life to a
                new page called Arthur”.
              </p>
            </>
          )}
        </aside>
      </div>
    </div>
  );
}

function WidgetCard({
  w,
  spec,
  selected,
  onSelect,
  onWidth,
  onRemove,
}: {
  w: Widget;
  spec: WidgetSpec | undefined;
  selected: boolean;
  onSelect: () => void;
  onWidth: (w: Width) => void;
  onRemove: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: w.id,
  });
  const heading = typeof w.settings.heading === "string" ? w.settings.heading : "";
  const label = spec?.label ?? w.type;
  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`col-span-1 flex min-h-28 flex-col gap-2 rounded-lg border bg-surface p-3 ${SPAN[w.width]} ${
        selected ? "border-accent ring-2 ring-accent" : "border-line"
      } ${isDragging ? "z-10 opacity-80 shadow-lg" : ""}`}
    >
      <div className="flex items-start gap-2">
        <button
          type="button"
          aria-label={`Move ${label}${heading ? `: ${heading}` : ""}`}
          className="min-h-10 min-w-10 cursor-grab touch-none rounded border border-line bg-tint text-lg leading-none"
          {...attributes}
          {...listeners}
        >
          ⠿
        </button>
        <button
          type="button"
          onClick={onSelect}
          aria-pressed={selected}
          className="flex flex-1 cursor-pointer flex-col items-start border-0 bg-transparent p-0 text-left"
        >
          <span className="text-xs font-semibold uppercase tracking-wide text-accent">{label}</span>
          <span className="font-semibold">{heading || spec?.help}</span>
        </button>
      </div>
      <WidgetSummary w={w} />
      <div className="mt-auto flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-1 text-sm">
          Width
          <select
            aria-label={`Width of ${label}`}
            value={w.width}
            onChange={(e) => onWidth(e.target.value as Width)}
            className="min-h-9 rounded border border-control bg-surface px-1"
          >
            <option value="full">Full</option>
            <option value="half">Half</option>
            <option value="third">Third</option>
          </select>
        </label>
        <button
          type="button"
          className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm"
          onClick={onSelect}
        >
          Settings
        </button>
        <button
          type="button"
          aria-label={`Remove ${label}`}
          className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm text-warning"
          onClick={onRemove}
        >
          Remove
        </button>
      </div>
    </li>
  );
}

function WidgetSummary({ w }: { w: Widget }) {
  const s = w.settings;
  const text = typeof s.text === "string" ? s.text : "";
  const items = Array.isArray(s.items) ? s.items.length : null;
  const bits = [
    text && `${text.slice(0, 90)}${text.length > 90 ? "…" : ""}`,
    typeof s.limit === "number" && `Up to ${s.limit}`,
    Array.isArray(s.kinds) && s.kinds.join(", "),
    items !== null && `${items} ${items === 1 ? "item" : "items"}`,
    typeof s.topic === "string" && s.topic && `Topic: ${s.topic}`,
    s.photo ? "With a photo" : "",
  ].filter(Boolean);
  return bits.length ? <p className="m-0 text-sm text-muted">{bits.join(" · ")}</p> : null;
}

function AddWidget({
  catalogue,
  onAdd,
}: {
  catalogue: WidgetSpec[];
  onAdd: (s: WidgetSpec) => void;
}) {
  return (
    <ul aria-label="Widgets you can add" className="m-0 flex list-none flex-col gap-1 p-0">
      {catalogue.map((c) => (
        <li key={c.type}>
          <button
            type="button"
            onClick={() => onAdd(c)}
            className="flex w-full cursor-pointer flex-col items-start rounded-lg border border-line bg-surface p-2 text-left hover:bg-tint"
          >
            <span className="font-semibold">+ {c.label}</span>
            <span className="text-sm text-muted">{c.help}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Pages({
  layout,
  onChange,
  onOpen,
}: {
  layout: Layout;
  onChange: (note: string, edit: (l: Layout) => void) => void;
  onOpen: (slug: string) => void;
}) {
  const [title, setTitle] = useState("");
  const slugify = (t: string) =>
    t
      .toLowerCase()
      .normalize("NFKD")
      .replace(/[^\w\s-]/g, "")
      .trim()
      .replace(/[\s_]+/g, "-")
      .slice(0, 40);
  const move = (i: number, by: number) =>
    onChange("Moved a page", (l) => {
      l.pages = arrayMove(l.pages, i, i + by);
    });
  return (
    <div className="flex flex-col gap-2">
      <ul className="m-0 flex list-none flex-col gap-1 p-0">
        {layout.pages.map((p, i) => (
          <li
            key={p.slug || "home"}
            className="flex flex-wrap items-center gap-1 rounded-lg border border-line p-2"
          >
            <input
              aria-label={`Title of the ${p.title} page`}
              defaultValue={p.title}
              onBlur={(e) => {
                const t = e.target.value.trim();
                if (t && t !== p.title)
                  onChange("Renamed a page", (l) => {
                    l.pages[i].title = t;
                  });
              }}
              className="min-h-9 min-w-0 flex-1 rounded border border-control px-2"
            />
            <button
              type="button"
              className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm"
              onClick={() => onOpen(p.slug)}
            >
              Open
            </button>
            {p.slug && (
              <>
                <button
                  type="button"
                  aria-label={`Move ${p.title} earlier`}
                  disabled={i <= 1}
                  className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm disabled:opacity-40"
                  onClick={() => move(i, -1)}
                >
                  ↑
                </button>
                <button
                  type="button"
                  aria-label={`Move ${p.title} later`}
                  disabled={i === layout.pages.length - 1}
                  className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm disabled:opacity-40"
                  onClick={() => move(i, 1)}
                >
                  ↓
                </button>
                <button
                  type="button"
                  aria-label={`Remove the ${p.title} page`}
                  className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm text-warning"
                  onClick={() => {
                    if (window.confirm(`Remove the ${p.title} page and its widgets?`)) {
                      onChange(`Removed the page ${p.title}`, (l) => {
                        l.pages = l.pages.filter((x) => x.slug !== p.slug);
                      });
                      onOpen("");
                    }
                  }}
                >
                  Remove
                </button>
              </>
            )}
          </li>
        ))}
      </ul>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          const slug = slugify(title);
          if (!slug || layout.pages.some((p) => p.slug === slug)) return;
          onChange(`Added the page ${title}`, (l) => {
            l.pages.push({ slug, title: title.trim(), widgets: [] });
          });
          setTitle("");
          onOpen(slug);
        }}
      >
        <input
          aria-label="New page title"
          placeholder="New page, e.g. The Smiths"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="min-h-10 min-w-0 flex-1 rounded border border-control px-2"
        />
        <button type="submit" className={secondary} disabled={!slugify(title)}>
          Add page
        </button>
      </form>
    </div>
  );
}

function Look({
  theme,
  options,
  onChange,
}: {
  theme: Record<string, string>;
  options: Record<string, string[]>;
  onChange: (t: Record<string, string>) => void;
}) {
  return (
    <div className="flex flex-col gap-3">
      <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
        <legend className="mb-1 font-semibold">Colour</legend>
        <div className="flex flex-wrap gap-2">
          {(options.accent ?? []).map((a) => (
            <button
              key={a}
              type="button"
              aria-label={`Colour: ${a}`}
              aria-pressed={theme.accent === a}
              onClick={() => onChange({ accent: a })}
              className={`size-10 cursor-pointer rounded-full border-4 ${theme.accent === a ? "border-ink" : "border-surface"}`}
              style={{ background: ACCENTS[a] }}
            />
          ))}
        </div>
      </fieldset>
      <label className="flex flex-col gap-1 font-semibold">
        Lettering
        <select
          value={theme.font}
          onChange={(e) => onChange({ font: e.target.value })}
          className="min-h-10 rounded border border-control px-2 font-normal"
        >
          <option value="serif">Book-like (serif)</option>
          <option value="sans">Clean (sans serif)</option>
        </select>
      </label>
      <label className="flex flex-col gap-1 font-semibold">
        Top of the page
        <select
          value={theme.header}
          onChange={(e) => onChange({ header: e.target.value })}
          className="min-h-10 rounded border border-control px-2 font-normal"
        >
          <option value="simple">Simple title</option>
          <option value="banner">Banner picture</option>
        </select>
      </label>
      {theme.header === "banner" && (
        <BannerPicker value={theme.banner ?? ""} onPick={(id) => onChange({ banner: id })} />
      )}
    </div>
  );
}

function BannerPicker({ value, onPick }: { value: string; onPick: (id: string) => void }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-sm font-semibold">Banner picture</span>
      <PicturePickerInline value={value} onPick={onPick} />
    </div>
  );
}

function History({ design }: { design: Design }) {
  return (
    <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
      {design.history.length === 0 && <li className="text-muted">No changes yet.</li>}
      {design.history.map((h) => (
        <li key={h.id} className="border-b border-line-soft py-1">
          <span className={h.published ? "font-semibold text-accent" : ""}>{h.note}</span>
          {h.by_chat && <span className="text-muted"> · in chat</span>}
          <span className="block text-xs text-muted">{new Date(h.at).toLocaleString("en-GB")}</span>
        </li>
      ))}
    </ul>
  );
}
