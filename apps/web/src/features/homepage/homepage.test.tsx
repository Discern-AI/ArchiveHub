import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "../../app/routes";
import { previewHtml, type Post } from "../../lib/homepage";
import { installFetch, json } from "../../test/fakeServer";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };
const base = {
  "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
  "GET /api/v1/projects": () => json([]),
  "GET /api/v1/chats": () => json([]),
};
const HOME = {
  slug: "janes-history",
  title: "Jane's history",
  tagline: "",
  about: "",
  live: true,
  url: "/h/janes-history/",
};
const POST: Post = {
  id: "post1",
  kind: "article",
  topic: "",
  in_feed: true,
  title: "The mill fire",
  slug: "the-mill-fire",
  summary: "",
  status: "draft",
  source: "chat",
  published_at: null,
  original_url: "",
  first_published: null,
  url: "/h/janes-history/the-mill-fire/",
  updated_at: "",
  body: "It burned in 1887. Mary Smith saw it.",
  images: [],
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

describe("Homepage", () => {
  it("sets up a homepage", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home": () => json(null),
      "PUT /api/v1/home": (_u, init) => json({ ...JSON.parse(String(init.body)), url: "/h/x/" }),
      "GET /api/v1/home/posts": () => json([]),
    });
    renderAt("/homepage");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Title"), "Jane's history");
    await user.type(screen.getByLabelText("Web address"), "janes-history");
    await user.click(screen.getByRole("button", { name: "Create homepage" }));
    await waitFor(() =>
      expect(calls.find((c) => c.method === "PUT")?.body).toMatchObject({
        slug: "janes-history",
        title: "Jane's history",
        live: false,
      }),
    );
    expect(await screen.findByRole("heading", { name: "Posts" })).toBeTruthy();
  }, 10000);

  it("lists posts with where they came from", async () => {
    installFetch({
      ...base,
      "GET /api/v1/home": () => json(HOME),
      "GET /api/v1/home/posts": () =>
        json([
          POST,
          { ...POST, id: "p2", title: "Old one", source: "wordpress", status: "published" },
        ]),
    });
    renderAt("/homepage");
    expect(await screen.findByRole("link", { name: "The mill fire" })).toBeTruthy();
    expect(screen.getByText(/Drafted in chat/)).toBeTruthy();
    expect(screen.getByText(/Imported from WordPress/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "View your homepage" })).toBeTruthy();
  });

  it("needs warnings confirmed before publishing", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home/posts/post1": () => json(POST),
      "POST /api/v1/home/posts/post1/check": () =>
        json({
          ok: true,
          blockers: [],
          warnings: [{ kind: "living", text: "Mary Smith may be living." }],
        }),
      "POST /api/v1/home/posts/post1/publish": () =>
        json({ ...POST, status: "published", published_at: "2026-11-11T10:00:00Z" }),
      "GET /api/v1/home/posts/post1/social": () =>
        json({
          link: "http://x/h/janes-history/the-mill-fire/",
          note: "Copy and paste these yourself.",
          posts: [{ for: "Short posts", text: "The mill fire\nhttp://x", limit: 280 }],
        }),
    });
    renderAt("/homepage/posts/post1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Check before publishing" }));
    expect(await screen.findByText("Mary Smith may be living.")).toBeTruthy();
    const publish = screen.getByRole("button", { name: "Approve and publish" });
    expect((publish as HTMLButtonElement).disabled).toBe(true);
    await user.click(screen.getByLabelText(/checked these/));
    await user.click(publish);
    await waitFor(() =>
      expect(calls.find((c) => c.path.endsWith("/publish"))?.body).toEqual({
        confirm_warnings: true,
      }),
    );
    expect(await screen.findByRole("button", { name: "Take it down" })).toBeTruthy();
    expect(await screen.findByLabelText("Short posts")).toBeTruthy();
  }, 10000);

  it("shows blockers and offers no publish button", async () => {
    installFetch({
      ...base,
      "GET /api/v1/home/posts/post1": () => json(POST),
      "POST /api/v1/home/posts/post1/check": () =>
        json({
          ok: false,
          blockers: [{ kind: "rights", text: "Say whose picture “mill.jpg” is." }],
          warnings: [],
        }),
    });
    renderAt("/homepage/posts/post1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Check before publishing" }));
    expect(await screen.findByText("Say whose picture “mill.jpg” is.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Approve and publish" })).toBeNull();
  });
});

const W = (id: string, type: string, settings = {}) => ({ id, type, width: "full", settings });
const LAYOUT = {
  theme: { accent: "green", font: "serif", header: "simple", banner: "" },
  pages: [
    {
      slug: "",
      title: "Home",
      widgets: [
        W("w000001", "intro", { heading: "About me", text: "Hi" }),
        W("w000002", "feed", { heading: "Latest", limit: 10, kinds: ["note"] }),
      ],
    },
    {
      slug: "blog",
      title: "Blog",
      widgets: [W("w000003", "blog", { heading: "Blog", limit: 20 })],
    },
  ],
};
const DESIGN = {
  draft: LAYOUT,
  published: LAYOUT,
  unpublished_changes: false,
  layout_published_at: null,
  catalogue: [
    {
      type: "intro",
      label: "Introduction",
      help: "Who you are",
      fields: {
        heading: { type: "str", default: "", options: null },
        text: { type: "text", default: "", options: null },
      },
    },
    {
      type: "feed",
      label: "Feed",
      help: "Latest posts",
      fields: {
        heading: { type: "str", default: "Latest", options: null },
        limit: { type: "int", default: 10, options: null },
      },
    },
    {
      type: "blog",
      label: "Blog",
      help: "Articles",
      fields: { heading: { type: "str", default: "Blog", options: null } },
    },
    {
      type: "timeline",
      label: "Timeline",
      help: "Dates and what happened",
      fields: {
        heading: { type: "str", default: "Timeline", options: null },
        items: { type: "timeline", default: [], options: null },
      },
    },
  ],
  theme_options: {
    accent: ["green", "blue"],
    font: ["serif", "sans"],
    header: ["simple", "banner"],
  },
  history: [],
  preview_url: "/h/janes-history/?preview=draft",
};

