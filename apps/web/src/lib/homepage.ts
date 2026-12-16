/** Your homepage and posts (mirror services/api/publishing/api.py). */
import { ApiError, csrfToken, request } from "./api";

export interface Homepage {
  slug: string;
  title: string;
  tagline: string;
  about: string;
  live: boolean;
  /** Shown in the list of homepages on the Home page while switched on. */
  listed: boolean;
  url: string;
}

/** A homepage in the list on the Home page. */
export interface ListedHomepage {
  slug: string;
  title: string;
  tagline: string;
  url: string;
  posts: number;
  last_published: string | null;
  mine: boolean;
}

export type PostStatus = "draft" | "published" | "unpublished";
export type Rights = "own" | "permission" | "public_domain" | "unclear";

export interface PostImage {
  id: string;
  file_id: string;
  file_name: string;
  caption: string;
  rights: Rights;
  credit: string;
  visibility: string;
  file_kind?: string;
}

export type PostKind = "note" | "article" | "photo" | "video" | "wiki";
export type WikiTopic = "person" | "family" | "place" | "period" | "idea" | "other" | "";

export const KIND_LABELS: Record<PostKind, string> = {
  note: "Short post",
  article: "Article",
  photo: "Pictures and art",
  video: "Video",
  wiki: "Wiki page",
};

export const KIND_HELP: Record<PostKind, string> = {
  note: "A quick update, like a post on X or Facebook",
  article: "A longer piece with a title, like a blog post or newsletter",
  photo: "Photos, drawings or art, with captions",
  video: "Upload a video or record one here",
  wiki: "A page about a person, family, place, period or idea",
};

export const TOPIC_LABELS: Record<Exclude<WikiTopic, "">, string> = {
  person: "A person",
  family: "A family",
  place: "A place",
  period: "A period of history",
  idea: "An idea or theme",
  other: "Other",
};

export interface Post {
  id: string;
  kind: PostKind;
  topic: WikiTopic;
  in_feed: boolean;
  title: string;
  slug: string;
  summary: string;
  status: PostStatus;
  source: "written" | "chat" | "wordpress";
  published_at: string | null;
  original_url: string;
  first_published: string | null;
  url: string;
  updated_at: string;
  body?: string;
  images?: PostImage[];
  note?: string;
}

export interface CheckItem {
  kind: string;
  text: string;
}

export interface CheckResult {
  ok: boolean;
  blockers: CheckItem[];
  warnings: CheckItem[];
}

export interface ImportResult {
  count: number;
  skipped: number;
  images_not_copied: number;
  redirects: number;
  note: string;
  posts: { title: string; slug: string; was_published: boolean }[];
}

export const RIGHTS_LABELS: Record<Rights, string> = {
  own: "I took or made it",
  permission: "I have permission",
  public_domain: "Public domain or openly licensed",
  unclear: "Not sure",
};

export const STATUS_LABELS: Record<PostStatus, string> = {
  draft: "Draft",
  published: "Published",
  unpublished: "Taken down",
};

export const SOURCE_LABELS: Record<Post["source"], string> = {
  written: "Written here",
  chat: "Drafted in chat",
  wordpress: "Imported from WordPress",
};

type PostFields = {
  title: string;
  summary: string;
  body: string;
  original_url?: string;
  kind?: PostKind;
  topic?: WikiTopic;
  in_feed?: boolean;
};

// The design ------------------------------------------------------------------

export type Width = "full" | "half" | "third";

export interface Widget {
  id: string;
  type: string;
  width: Width;
  settings: Record<string, unknown>;
}

export interface DesignPage {
  slug: string;
  title: string;
  widgets: Widget[];
}

export interface Layout {
  theme: Record<string, string>;
  pages: DesignPage[];
}

export interface FieldSpec {
  type:
    "str" | "text" | "int" | "bool" | "choice" | "kinds" | "file" | "post" | "links" | "timeline";
  default: unknown;
  options: string[] | null;
}

export interface WidgetSpec {
  type: string;
  label: string;
  help: string;
  fields: Record<string, FieldSpec>;
}

export interface Design {
  draft: Layout;
  published: Layout;
  unpublished_changes: boolean;
  layout_published_at: string | null;
  catalogue: WidgetSpec[];
  theme_options: Record<string, string[]>;
  history: { id: string; note: string; published: boolean; by_chat: boolean; at: string }[];
  preview_url: string;
  note?: string;
}

