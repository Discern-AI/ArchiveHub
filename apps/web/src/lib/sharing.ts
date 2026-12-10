/** Sharing a homepage post elsewhere (WP15 stage 4, ADR-056).
 * Mirrors services/api/sharing. */
import { request } from "./api";

export type Platform =
  | "bluesky"
  | "mastodon"
  | "x"
  | "threads"
  | "facebook"
  | "linkedin"
  | "instagram"
  | "youtube"
  | "tiktok"
  | "substack";

export interface Account {
  id: string;
  platform: "bluesky" | "mastodon";
  platform_name: string;
  handle: string;
  profile_url: string;
  needs_reconnect: boolean;
  limits: { max_characters?: number; url_chars?: number; max_media?: number };
  last_used_at: string | null;
}

export interface Version {
  platform: Platform;
  name: string;
  note: string;
  direct: boolean;
  share_url: string;
  text: string;
  count: number;
  limit: number | null;
  fits: boolean;
  title?: string;
  subtitle?: string;
  html?: string;
}

export interface ShareRecord {
  id: string;
  platform: "bluesky" | "mastodon";
  destination: string;
  text: string;
  pictures: number;
  status: "sending" | "sent" | "failed";
  url: string;
  error: string;
  created_at: string;
  sent_at: string | null;
}

export interface ShareOptions {
  title: string;
  link: string;
  link_note: string;
  versions: Version[];
  accounts: Account[];
  connect_enabled: boolean;
  warnings: { kind: string; text: string }[];
  blockers: { kind: string; text: string }[];
  pictures: { id: string; name: string; rights: string; credit: string; open: boolean }[];
  shares: ShareRecord[];
}

export interface SendShare {
  account_id: string;
  text: string;
  with_pictures: boolean;
  confirm: true;
  confirm_warnings: boolean;
  pictures_allowed: boolean;
  again: boolean;
}

export const sharingApi = {
  accounts: () =>
    request<{ enabled: boolean; accounts: Account[] }>("GET", "/api/v1/sharing/accounts"),
  connectBluesky: (handle: string, app_password: string) =>
    request<Account>("POST", "/api/v1/sharing/bluesky", { handle, app_password }),
  startMastodon: (server: string) =>
    request<{ url: string }>("POST", "/api/v1/sharing/mastodon", { server }),
  disconnect: (id: string) => request<void>("DELETE", `/api/v1/sharing/accounts/${id}`),
  options: (postId: string) => request<ShareOptions>("GET", `/api/v1/home/posts/${postId}/share`),
  send: (postId: string, x: SendShare) =>
    request<ShareRecord>("POST", `/api/v1/home/posts/${postId}/share`, x),
  toCommunity: (postId: string, community: string, title: string, comment: string) =>
    request<{ id: string; url: string }>("POST", `/api/v1/home/posts/${postId}/share/community`, {
      community,
      title,
      comment,
    }),
};

// --- Counting as each site counts (the server checks again before posting) -----------

const URL_RE = /https?:\/\/[^\s<>"']+/g;

export function graphemes(text: string): number {
  const Seg = (Intl as unknown as { Segmenter?: typeof Intl.Segmenter }).Segmenter;
  if (Seg) return Array.from(new Seg("en", { granularity: "grapheme" }).segment(text)).length;
  return Array.from(text).length;
}

function codePoints(text: string): number {
  return Array.from(text).length;
}

function xWeight(text: string): number {
  let n = 0;
  for (const c of text) {
    const o = c.codePointAt(0) ?? 0;
    const light =
      o <= 4351 || (o >= 8192 && o <= 8205) || (o >= 8208 && o <= 8223) || (o >= 8242 && o <= 8247);
    n += light ? 1 : 2;
  }
  return n;
}

export function measure(platform: Platform, text: string, urlChars = 23): number {
  const links = text.match(URL_RE)?.length ?? 0;
  const rest = text.replace(URL_RE, "");
  if (platform === "bluesky") return graphemes(text);
  if (platform === "mastodon") return codePoints(rest) + links * urlChars;
  if (platform === "x") return xWeight(rest) + links * 23;
  return codePoints(text);
}

const SHARE: Partial<Record<Platform, (text: string) => string>> = {
  bluesky: (t) => `https://bsky.app/intent/compose?text=${encodeURIComponent(t)}`,
  x: (t) => `https://x.com/intent/post?text=${encodeURIComponent(t)}`,
  threads: (t) => `https://www.threads.net/intent/post?text=${encodeURIComponent(t)}`,
};

/** The share page with the words as edited; Facebook and LinkedIn only take the link. */
export function shareUrl(v: Version, text: string): string {
  const make = SHARE[v.platform];
  return make && v.share_url ? make(text) : v.share_url;
}
