import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../../app/routes";
import { ago } from "../../lib/communities";
import { installFetch, json } from "../../test/fakeServer";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };
const T = new Date(Date.now() - 3 * 3600 * 1000).toISOString();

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

function forums(over: object = {}) {
  return {
    rules: ["Be kind and patient.", "Don't post details of people who may still be living."],
    rules_accepted: true,
    public_name: "Alice M",
    suspended_until: null,
    moderator: false,
    categories: [],
    ...over,
  };
}

const base = {
  "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
  "GET /api/v1/projects": () => json([]),
  "GET /api/v1/chats": () => json([]),
  "GET /api/v1/forums": () => json(forums()),
  "GET /api/v1/communities": () => json({ communities: [], topics: [] }),
};

function summary(over: object = {}) {
  return {
    id: "t1",
    kind: "text",
    title: "Who ran the mill at Speen?",
    community: "speen",
    community_name: "Speen and Newbury",
    author: "Bob T",
    author_id: "u2",
    mine: false,
    score: 4,
    vote: 0,
    saved: false,
    comments: 2,
    link_url: "",
    link_host: "",
    media_url: "",
    media_kind: "",
    media_credit: "",
    media_rights: "",
    flair: null,
    pinned: false,
    locked: false,
    hidden: false,
    hidden_note: "",
    created_at: T,
    last_post_at: T,
    excerpt: "Checked the 1881 census.",
    ...over,
  };
}

const COMMUNITY = {
  slug: "speen",
  name: "Speen and Newbury",
  description: "Two parishes",
  topic: "place",
  topic_label: "A place",
  members: 12,
  joined: false,
  role: null,
  restricted: false,
  official: false,
  hidden: false,
  about: "",
  rules: ["Give your sources"],
  moderators: [{ id: "u9", name: "Carol U", role: "owner" }],
  flairs: [{ id: "f1", name: "Solved", colour: "gold" }],
  can_moderate: false,
  can_post: true,
  banned: null,
  posts: 1,
  created_at: T,
};

function comment(over: object = {}) {
  return {
    id: "c1",
    parent_id: null,
    author: "Carol U",
    author_id: "u3",
    mine: false,
    is_op: false,
    body: "Try the licensing registers.",
    hidden: false,
    hidden_note: "",
    from_blocked: false,
    edited: false,
    score: 3,
    vote: 0,
    depth: 0,
    created_at: T,
    replies: [],
    ...over,
  };
}

function detail(over: object = {}) {
  const { excerpt: _, ...rest } = summary();
  void _;
  return {
    ...rest,
    body: "Checked the 1881 census.",
    edited: false,
    opening_id: "p0",
    community_detail: COMMUNITY,
    can_moderate: false,
    can_comment: true,
    comment_list: [
      comment({
        replies: [
          comment({
            id: "c2",
            parent_id: "c1",
            author: "Bob T",
            author_id: "u2",
            is_op: true,
            body: "Thanks, will do!",
            depth: 1,
          }),
        ],
      }),
      comment({ id: "c3", author: "Rude", author_id: "u4", body: "", from_blocked: true }),
    ],
    ...over,
  };
}

afterEach(() => vi.restoreAllMocks());