export const homepageApi = {
  get: () => request<Homepage | null>("GET", "/api/v1/home"),
  list: (q = "") =>
    request<ListedHomepage[]>(
      "GET",
      q ? `/api/v1/homepages?q=${encodeURIComponent(q)}` : "/api/v1/homepages",
    ),
  save: (h: Omit<Homepage, "url">) => request<Homepage>("PUT", "/api/v1/home", h),
  posts: () => request<Post[]>("GET", "/api/v1/home/posts"),
  post: (id: string) => request<Post>("GET", `/api/v1/home/posts/${id}`),
  create: (p: Partial<PostFields>) => request<Post>("POST", "/api/v1/home/posts", p),
  edit: (id: string, p: PostFields) => request<Post>("PATCH", `/api/v1/home/posts/${id}`, p),
  remove: (id: string) => request<void>("DELETE", `/api/v1/home/posts/${id}`),
  attach: (id: string, img: { file_id: string; caption: string; rights: Rights; credit: string }) =>
    request<{ id: string; markdown: string }>("POST", `/api/v1/home/posts/${id}/images`, img),
  detach: (id: string, imageId: string) =>
    request<void>("DELETE", `/api/v1/home/posts/${id}/images/${imageId}`),
  check: (id: string) => request<CheckResult>("POST", `/api/v1/home/posts/${id}/check`),
  publish: (id: string, confirmWarnings: boolean) =>
    request<Post>("POST", `/api/v1/home/posts/${id}/publish`, {
      confirm_warnings: confirmWarnings,
    }),
  unpublish: (id: string) => request<Post>("POST", `/api/v1/home/posts/${id}/unpublish`),
  exportUrl: "/api/v1/home/export",
  revisions: (id: string) =>
    request<{ id: string; title: string; body: string; by_chat: boolean; at: string }[]>(
      "GET",
      `/api/v1/home/posts/${id}/revisions`,
    ),
  uploadsProject: () => request<{ id: string }>("POST", "/api/v1/home/uploads-project"),
  design: () => request<Design>("GET", "/api/v1/home/design"),
  saveDesign: (layout: Layout, note: string) =>
    request<Design>("PUT", "/api/v1/home/design", { layout, note }),
  publishDesign: () => request<Design>("POST", "/api/v1/home/design/publish"),
  undoDesign: () => request<Design>("POST", "/api/v1/home/design/undo"),
  discardDesign: () => request<Design>("POST", "/api/v1/home/design/discard"),
};

/** A new widget's settings: each field's default. The server checks everything. */
export function newWidget(spec: WidgetSpec, width: Width = "full"): Widget {
  const settings: Record<string, unknown> = {};
  for (const [k, f] of Object.entries(spec.fields)) settings[k] = structuredClone(f.default);
  return {
    id: `w${Math.random().toString(16).slice(2, 8).padEnd(6, "0")}`,
    type: spec.type,
    width,
    settings,
  };
}

export async function importWordPress(file: File): Promise<ImportResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/v1/home/import/wordpress", {
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRFToken": await csrfToken(), Accept: "application/json" },
    body: form,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? `Import failed (${res.status})`);
  return data as ImportResult;
}

/** A rough preview of the Markdown subset; the server's render is what's published. */
export function previewHtml(body: string, images: PostImage[]): string {
  const esc = (s: string) =>
    s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#x27;");
  const inline = (s: string) =>
    esc(s)
      .replace(
        /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
        '<a href="$2" rel="nofollow noopener" target="_blank">$1</a>',
      )
      .replace(
        /\[\[([^\]|]{1,200})(?:\|([^\]]{1,200}))?\]\]/g,
        (_m, title: string, words?: string) =>
          `<span class="underline decoration-dotted" title="Wiki page: ${title}">${words ?? title}</span>`,
      )
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)/g, "<em>$1</em>");
  const byId = new Map(images.map((i) => [i.file_id, i]));
  const out: string[] = [];
  for (const block of body
    .replace(/\r\n/g, "\n")
    .trim()
    .split(/\n\s*\n/)) {
    let lines = block
      .split("\n")
      .map((l) => l.trimEnd())
      .filter((l) => l.trim());
    if (!lines.length) continue;
    const img =
      lines.length === 1 && /^!\[([^\]]*)\]\(image:([0-9a-f-]{36})\)$/.exec(lines[0].trim());
    if (img) {
      const meta = byId.get(img[2]);
      if (meta) {
        const cap = esc(meta.caption || img[1]);
        const credit = meta.credit ? ` <span class="text-muted">${esc(meta.credit)}</span>` : "";
        out.push(
          `<figure><img src="/api/v1/files/${meta.file_id}/preview" alt="${cap}"><figcaption>${cap}${credit}</figcaption></figure>`,
        );
      } else {
        out.push(`<p class="text-warning">[A picture that isn't attached to this post]</p>`);
      }
      continue;
    }
    const first = lines[0];
    if (first.startsWith("### ")) {
      out.push(`<h3>${inline(first.slice(4))}</h3>`);
      lines = lines.slice(1);
    } else if (first.startsWith("## ")) {
      out.push(`<h2>${inline(first.slice(3))}</h2>`);
      lines = lines.slice(1);
    }
    if (!lines.length) continue;
    if (lines.every((l) => l.startsWith("> ") || l === ">")) {
      out.push(`<blockquote>${lines.map((l) => inline(l.slice(2))).join("<br>")}</blockquote>`);
    } else if (lines.every((l) => l.startsWith("- "))) {
      out.push(`<ul>${lines.map((l) => `<li>${inline(l.slice(2))}</li>`).join("")}</ul>`);
    } else {
      out.push(`<p>${lines.map(inline).join("<br>")}</p>`);
    }
  }
  return out.join("\n");
}
