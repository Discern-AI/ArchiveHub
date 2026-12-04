/** Connect (WP8): forums, moderation, the directory, enquiries and credits.
 * Mirrors services/api/community, directory and billing. */
import { request } from "./api";

// --- Forums ------------------------------------------------------------------

export interface Category {
  slug: string;
  name: string;
  description: string;
  threads: number;
}

export interface ForumsHome {
  rules: string[];
  rules_accepted: boolean;
  public_name: string;
  suspended_until: string | null;
  moderator: boolean;
  categories: Category[];
}

export interface ThreadSummary {
  id: string;
  title: string;
  category: string;
  category_name: string;
  author: string;
  author_id: string | null;
  locked: boolean;
  hidden: boolean;
  last_post_at: string;
  created_at: string;
  posts?: number;
}

export interface ForumPost {
  id: string;
  author: string;
  author_id: string | null;
  mine: boolean;
  body: string;
  hidden: boolean;
  hidden_note: string;
  from_blocked: boolean;
  edited: boolean;
  created_at: string;
}

export interface ThreadDetail extends Omit<ThreadSummary, "posts"> {
  posts: ForumPost[];
  can_reply: boolean;
}

export interface CategoryPage {
  category: { slug: string; name: string; description: string };
  threads: ThreadSummary[];
  next_page: number | null;
}

export type ReportKind = "thread" | "post" | "listing" | "message";
export type ReportReason =
  "living_person" | "rights" | "harassment" | "spam" | "misleading" | "other";

export const REPORT_REASONS: Record<ReportReason, string> = {
  living_person: "Details of someone who may be living",
  rights: "Copied without permission",
  harassment: "Harassment, hate or a personal attack",
  spam: "Spam or advertising",
  misleading: "Misleading or a scam",
  other: "Something else",
};

export interface Blocked {
  user_id: string;
  name: string;
}

export interface QueueItem {
  id: string;
  kind: ReportKind;
  object_id: string;
  reason: string;
  detail: string;
  status: string;
  outcome: string;
  created_at: string;
  item: {
    title: string;
    text?: string;
    author?: string;
    author_id?: string | null;
    link: string;
    hidden: boolean;
  };
}

export interface LogEntry {
  at: string;
  moderator: string;
  action: string;
  kind: string;
  object_id: string;
  reason: string;
}

// --- Directory and enquiries -------------------------------------------------

export interface Option {
  key: string;
  label: string;
}

export interface Listing {
  id: string;
  kind: string;
  kind_label: string;
  name: string;
  summary: string;
  topics: string[];
  period: string;
  offers: Option[];
  fees: string;
  availability: string;
  area_name: string;
  latitude: number;
  longitude: number;
  radius_km: number;
  accepts_enquiries: boolean;
  status: "draft" | "live" | "hidden";
  hidden_reason: string;
  owner_name: string;
  owner_id: string;
  homepage: string | null;
  mine: boolean;
  tips_available: boolean;
  distance_km?: number;
  covers?: boolean;
  problems?: string[];
}

export interface ListingInput {
  kind: string;
  name: string;
  summary: string;
  topics: string[];
  period: string;
  offers: string[];
  fees: string;
  availability: string;
  area_name: string;
  latitude: number;
  longitude: number;
  radius_km: number;
  accepts_enquiries: boolean;
}

export interface DirectoryResult {
  listings: Listing[];
  kinds: Option[];
  offers: Option[];
  searched: string;
  place_note: string | null;
}

export interface EnquirySummary {
  id: string;
  subject: string;
  listing: { id: string; name: string };
  with: string;
  with_id: string;
  role: "received" | "sent";
  status: "open" | "closed";
  unread: boolean;
  last_message_at: string;
}

export interface EnquiryMessage {
  id: string;
  author: string;
  mine: boolean;
  body: string;
  hidden: boolean;
  created_at: string;
}

export interface EnquiryDetail extends EnquirySummary {
  messages: EnquiryMessage[];
  blocked: boolean;
}

// --- Credits -----------------------------------------------------------------

export interface Credits {
  balance: number;
  charging: boolean;
  can_buy: boolean;
  note: string;
  entries: { at: string; kind: string; kind_label: string; credits: number; reason: string }[];
}

const enc = encodeURIComponent;