describe("Forum feed", () => {
  it("asks for the rules and a public name before anything else", async () => {
    let accepted = false;
    const calls = installFetch({
      ...base,
      "GET /api/v1/forums": () =>
        json(forums({ rules_accepted: accepted, public_name: accepted ? "Alice M" : "" })),
      "POST /api/v1/forums/rules": () => {
        accepted = true;
        return json({ rules_accepted: true, public_name: "Alice M" });
      },
      "GET /api/v1/feed": () => json({ scope: "mine", posts: [], next_page: null }),
    });
    renderAt("/forums");
    const rules = await screen.findByRole("region", { name: "Forum rules" });
    expect(within(rules).getByText("Be kind and patient.")).toBeInTheDocument();
    const accept = within(rules).getByRole("button", { name: "Accept and continue" });
    expect(accept).toBeDisabled();
    await userEvent.type(within(rules).getByLabelText(/Your public name/), "Alice M");
    await userEvent.click(within(rules).getByRole("checkbox"));
    await userEvent.click(accept);
    expect(calls.find((c) => c.path === "/api/v1/forums/rules")?.body).toEqual({
      public_name: "Alice M",
      accept: true,
    });
    await screen.findByText(/Nothing here yet/);
    expect(screen.queryByRole("region", { name: "Forum rules" })).not.toBeInTheDocument();
  });

  it("switches between your communities and everything, and sorts", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/feed": (url) =>
        json({
          scope: url.searchParams.get("scope"),
          posts: url.searchParams.get("scope") === "all" ? [summary()] : [],
          next_page: null,
        }),
    });
    renderAt("/forums");
    expect(await screen.findByText(/Nothing here yet/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Everything" }));
    const list = await screen.findByRole("list", { name: "Posts" });
    expect(within(list).getByRole("link", { name: "Who ran the mill at Speen?" })).toHaveAttribute(
      "href",
      "/forums/threads/t1",
    );
    expect(within(list).getByRole("link", { name: "Speen and Newbury" })).toHaveAttribute(
      "href",
      "/forums/speen",
    );
    expect(within(list).getByText("3 hours ago")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Top" }));
    await userEvent.selectOptions(screen.getByLabelText("From"), "All time");
    expect(calls.some((c) => c.path === "/api/v1/feed?scope=all&sort=top&t=all&page=1")).toBe(true);
  });

  it("votes up, then takes the vote back", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/feed": () => json({ scope: "mine", posts: [summary()], next_page: null }),
      "POST /api/v1/votes": (_u, init) => {
        const v = JSON.parse(String(init.body)).value;
        return json({ id: "t1", score: 4 + v, vote: v });
      },
    });
    renderAt("/forums");
    const votes = await screen.findByRole("group", { name: "Votes for this post" });
    const up = within(votes).getByRole("button", { name: "Vote up" });
    await userEvent.click(up);
    expect(await within(votes).findByLabelText("Score 5")).toBeInTheDocument();
    expect(up).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(up);
    expect(await within(votes).findByLabelText("Score 4")).toBeInTheDocument();
    const sent = calls.filter((c) => c.path === "/api/v1/votes").map((c) => c.body);
    expect(sent).toEqual([
      { kind: "thread", id: "t1", value: 1 },
      { kind: "thread", id: "t1", value: 0 },
    ]);
  });

  it("can't vote on your own post", async () => {
    installFetch({
      ...base,
      "GET /api/v1/feed": () =>
        json({ scope: "mine", posts: [summary({ mine: true })], next_page: null }),
    });
    renderAt("/forums");
    const votes = await screen.findByRole("group", { name: "Votes for this post" });
    expect(within(votes).getByRole("button", { name: "Vote up" })).toBeDisabled();
  });
});

