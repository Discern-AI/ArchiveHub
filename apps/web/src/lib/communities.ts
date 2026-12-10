/** Communities (WP15 stage 3, ADR-055): Reddit-style forums.
 * Mirrors services/api/community/communities.py. */
import { request } from "./api";

export type Sort = "hot" | "new" | "top" | "active";
export type Span = "day" | "week" | "month" | "year" | "all";
export type CommentSort = "best" | "top" | "new" | "old";
export type PostKind = "text" | "link" | "image" | "video";
export type Topic = "place" | "family" | "period" | "records" | "subject" | "other";
export type Rights = "own" | "permission" | "public_domain";
export type FlairColour = "green" | "blue" | "plum" | "rust" | "gold" | "grey";

export const SORT_LABELS: Record<Sort, string> = {
  hot: "Hot",
  new: "New",
  top: "Top",
  active: "Active",
};

export const SPAN_LABELS: Record<Span, string> = {
  day: "Today",
  week: "This week",
  month: "This month",
  year: "This year",
  all: "All time",
};

export const KIND_LABELS: Record<PostKind, string> = {
  text: "Text",
  link: "Link",
  image: "Picture",
  video: "Video",
};

export const RIGHTS_LABELS: Record<Rights, string> = {
  own: "I made it or it's mine",
  permission: "I have permission to share it",
  public_domain: "It's out of copyright",
};

export const FLAIR_COLOURS: FlairColour[] = ["green", "blue", "plum", "rust", "gold", "grey"];

export interface Flair {
  id: string;
  name: string;
  colour: FlairColour;
}

export interface Community {
  slug: string;
  name: string;
  description: string;
  topic: Topic | "";
  topic_label: string;
  members: number;
  joined: boolean;
  role: "member" | "moderator" | "owner" | null;
  restricted: boolean;
  official: boolean;
  hidden: boolean;
}

export interface CommunityDetail extends Community {
  about: string;
  rules: string[];
  moderators: { id: string; name: string; role: string }[];
  flairs: Flair[];
  can_moderate: boolean;
  can_post: boolean;
  banned: { reason: string; until: string | null } | null;
  posts: number;
  created_at: string;
}

export interface PostSummary {
  id: string;
  kind: PostKind;
  title: string;
  community: string;
  community_name: string;
  author: string;
  author_id: string | null;
  mine: boolean;
  score: number;
  vote: -1 | 0 | 1;
  saved: boolean;
  comments: number;
  link_url: string;
  link_host: string;
  media_url: string;
  media_kind: string;
  media_credit: string;
  media_rights: Rights | "";
  flair: Flair | null;
  pinned: boolean;
  locked: boolean;
  hidden: boolean;
  hidden_note: string;
  created_at: string;
  last_post_at: string;
  excerpt?: string;
}

export interface Comment {
  id: string;
  parent_id: string | null;
  author: string;
  author_id: string | null;
  mine: boolean;
  is_op: boolean;
  body: string;
  hidden: boolean;
  hidden_note: string;
  from_blocked: boolean;
  edited: boolean;
  score: number;
  vote: -1 | 0 | 1;
  depth: number;
  created_at: string;
  replies: Comment[];
}

export interface PostDetail extends PostSummary {
  body: string;
  edited: boolean;
  opening_id: string;
  community_detail: Community;
  can_moderate: boolean;
  can_comment: boolean;
  comment_list: Comment[];
}

export interface PostsPage {
  posts: PostSummary[];
  next_page: number | null;
}

export interface Reply {
  id: string;
  post_id: string;
  post_title: string;
  author: string;
  body: string;
  to_comment: boolean;
  created_at: string;
}

export interface CommunityReport {
  id: string;
  kind: "thread" | "post";
  object_id: string;
  post_id: string;
  reason: string;
  detail: string;
  text: string;
  created_at: string;
}

export interface NewCommunity {
  name: string;
  description: string;
  topic: Topic;
  rules: string[];
}

export interface NewPost {
  title: string;
  kind: PostKind;
  body: string;
  link_url: string;
  media_file_id: string | null;
  media_rights: Rights | "";
  media_credit: string;
  flair_id: string | null;
}

export interface CommunityEdit {
  description?: string;
  about?: string;
  rules?: string[];
  topic?: Topic;
  restricted?: boolean;
}

const enc = encodeURIComponent;
const qs = (p: Record<string, string | number | boolean | undefined>) => {
  const s = new URLSearchParams(
    Object.entries(p)
      .filter(([, v]) => v !== undefined && v !== "" && v !== false)
      .map(([k, v]) => [k, String(v)]),
  ).toString();
  return s ? `?${s}` : "";
};