describe("Designer", () => {
  it("adds, edits and removes widgets, and publishes", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home/design": () => json(DESIGN),
      "PUT /api/v1/home/design": (_u, init) => {
        const { layout } = JSON.parse(String(init.body));
        return json({
          ...DESIGN,
          draft: layout,
          unpublished_changes: true,
          history: [
            { id: "r1", note: "x", published: false, by_chat: false, at: "2026-12-10T10:00:00Z" },
          ],
        });
      },
      "POST /api/v1/home/design/publish": () => json({ ...DESIGN, note: "Published." }),
    });
    renderAt("/homepage/design");
    const user = userEvent.setup();
    expect(await screen.findByText("About me")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: /\+ Timeline/ }));
    await waitFor(() => expect(calls.filter((c) => c.method === "PUT")).toHaveLength(1));
    const added = (calls[calls.length - 1].body as { layout: typeof LAYOUT }).layout.pages[0]
      .widgets;
    expect(added.map((w) => w.type)).toEqual(["intro", "feed", "timeline"]);
    // The new widget's settings open: add a date and save.
    await user.click(await screen.findByRole("button", { name: "+ Add a date" }));
    await user.type(screen.getByLabelText("Event 1 date"), "1851");
    await user.type(screen.getByLabelText("Event 1 text"), "Moved to Speen");
    await user.click(screen.getByRole("button", { name: "Save widget" }));
    await waitFor(() => {
      const last = calls.filter((c) => c.method === "PUT").at(-1)!.body as {
        layout: typeof LAYOUT;
      };
      expect(last.layout.pages[0].widgets[2].settings).toMatchObject({
        items: [{ when: "1851", text: "Moved to Speen" }],
      });
    });
    await user.click(screen.getByRole("button", { name: "Close" }));
    await user.click(screen.getByRole("button", { name: "Remove Feed" }));
    await waitFor(() => {
      const last = calls.filter((c) => c.method === "PUT").at(-1)!.body as {
        layout: typeof LAYOUT;
      };
      expect(last.layout.pages[0].widgets.map((w) => w.type)).toEqual(["intro", "timeline"]);
    });
    await user.click(screen.getByRole("button", { name: "Publish design" }));
    expect(await screen.findByText("Published.")).toBeTruthy();
  }, 15000);

  it("switches pages and adds a page", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home/design": () => json(DESIGN),
      "PUT /api/v1/home/design": (_u, init) =>
        json({ ...DESIGN, draft: JSON.parse(String(init.body)).layout }),
    });
    renderAt("/homepage/design");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Blog", pressed: false }));
    expect(screen.getByRole("region", { name: "Widgets on Blog" })).toBeTruthy();
    await user.click(screen.getByRole("tab", { name: "Pages" }));
    await user.type(screen.getByLabelText("New page title"), "The Smiths");
    await user.click(screen.getByRole("button", { name: "Add page" }));
    await waitFor(() => {
      const last = calls.filter((c) => c.method === "PUT").at(-1)!.body as {
        layout: typeof LAYOUT;
      };
      expect(last.layout.pages.map((p) => p.slug)).toEqual(["", "blog", "the-smiths"]);
    });
  }, 15000);
});

describe("Writing", () => {
  it("starts a short post from the kind picker", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home": () => json(HOME),
      "GET /api/v1/home/posts": () => json([]),
      "POST /api/v1/home/posts": () => json({ ...POST, kind: "note" }, 201),
      "GET /api/v1/home/posts/post1": () => json({ ...POST, kind: "note", body: "" }),
    });
    renderAt("/homepage");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /\+ Short post/ }));
    await waitFor(() =>
      expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({ kind: "note" }),
    );
    const box = await screen.findByLabelText("What would you like to say?");
    await user.type(box, "Found him in 1921!");
    expect(screen.getByText(/18 of 1000 characters/)).toBeTruthy();
    expect(screen.queryByLabelText("Title")).toBeNull();
  }, 10000);
});

describe("previewHtml", () => {
  it("escapes everything and keeps only the subset", () => {
    const html = previewHtml(
      "## Hi <script>x()</script>\n\n**b** [ok](https://e.org) [no](javascript:x)",
      [],
    );
    expect(html).not.toContain("<script>");
    expect(html).toContain("<h2>Hi &lt;script&gt;");
    expect(html).toContain('<a href="https://e.org"');
    expect(html).not.toContain('href="javascript');
    expect(html).toContain("<strong>b</strong>");
  });

  it("shows wiki links as words", () => {
    expect(previewHtml("See [[Mary Smith|Mary]].", [])).toContain(">Mary</span>");
  });

  it("marks pictures that aren't attached", () => {
    expect(previewHtml("![x](image:00000000-0000-0000-0000-000000000000)", [])).toContain(
      "isn't attached",
    );
  });
});