describe("A community", () => {
  it("shows rules and moderators, joins, and posts a link with a flair", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/communities/speen": () => json(COMMUNITY),
      "GET /api/v1/communities/speen/posts": () => json({ posts: [summary()], next_page: null }),
      "POST /api/v1/communities/speen/membership": () => json({ ...COMMUNITY, joined: true }),
      "POST /api/v1/communities/speen/posts": () => json(detail({ id: "t9" }), 201),
      "GET /api/v1/posts/t9": () => json(detail({ id: "t9" })),
    });
    renderAt("/forums/speen");
    const rules = await screen.findByRole("region", { name: "Community rules" });
    expect(within(rules).getByText("Give your sources")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Moderators" })).toHaveTextContent("Carol U");
    await userEvent.click(screen.getByRole("button", { name: "Join" }));
    expect(calls.some((c) => c.method === "POST" && c.path.endsWith("/membership"))).toBe(true);

    await userEvent.click(screen.getByRole("button", { name: "Create a post" }));
    const form = screen.getByRole("region", { name: "Create a post" });
    await userEvent.click(within(form).getByRole("tab", { name: "Link" }));
    const post = within(form).getByRole("button", { name: "Post" });
    await userEvent.type(within(form).getByLabelText("Title"), "Mill history");
    expect(post).toBeDisabled();
    await userEvent.type(within(form).getByLabelText("Link"), "https://example.org/mill");
    await userEvent.selectOptions(within(form).getByLabelText("Flair"), "Solved");
    await userEvent.click(post);
    expect(
      calls.find((c) => c.path === "/api/v1/communities/speen/posts" && c.method === "POST")?.body,
    ).toEqual({
      title: "Mill history",
      kind: "link",
      body: "",
      link_url: "https://example.org/mill",
      media_file_id: null,
      media_rights: "",
      media_credit: "",
      flair_id: "f1",
    });
    expect(
      await screen.findByRole("heading", { level: 1, name: /Who ran the mill/ }),
    ).toBeInTheDocument();
  });

  it("asks a picture's rights, and a credit unless it's yours", async () => {
    installFetch({
      ...base,
      "GET /api/v1/communities/speen": () => json(COMMUNITY),
      "GET /api/v1/communities/speen/posts": () => json({ posts: [], next_page: null }),
      "GET /api/v1/projects": () => json([{ id: "pr1", title: "Papers" }]),
      "GET /api/v1/projects/pr1/files": () =>
        json([{ id: "f9", name: "mill.jpg", kind: "image", has_preview: true }]),
    });
    renderAt("/forums/speen");
    await userEvent.click(await screen.findByRole("button", { name: "Create a post" }));
    const form = screen.getByRole("region", { name: "Create a post" });
    await userEvent.click(within(form).getByRole("tab", { name: "Picture" }));
    await userEvent.type(within(form).getByLabelText("Title"), "The mill");
    await userEvent.click(await within(form).findByRole("button", { name: /mill\.jpg/ }));
    const post = within(form).getByRole("button", { name: "Post" });
    expect(post).toBeDisabled();
    await userEvent.selectOptions(
      within(form).getByLabelText("Can you share it?"),
      "I have permission to share it",
    );
    expect(post).toBeDisabled();
    await userEvent.type(within(form).getByLabelText("Credit"), "Berkshire Record Office");
    expect(post).toBeEnabled();
    expect(within(form).getByText(/without their camera and location data/)).toBeInTheDocument();
  });

  it("tells people when they've been stopped from posting", async () => {
    installFetch({
      ...base,
      "GET /api/v1/communities/speen": () =>
        json({ ...COMMUNITY, can_post: false, banned: { reason: "Spam", until: null } }),
      "GET /api/v1/communities/speen/posts": () => json({ posts: [], next_page: null }),
    });
    renderAt("/forums/speen");
    expect(await screen.findByText(/stopped you posting here: Spam/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create a post" })).not.toBeInTheDocument();
  });
});

describe("A post", () => {
  it("shows threaded comments, collapses them and replies to one", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/posts/t1": () => json(detail()),
      "POST /api/v1/posts/t1/comments": () => json(comment({ id: "c9" }), 201),
    });
    renderAt("/forums/threads/t1");
    expect(await screen.findByText("Thanks, will do!")).toBeInTheDocument();
    expect(screen.getByText("OP")).toBeInTheDocument();
    expect(screen.getByText("A comment from someone you've blocked.")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Hide comment by Carol U" }));
    expect(screen.queryByText("Thanks, will do!")).not.toBeInTheDocument();
    expect(screen.getByText(/1 more reply/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show comment by Carol U" }));

    const first = screen.getByText("Try the licensing registers.").closest("li")!;
    await userEvent.click(within(first).getAllByRole("button", { name: "Reply" })[0]);
    await userEvent.type(screen.getByLabelText("Reply to Carol U"), "Which years?");
    await userEvent.click(screen.getByRole("button", { name: "Post reply" }));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      body: "Which years?",
      parent_id: "c1",
    });
  });

  it("adds a top-level comment and reports one", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/posts/t1": () => json(detail()),
      "POST /api/v1/posts/t1/comments": () => json(comment({ id: "c9" }), 201),
      "POST /api/v1/reports": () =>
        json({ id: "r1", status: "open", note: "Thanks. A moderator will look at it." }, 201),
    });
    renderAt("/forums/threads/t1");
    await userEvent.type(await screen.findByLabelText("Add a comment"), "Great find.");
    await userEvent.click(screen.getByRole("button", { name: "Comment" }));
    expect(calls.find((c) => c.path === "/api/v1/posts/t1/comments")?.body).toEqual({
      body: "Great find.",
      parent_id: null,
    });
    const first = screen.getByText("Try the licensing registers.").closest("li")!;
    await userEvent.click(within(first).getAllByRole("button", { name: "Report" })[0]);
    await userEvent.click(within(first).getByRole("button", { name: "Send report" }));
    expect(calls.find((c) => c.path === "/api/v1/reports")?.body).toMatchObject({
      kind: "post",
      object_id: "c1",
    });
  });

  it("says a locked post takes no comments, and lets moderators unlock it", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/posts/t1": () =>
        json(detail({ locked: true, can_comment: false, can_moderate: true })),
      "POST /api/v1/communities/speen/moderate/thread/t1": () => json({ action: "unlock" }),
    });
    vi.spyOn(window, "prompt").mockReturnValue("Calmer now");
    renderAt("/forums/threads/t1");
    expect(await screen.findByText("This post is locked: no new comments.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Add a comment")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Unlock" }));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      action: "unlock",
      reason: "Calmer now",
    });
  });
});