export const communitiesApi = {
  list: (p: { q?: string; topic?: string; mine?: boolean } = {}) =>
    request<{ communities: Community[]; topics: { value: Topic; label: string }[] }>(
      "GET",
      `/api/v1/communities${qs(p)}`,
    ),
  create: (x: NewCommunity) => request<Community>("POST", "/api/v1/communities", x),
  get: (slug: string) => request<CommunityDetail>("GET", `/api/v1/communities/${enc(slug)}`),
  edit: (slug: string, x: CommunityEdit) =>
    request<CommunityDetail>("PATCH", `/api/v1/communities/${enc(slug)}`, x),
  join: (slug: string) => request<Community>("POST", `/api/v1/communities/${enc(slug)}/membership`),
  leave: (slug: string) =>
    request<Community>("DELETE", `/api/v1/communities/${enc(slug)}/membership`),
  members: (slug: string, q = "") =>
    request<{ id: string; name: string; role: string; joined: string }[]>(
      "GET",
      `/api/v1/communities/${enc(slug)}/members${qs({ q })}`,
    ),
  addModerator: (slug: string, user_id: string) =>
    request<CommunityDetail>("POST", `/api/v1/communities/${enc(slug)}/moderators`, { user_id }),
  removeModerator: (slug: string, userId: string) =>
    request<CommunityDetail>("DELETE", `/api/v1/communities/${enc(slug)}/moderators/${userId}`),
  addFlair: (slug: string, name: string, colour: FlairColour) =>
    request<Flair>("POST", `/api/v1/communities/${enc(slug)}/flairs`, { name, colour }),
  removeFlair: (slug: string, id: string) =>
    request<void>("DELETE", `/api/v1/communities/${enc(slug)}/flairs/${id}`),
  bans: (slug: string) =>
    request<{ user_id: string; name: string; reason: string; until: string | null }[]>(
      "GET",
      `/api/v1/communities/${enc(slug)}/bans`,
    ),
  ban: (slug: string, user_id: string, reason: string, days: number | null) =>
    request<unknown>("POST", `/api/v1/communities/${enc(slug)}/bans`, { user_id, reason, days }),
  unban: (slug: string, userId: string) =>
    request<void>("DELETE", `/api/v1/communities/${enc(slug)}/bans/${userId}`),

  feed: (p: { scope: "mine" | "all"; sort: Sort; t: Span; page: number }) =>
    request<PostsPage & { scope: "mine" | "all" }>("GET", `/api/v1/feed${qs(p)}`),
  posts: (slug: string, p: { sort: Sort; t: Span; page: number; flair?: string }) =>
    request<PostsPage>("GET", `/api/v1/communities/${enc(slug)}/posts${qs(p)}`),
  newPost: (slug: string, x: NewPost) =>
    request<PostDetail>("POST", `/api/v1/communities/${enc(slug)}/posts`, x),
  post: (id: string, sort: CommentSort = "best") =>
    request<PostDetail>("GET", `/api/v1/posts/${id}${qs({ sort })}`),
  editPost: (id: string, x: { body?: string; flair_id?: string | null; clear_flair?: boolean }) =>
    request<PostDetail>("PATCH", `/api/v1/posts/${id}`, x),
  withdrawPost: (id: string) => request<void>("DELETE", `/api/v1/posts/${id}`),
  comment: (postId: string, body: string, parent_id: string | null = null) =>
    request<Comment>("POST", `/api/v1/posts/${postId}/comments`, { body, parent_id }),
  editComment: (id: string, body: string) =>
    request<unknown>("PATCH", `/api/v1/forum-posts/${id}`, { body }),
  withdrawComment: (id: string) => request<void>("DELETE", `/api/v1/forum-posts/${id}`),
  vote: (kind: "thread" | "post", id: string, value: -1 | 0 | 1) =>
    request<{ id: string; score: number; vote: -1 | 0 | 1 }>("POST", "/api/v1/votes", {
      kind,
      id,
      value,
    }),
  save: (id: string) => request<{ saved: boolean }>("POST", `/api/v1/posts/${id}/save`),
  unsave: (id: string) => request<{ saved: boolean }>("DELETE", `/api/v1/posts/${id}/save`),
  saved: (page = 1) => request<PostsPage>("GET", `/api/v1/saved${qs({ page })}`),
  replies: () => request<Reply[]>("GET", "/api/v1/replies"),
  person: (id: string) =>
    request<{
      id: string;
      name: string;
      points: number;
      blocked: boolean;
      posts: PostSummary[];
      me: boolean;
    }>("GET", `/api/v1/people/${id}/forum`),

  moderate: (slug: string, kind: "thread" | "post", id: string, action: string, reason: string) =>
    request<unknown>("POST", `/api/v1/communities/${enc(slug)}/moderate/${kind}/${id}`, {
      action,
      reason,
    }),
  reports: (slug: string) =>
    request<CommunityReport[]>("GET", `/api/v1/communities/${enc(slug)}/reports`),
  dismiss: (slug: string, reportId: string, reason: string) =>
    request<unknown>("POST", `/api/v1/communities/${enc(slug)}/reports/${reportId}/dismiss`, {
      reason,
    }),
  log: (slug: string) =>
    request<
      {
        at: string;
        moderator: string;
        action: string;
        kind: string;
        object_id: string;
        reason: string;
      }[]
    >("GET", `/api/v1/communities/${enc(slug)}/log`),
};

/** "3 hours ago", "2 days ago", then a date. */
export function ago(iso: string, now = Date.now()): string {
  const s = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  const units: [number, string][] = [
    [60, "minute"],
    [3600, "hour"],
    [86400, "day"],
  ];
  if (s < 7 * 86400) {
    const [size, name] = s < 3600 ? units[0] : s < 86400 ? units[1] : units[2];
    const n = Math.floor(s / size);
    return `${n} ${name}${n === 1 ? "" : "s"} ago`;
  }
  return new Date(iso).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}
