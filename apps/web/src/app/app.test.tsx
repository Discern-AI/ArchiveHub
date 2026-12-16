import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { installFetch, json, sseResponse } from "../test/fakeServer";
import { AppRoutes } from "./routes";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };
const signedIn = { "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }) };
const OPENERS = [
  "Explain an old record",
  "Build my family tree",
  "Find records about someone",
  "Read an old date",
  "A birth year from an age",
  "Spellings of a name",
  "A place as it was",
  "How are we related?",
  "Life in their time",
  "Old money and words",
].map((label, i) => ({ key: i === 0 ? "explain" : `k${i}`, label }));
const emptyLists = {
  "GET /api/v1/projects": () => json([]),
  "GET /api/v1/chats": () => json([]),
  "GET /api/v1/chat-openers": () => json(OPENERS),
};

function renderApp(path = "/chat") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("ArchiveHub app", () => {
  it("sends signed-out visitors to the sign-in page", async () => {
    installFetch({ "GET /_allauth/browser/v1/auth/session": () => json({}, 401) });
    renderApp("/chat");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("shows eight of the starting points on a new chat", async () => {
    installFetch({ ...signedIn, ...emptyLists });
    renderApp("/chat");
    expect(
      await screen.findByRole("heading", { name: "What would you like to do?" }),
    ).toBeVisible();
    const labels = OPENERS.map((o) => o.label);
    await waitFor(() =>
      expect(
        screen.getAllByRole("button").filter((b) => labels.includes(b.textContent ?? "")),
      ).toHaveLength(8),
    );
    const main = screen.getByRole("navigation", { name: "Main" });
    expect(
      within(main)
        .getAllByRole("link")
        .map((l) => l.textContent),
    ).toEqual(["Map", "Forums", "Directory"]);
    expect(screen.getByRole("navigation", { name: "Projects and chats" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Account" }));
    expect(screen.getByRole("menuitem", { name: "Archive" })).toBeInTheDocument();
    expect(screen.queryByRole("menuitem", { name: "Enquiries" })).toBeNull();
  });

  it("hands an old search link to the chat, unsent", async () => {
    const calls = installFetch({ ...signedIn, ...emptyLists });
    renderApp("/search?q=Pigeons%20licensees");
    expect(await screen.findByLabelText("Message ArchiveHub")).toHaveValue("Pigeons licensees");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("starts a chat from a button with a fixed reply, then hides the buttons", async () => {
    const calls = installFetch({
      ...signedIn,
      ...emptyLists,
      "POST /api/v1/chats": () =>
        json({ id: "c1", project_id: null, title: "", created_at: "", updated_at: "" }, 201),
      "POST /api/v1/chats/c1/opener": () =>
        json(
          [
            {
              id: "m1",
              role: "user",
              content: "I'd like help understanding an old record.",
              status: "complete",
              created_at: "",
            },
            {
              id: "m2",
              role: "assistant",
              content: "Paste in an old record and I'll explain it.",
              status: "complete",
              created_at: "",
            },
          ],
          201,
        ),
    });
    const user = userEvent.setup();
    // Seed the order so the explain button is among the eight shown.
    const random = Math.random;
    Math.random = () => 0.5;
    try {
      renderApp("/chat");
      const explain = await screen.findByRole("button", { name: "Explain an old record" });
      Math.random = random;
      await user.click(explain);
    } finally {
      Math.random = random;
    }
    expect(
      await screen.findByText("Paste in an old record and I'll explain it."),
    ).toBeInTheDocument();
    expect(screen.getByText("I'd like help understanding an old record.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "What would you like to do?" })).toBeNull();
    expect(calls.find((c) => c.path === "/api/v1/chats/c1/opener")?.body).toEqual({
      key: "explain",
    });
    expect(calls.some((c) => c.path.endsWith("/stream"))).toBe(false);
  });

  it("creates a chat, streams the reply and hides the starter prompts", async () => {
    const calls = installFetch({
      ...signedIn,
      ...emptyLists,
      "POST /api/v1/chats": () =>
        json({ id: "c1", project_id: null, title: "", created_at: "", updated_at: "" }, 201),
      "POST /api/v1/chats/c1/stream": () =>
        sseResponse([
          [
            "start",
            {
              user_message: {
                id: "m1",
                role: "user",
                content: "Where was the Pigeons?",
                status: "complete",
                created_at: "",
              },
              reply_id: "m2",
            },
          ],
          ["tool", { label: "Comparing what the sources say: “Pigeons”" }],
          ["delta", { text: "Sources " }],
          ["delta", { text: "disagree." }],
          [
            "done",
            {
              message: {
                id: "m2",
                role: "assistant",
                content: "Sources disagree.",
                status: "complete",
                checked: [{ status: "Searched", text: "Claims about The Pigeons (3 found)" }],
                sources: [
                  {
                    n: 1,
                    kind: "record",
                    id: "r1",
                    label: "Kelly's 1970 (Pub Wiki)",
                    url: "https://pubwiki.co.uk/x",
                    source: "Pub Wiki",
                  },
                ],
                created_at: "",
              },
            },
          ],
        ]),
    });
    const user = userEvent.setup();
    renderApp("/chat");

    const box = await screen.findByLabelText("Message ArchiveHub");
    await user.type(box, "Where was the Pigeons?{Enter}");

    expect(await screen.findByText("Sources disagree.")).toBeInTheDocument();
    expect(screen.getByText("Where was the Pigeons?")).toBeInTheDocument();
    expect(screen.getByText("What I checked")).toBeInTheDocument();
    expect(screen.getByText("Claims about The Pigeons (3 found)")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Kelly's 1970 (Pub Wiki)" });
    expect(link).toHaveAttribute("href", "https://pubwiki.co.uk/x");
    expect(link).toHaveAttribute("rel", "noreferrer");
    expect(screen.queryByRole("heading", { name: "What would you like to do?" })).toBeNull();
    expect(box).toHaveValue("");

    const stream = calls.find((c) => c.path === "/api/v1/chats/c1/stream")!;
    expect(stream.body).toEqual({ content: "Where was the Pigeons?" });
    expect(stream.headers.get("X-CSRFToken")).toBe("test-token");
  });

  it("shows an error state when the reply fails", async () => {
    installFetch({
      ...signedIn,
      ...emptyLists,
      "GET /api/v1/chats/c9/messages": () => json([]),
      "POST /api/v1/chats/c9/stream": () => json({ detail: "Not Found" }, 404),
    });
    const user = userEvent.setup();
    renderApp("/chat/c9");
    const box = await screen.findByLabelText("Message ArchiveHub");
    await user.type(box, "hello{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent("Not Found");
    expect(screen.getByText(/This reply didn't finish/)).toBeInTheDocument();
  });

  it("loads an existing conversation", async () => {
    installFetch({
      ...signedIn,
      ...emptyLists,
      "GET /api/v1/chats/c2/messages": () =>
        json([
          {
            id: "a",
            role: "user",
            content: "Earlier question",
            status: "complete",
            created_at: "",
          },
          {
            id: "b",
            role: "assistant",
            content: "Earlier answer",
            status: "incomplete",
            created_at: "",
          },
        ]),
    });
    renderApp("/chat/c2");
    expect(await screen.findByText("Earlier answer")).toBeInTheDocument();
    expect(screen.getByText(/cut off/)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "What would you like to do?" })).toBeNull();
  });

  it("creates a project and lists it", async () => {
    let projects: unknown[] = [];
    const project = {
      id: "p1",
      title: "The Pigeons",
      summary: "",
      visibility: "private",
      is_owner: true,
      created_at: "",
      updated_at: "",
    };
    installFetch({
      ...signedIn,
      "GET /api/v1/chats": () => json([]),
      "GET /api/v1/projects": () => json(projects),
      "POST /api/v1/projects": () => {
        projects = [project];
        return json(project, 201);
      },
      "GET /api/v1/projects/p1": () => json(project),
    });
    const user = userEvent.setup();
    renderApp("/projects/new");
    await user.type(await screen.findByLabelText("Name"), "The Pigeons");
    await user.click(screen.getByRole("button", { name: "Create project" }));
    expect(await screen.findByRole("heading", { name: "The Pigeons" })).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByRole("link", { name: "The Pigeons" })).toBeInTheDocument(),
    );
  });
});