export const connectApi = {
  forums: () => request<ForumsHome>("GET", "/api/v1/forums"),
  acceptRules: (public_name: string) =>
    request<{ rules_accepted: boolean; public_name: string }>("POST", "/api/v1/forums/rules", {
      public_name,
      accept: true,
    }),
  category: (slug: string, page = 1) =>
    request<CategoryPage>("GET", `/api/v1/forums/${enc(slug)}?page=${page}`),
  startThread: (slug: string, title: string, body: string) =>
    request<ThreadSummary>("POST", `/api/v1/forums/${enc(slug)}/threads`, { title, body }),
  thread: (id: string) => request<ThreadDetail>("GET", `/api/v1/threads/${id}`),
  reply: (id: string, body: string) =>
    request<ForumPost>("POST", `/api/v1/threads/${id}/posts`, { body }),
  editPost: (id: string, body: string) =>
    request<ForumPost>("PATCH", `/api/v1/forum-posts/${id}`, { body }),
  withdrawPost: (id: string) => request<void>("DELETE", `/api/v1/forum-posts/${id}`),

  blocks: () => request<Blocked[]>("GET", "/api/v1/blocks"),
  block: (userId: string) => request<Blocked>("POST", `/api/v1/blocks/${userId}`),
  unblock: (userId: string) => request<void>("DELETE", `/api/v1/blocks/${userId}`),
  report: (kind: ReportKind, object_id: string, reason: ReportReason, detail: string) =>
    request<{ id: string; note: string }>("POST", "/api/v1/reports", {
      kind,
      object_id,
      reason,
      detail,
    }),

  queue: (status = "open") =>
    request<QueueItem[]>("GET", `/api/v1/moderation/reports?status=${enc(status)}`),
  moderate: (kind: string, id: string, action: string, reason: string) =>
    request<unknown>("POST", `/api/v1/moderation/${kind}/${id}`, { action, reason }),
  dismiss: (reportId: string, reason: string) =>
    request<unknown>("POST", `/api/v1/moderation/reports/${reportId}/dismiss`, { reason }),
  suspend: (userId: string, days: number, reason: string) =>
    request<unknown>("POST", `/api/v1/moderation/users/${userId}/suspend`, { days, reason }),
  log: () => request<LogEntry[]>("GET", "/api/v1/moderation/log"),

  directory: (p: {
    q?: string;
    kind?: string;
    offer?: string;
    place?: string;
    lat?: string;
    lon?: string;
  }) => {
    const qs = new URLSearchParams(
      Object.entries(p).filter(([, v]) => v) as [string, string][],
    ).toString();
    return request<DirectoryResult>("GET", `/api/v1/directory${qs ? `?${qs}` : ""}`);
  },
  listing: (id: string) => request<Listing>("GET", `/api/v1/directory/${id}`),
  locate: (q: string) =>
    request<{ name: string; latitude: number; longitude: number }>(
      "GET",
      `/api/v1/locate-place?q=${enc(q)}`,
    ),
  myListings: () => request<Listing[]>("GET", "/api/v1/me/listings"),
  createListing: (x: ListingInput) => request<Listing>("POST", "/api/v1/me/listings", x),
  updateListing: (id: string, x: ListingInput) =>
    request<Listing>("PUT", `/api/v1/me/listings/${id}`, x),
  publishListing: (id: string) => request<Listing>("POST", `/api/v1/me/listings/${id}/publish`),
  unpublishListing: (id: string) => request<Listing>("POST", `/api/v1/me/listings/${id}/unpublish`),
  deleteListing: (id: string) => request<void>("DELETE", `/api/v1/me/listings/${id}`),
  tip: (id: string) => request<unknown>("POST", `/api/v1/directory/${id}/tips`),

  sendEnquiry: (listingId: string, subject: string, body: string) =>
    request<EnquiryDetail>("POST", `/api/v1/directory/${listingId}/enquiries`, { subject, body }),
  enquiries: () => request<EnquirySummary[]>("GET", "/api/v1/enquiries"),
  enquiry: (id: string) => request<EnquiryDetail>("GET", `/api/v1/enquiries/${id}`),
  replyEnquiry: (id: string, body: string) =>
    request<EnquiryDetail>("POST", `/api/v1/enquiries/${id}/messages`, { body }),
  closeEnquiry: (id: string) => request<EnquiryDetail>("POST", `/api/v1/enquiries/${id}/close`),

  credits: () => request<Credits>("GET", "/api/v1/credits"),
  buyCredits: () => request<unknown>("POST", "/api/v1/credits/purchase"),
};