describe("Community moderators", () => {
  it("hide a reported comment or say it breaks no rule, with a reason", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/communities/speen": () => json({ ...COMMUNITY, can_moderate: true }),
      "GET /api/v1/communities/speen/reports": () =>
        json([
          {
            id: "r1",
            kind: "post",
            object_id: "c1",
            post_id: "t1",
            reason: "Details of someone who may be living",
            detail: "",
            text: "Her address is 4 X St",
            created_at: T,
          },
        ]),
      "POST /api/v1/communities/speen/moderate/post/c1": () => json({ action: "hide" }),
      "POST /api/v1/communities/speen/reports/r1/dismiss": () => json({ status: "dismissed" }),
    });
    renderAt("/forums/speen/mod");
    const reports = await screen.findByRole("list", { name: "Reports" });
    expect(within(reports).getByText("Her address is 4 X St")).toBeInTheDocument();
    const hide = within(reports).getByRole("button", { name: "Hide" });
    expect(hide).toBeDisabled();
    await userEvent.type(within(reports).getByLabelText(/Reason/), "Rule 2");
    await userEvent.click(hide);
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      action: "hide",
      reason: "Rule 2",
    });
    await userEvent.click(within(reports).getByRole("button", { name: "Breaks no rule" }));
    expect(calls.find((c) => c.path.endsWith("/dismiss"))?.body).toEqual({ reason: "Rule 2" });
  });

  it("keeps the tools from people who aren't moderators", async () => {
    installFetch({
      ...base,
      "GET /api/v1/communities/speen": () => json(COMMUNITY),
    });
    renderAt("/forums/speen/mod");
    expect(
      await screen.findByText("Only this community's moderators can use these tools."),
    ).toBeInTheDocument();
  });

  it("add a flair", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/communities/speen": () => json({ ...COMMUNITY, can_moderate: true }),
      "GET /api/v1/communities/speen/reports": () => json([]),
      "POST /api/v1/communities/speen/flairs": () =>
        json({ id: "f2", name: "Help wanted", colour: "blue" }, 201),
    });
    renderAt("/forums/speen/mod");
    await userEvent.click(await screen.findByRole("tab", { name: "Flairs" }));
    await userEvent.type(screen.getByLabelText("New flair"), "Help wanted");
    await userEvent.selectOptions(screen.getByLabelText("Colour"), "Blue");
    await userEvent.click(screen.getByRole("button", { name: "Add flair" }));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      name: "Help wanted",
      colour: "blue",
    });
  });
});

describe("ago", () => {
  it("counts minutes, hours and days, then gives a date", () => {
    const now = Date.parse("2026-12-10T12:00:00Z");
    expect(ago("2026-12-10T11:59:30Z", now)).toBe("just now");
    expect(ago("2026-12-10T11:00:00Z", now)).toBe("1 hour ago");
    expect(ago("2026-12-08T12:00:00Z", now)).toBe("2 days ago");
    expect(ago("2026-11-01T12:00:00Z", now)).toBe("1 Nov 2026");
  });
});
