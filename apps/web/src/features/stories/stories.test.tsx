import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "../../app/routes";
import { installFetch, json } from "../../test/fakeServer";

// All names are made up.
const USER = { id: "u1", email: "alice@example.com", display: "Sam" };
const PROJECT = {
  id: "p1",
  title: "Sample family",
  summary: "",
  visibility: "private",
  is_owner: true,
  created_at: "",
  updated_at: "",
};
const OPEN = {
  state: "open",
  from_name: "Sam",
  relative: "Aunt Example",
  message: "For the family history.",
  questions: ["Where did you grow up?", "How did your parents meet?"],
  consent_notice: "Your answers go to Sam. They'll look at them first.",
  max_audio_mb: 15,
  max_minutes: 10,
};
const REQUEST = {
  id: "r1",
  relative: "Aunt Example",
  from_name: "Sam",
  message: "",
  questions: ["Where did you grow up?", "How did your parents meet?"],
  path: "/tell/tok123",
  state: "open",
  expires_at: "2027-02-12T00:00:00Z",
  created_at: "2026-12-14T00:00:00Z",
  replies: [
    {
      id: "rep1",
      answered_by: "May Example",
      status: "waiting",
      created_at: "2026-12-14T10:00:00Z",
      files: [],
      answers: [
        {
          id: "a1",
          number: 1,
          question: "Where did you grow up?",
          text: "By the canal.",
          has_audio: false,
          audio_type: "",
          audio_size: 0,
        },
        {
          id: "a2",
          number: 2,
          question: "How did your parents meet?",
          text: "",
          has_audio: true,
          audio_type: "audio/webm",
          audio_size: 2000,
        },
      ],
    },
  ],
};

function renderAt(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const signedIn = {
  "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
  "GET /api/v1/projects": () => json([PROJECT]),
  "GET /api/v1/projects/p1": () => json(PROJECT),
  "GET /api/v1/chats": () => json([]),
  "GET /api/v1/story-questions": () =>
    json({ questions: ["What's your earliest memory?", "How did your parents meet?"], max: 5 }),
};

describe("The relative's page", () => {
  it("lets a relative answer without an account", async () => {
    const calls = installFetch({
      "GET /api/v1/tell/tok123": () => json(OPEN),
      "POST /api/v1/tell/tok123": () =>
        json({ thanks: "Thank you. Your answers have gone to Sam." }, 201),
    });
    renderAt("/tell/tok123");
    expect(
      await screen.findByRole("heading", { name: "A few questions from Sam" }),
    ).toBeInTheDocument();
    expect(screen.getByText("For the family history.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "1. Where did you grow up?" })).toBeInTheDocument();
    expect(screen.getByText(/They'll look at them first/)).toBeInTheDocument();

    const send = screen.getByRole("button", { name: "Send my answers" });
    await userEvent.click(send);
    expect(screen.getByRole("alert")).toHaveTextContent("Add your name");
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await userEvent.type(screen.getAllByLabelText("Or type your answer")[0], "By the canal.");
    await userEvent.type(screen.getByLabelText("Your name"), "May Example");
    await userEvent.click(send);
    expect(screen.getByRole("alert")).toHaveTextContent("Tick the box");
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(send);
    expect(await screen.findByRole("status")).toHaveTextContent("gone to Sam");
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toEqual({ name: "May Example", consent: "true", text_1: "By the canal." });
    expect(calls.some((c) => c.path.includes("auth/session"))).toBe(false);
  });

  it("explains a link that no longer works", async () => {
    installFetch({
      "GET /api/v1/tell/old": () =>
        json({ state: "expired", from_name: "Sam", reason: "This link has expired." }),
    });
    renderAt("/tell/old");
    expect(await screen.findByText("This link has expired.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send my answers" })).not.toBeInTheDocument();
  });
});

describe("Stories from relatives", () => {
  it("is linked from the project", async () => {
    installFetch(signedIn);
    renderAt("/projects/p1");
    expect(await screen.findByRole("link", { name: "Stories from relatives" })).toHaveAttribute(
      "href",
      "/projects/p1/stories",
    );
  });

  it("makes a link from suggested questions", async () => {
    const calls = installFetch({
      ...signedIn,
      "GET /api/v1/projects/p1/story-requests": () => json([]),
      "POST /api/v1/projects/p1/story-requests": () =>
        json({ ...REQUEST, replies: [], relative: "Uncle Example" }, 201),
    });
    renderAt("/projects/p1/stories");
    await userEvent.type(await screen.findByLabelText("Who it's for"), "Uncle Example");
    expect(await screen.findByLabelText("From (how they know you)")).toHaveValue("Sam");
    await userEvent.click(
      await screen.findByRole("button", { name: "+ What's your earliest memory?" }),
    );
    expect(screen.getByLabelText("Question 1")).toHaveValue("What's your earliest memory?");
    await userEvent.click(screen.getByRole("button", { name: "Make a link to send" }));

    const ready = await screen.findByRole("region", {
      name: "Your link for Uncle Example is ready",
    });
    expect(within(ready).getByLabelText("Link for Uncle Example")).toHaveValue(
      `${window.location.origin}/tell/tok123`,
    );
    expect(
      within(ready).getByRole("link", { name: "Write an email" }).getAttribute("href"),
    ).toMatch(/^mailto:\?subject=/);
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toEqual({
      relative: "Uncle Example",
      from_name: "Sam",
      message: "",
      questions: ["What's your earliest memory?"],
    });
  });

  it("shows answers waiting for review, and accepts or declines them", async () => {
    const calls = installFetch({
      ...signedIn,
      "GET /api/v1/projects/p1/story-requests": () => json([REQUEST]),
      "POST /api/v1/story-replies/rep1/accept": () => json({}),
      "DELETE /api/v1/story-replies/rep1": () => new Response(null, { status: 204 }),
    });
    renderAt("/projects/p1/stories");
    const card = await screen.findByRole("article", { name: "Answers from May Example" });
    expect(within(card).getByText("By the canal.")).toBeInTheDocument();
    expect(within(card).getByLabelText("Recording for question 2")).toHaveAttribute(
      "src",
      "/api/v1/story-answers/a2/audio",
    );
    expect(screen.getByRole("heading", { name: "Waiting for you (1)" })).toBeInTheDocument();

    await userEvent.click(within(card).getByRole("button", { name: "Decline…" }));
    const confirm = screen.getByRole("alertdialog", { name: "Confirm declining these answers" });
    expect(confirm).toHaveTextContent("can't be undone");
    await userEvent.click(within(confirm).getByRole("button", { name: "Keep them" }));
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);

    await userEvent.click(within(card).getByRole("button", { name: "Add to the archive" }));
    expect(
      calls.some((c) => c.method === "POST" && c.path === "/api/v1/story-replies/rep1/accept"),
    ).toBe(true);

    await userEvent.click(within(card).getByRole("button", { name: "Decline…" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete them" }));
    expect(
      calls.some((c) => c.method === "DELETE" && c.path === "/api/v1/story-replies/rep1"),
    ).toBe(true);
  });
});
