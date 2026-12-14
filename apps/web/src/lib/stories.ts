/** Stories from relatives (mirrors services/api/interviews/stories.py). */
import { ApiError, request } from "./api";

export interface StoryAnswer {
  id: string;
  number: number;
  question: string;
  text: string;
  has_audio: boolean;
  audio_type: string;
  audio_size: number;
}

export interface StoryReply {
  id: string;
  answered_by: string;
  status: "waiting" | "accepted";
  created_at: string;
  files: string[];
  answers: StoryAnswer[];
}

export interface StoryRequest {
  id: string;
  relative: string;
  from_name: string;
  message: string;
  questions: string[];
  path: string;
  state: "open" | "closed" | "expired" | "full";
  expires_at: string;
  created_at: string;
  replies: StoryReply[];
}

export interface NewStoryRequest {
  relative: string;
  from_name: string;
  message: string;
  questions: string[];
}

/** What the relative sees. Only `state`, `from_name` and `reason` when it isn't open. */
export interface TellView {
  state: StoryRequest["state"];
  from_name: string;
  reason?: string;
  relative?: string;
  message?: string;
  questions?: string[];
  consent_notice?: string;
  max_audio_mb?: number;
  max_minutes?: number;
}

export const storiesApi = {
  suggestions: () =>
    request<{ questions: string[]; max: number }>("GET", "/api/v1/story-questions"),
  list: (projectId: string) =>
    request<StoryRequest[]>("GET", `/api/v1/projects/${projectId}/story-requests`),
  create: (projectId: string, body: NewStoryRequest) =>
    request<StoryRequest>("POST", `/api/v1/projects/${projectId}/story-requests`, body),
  close: (id: string) => request<StoryRequest>("POST", `/api/v1/story-requests/${id}/close`),
  accept: (id: string) => request<StoryReply>("POST", `/api/v1/story-replies/${id}/accept`),
  decline: (id: string) => request<void>("DELETE", `/api/v1/story-replies/${id}`),
  audioUrl: (answerId: string) => `/api/v1/story-answers/${answerId}/audio`,
};

// The relative has no account: these send no cookies.

export async function viewQuestions(token: string): Promise<TellView> {
  const res = await fetch(`/api/v1/tell/${encodeURIComponent(token)}`, {
    credentials: "omit",
    headers: { Accept: "application/json" },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? "This link couldn't be opened.");
  return data as TellView;
}

export async function sendAnswers(
  token: string,
  name: string,
  answers: { text: string; audio: File | null }[],
): Promise<string> {
  const form = new FormData();
  form.append("name", name);
  form.append("consent", "true");
  answers.forEach((a, i) => {
    if (a.text.trim()) form.append(`text_${i + 1}`, a.text);
    if (a.audio) form.append(`audio_${i + 1}`, a.audio);
  });
  const res = await fetch(`/api/v1/tell/${encodeURIComponent(token)}`, {
    method: "POST",
    credentials: "omit",
    headers: { Accept: "application/json" },
    body: form,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok)
    throw new ApiError(res.status, data?.detail ?? "Your answers couldn't be sent. Try again.");
  return data.thanks as string;
}
