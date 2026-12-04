import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../../app/routes";
import { installFetch, json } from "../../test/fakeServer";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };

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

const base = {
  "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
  "GET /api/v1/projects": () => json([]),
  "GET /api/v1/chats": () => json([]),
};

function forums(over: object = {}) {
  return {
    rules: ["Be kind and patient.", "Don't post details of people who may still be living."],
    rules_accepted: false,
    public_name: "",
    suspended_until: null,
    moderator: false,
    categories: [
      {
        slug: "pubs-and-breweries",
        name: "Pubs and breweries",
        description: "Inns and licensees.",
        threads: 2,
      },
    ],
    ...over,
  };
}

const T = "2026-11-20T10:00:00+00:00";

function post(over: object = {}) {
  return {
    id: "p1",
    author: "Alice M",
    author_id: "u1",
    mine: true,
    body: "Who ran the Pigeons in 1890?",
    hidden: false,
    hidden_note: "",
    from_blocked: false,
    edited: false,
    created_at: T,
    ...over,
  };
}

const THREAD = {
  id: "t1",
  title: "The Pigeons, 1890",
  category: "pubs-and-breweries",
  category_name: "Pubs and breweries",
  author: "Alice M",
  author_id: "u1",
  locked: false,
  hidden: false,
  last_post_at: T,
  created_at: T,
  can_reply: true,
};

const LISTING = {
  id: "l1",
  kind: "historian",
  kind_label: "Local historian",
  name: "Newbury pub histories",
  summary: "Thirty years researching Newbury's inns.",
  topics: ["pubs"],
  period: "1750–1950",
  offers: [{ key: "talks", label: "Talks" }],
  fees: "Talks £40",
  availability: "",
  area_name: "Newbury",
  latitude: 51.4,
  longitude: -1.32,
  radius_km: 12,
  accepts_enquiries: true,
  status: "live",
  hidden_reason: "",
  owner_name: "Bob",
  owner_id: "u2",
  homepage: null,
  mine: false,
  tips_available: false,
};

afterEach(() => vi.restoreAllMocks());

describe("Forums", () => {
  it("asks for the rules and a public name before posting", async () => {
    let accepted = false;
    const calls = installFetch({
      ...base,
      "GET /api/v1/forums": () => json(forums({ rules_accepted: accepted })),
      "POST /api/v1/forums/rules": () => {
        accepted = true;
        return json({ rules_accepted: true, public_name: "Alice M" });
      },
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
    expect(await screen.findByRole("link", { name: "Pubs and breweries" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Forum rules" })).not.toBeInTheDocument();
  });

  it("shows a thread, hides posts from blocked people and sends replies", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/forums": () => json(forums({ rules_accepted: true })),
      "GET /api/v1/threads/t1": () =>
        json({
          ...THREAD,
          posts: [
            post(),
            post({
              id: "p2",
              author: "Rude",
              author_id: "u3",
              mine: false,
              body: "",
              from_blocked: true,
            }),
            post({
              id: "p3",
              author: "Bob",
              author_id: "u2",
              mine: false,
              body: "",
              hidden: true,
              hidden_note: "Hidden by a moderator: Rule 2",
            }),
          ],
        }),
      "POST /api/v1/threads/t1/posts": () => json(post({ id: "p4" }), 201),
    });
    renderAt("/forums/threads/t1");
    expect(await screen.findByText("Who ran the Pigeons in 1890?")).toBeInTheDocument();
    expect(screen.getByText("A post from someone you've blocked.")).toBeInTheDocument();
    expect(screen.getByText("Hidden by a moderator: Rule 2")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "← Pubs and breweries" })).toHaveAttribute(
      "href",
      "/forums/pubs-and-breweries",
    );
    await userEvent.type(screen.getByLabelText("Your reply"), "Try the licensing registers.");
    await userEvent.click(screen.getByRole("button", { name: "Post reply" }));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      body: "Try the licensing registers.",
    });
  });

  it("sends a report", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/forums": () => json(forums({ rules_accepted: true })),
      "GET /api/v1/threads/t1": () =>
        json({ ...THREAD, posts: [post({ id: "p2", mine: false, author_id: "u2" })] }),
      "POST /api/v1/reports": () =>
        json({ id: "r1", status: "open", note: "Thanks. A moderator will look at it." }, 201),
    });
    renderAt("/forums/threads/t1");
    const item = (await screen.findByText("Who ran the Pigeons in 1890?")).closest("li")!;
    await userEvent.click(within(item).getByRole("button", { name: "Report" }));
    await userEvent.selectOptions(
      within(item).getByLabelText("What's wrong?"),
      "Details of someone who may be living",
    );
    await userEvent.click(within(item).getByRole("button", { name: "Send report" }));
    expect(await within(item).findByText(/A moderator will look at it/)).toBeInTheDocument();
    expect(calls.find((c) => c.path === "/api/v1/reports")?.body).toEqual({
      kind: "post",
      object_id: "p2",
      reason: "living_person",
      detail: "",
    });
  });
});

describe("Directory", () => {
  it("searches near a place and says listings aren't endorsed", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/directory": () =>
        json({
          listings: [{ ...LISTING, covers: true, distance_km: 0.4 }],
          kinds: [{ key: "historian", label: "Local historian" }],
          offers: [{ key: "talks", label: "Talks" }],
          searched: "Listings people have published.",
          place_note: null,
        }),
    });
    renderAt("/directory");
    await userEvent.type(await screen.findByLabelText("Near a place"), "Thatcham");
    await userEvent.click(screen.getByRole("button", { name: "Search the directory" }));
    const list = await screen.findByRole("list", { name: "Listings" });
    expect(within(list).getByText(/Covers this place/)).toBeInTheDocument();
    expect(screen.getByText(/doesn't check or endorse them/)).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/api/v1/directory?place=Thatcham")).toBe(true);
  });

  it("sends an enquiry and explains tips aren't switched on", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/directory/l1": () => json(LISTING),
      "POST /api/v1/directory/l1/enquiries": () =>
        json(
          {
            id: "e1",
            subject: "The Pigeons",
            listing: { id: "l1", name: LISTING.name },
            with: "Bob",
            with_id: "u2",
            role: "sent",
            status: "open",
            unread: false,
            last_message_at: T,
            messages: [],
            blocked: false,
          },
          201,
        ),
      "GET /api/v1/enquiries/e1": () =>
        json({
          id: "e1",
          subject: "The Pigeons",
          listing: { id: "l1", name: LISTING.name },
          with: "Bob",
          with_id: "u2",
          role: "sent",
          status: "open",
          unread: false,
          last_message_at: T,
          messages: [
            {
              id: "m1",
              author: "Alice M",
              mine: true,
              body: "Who held the licence?",
              hidden: false,
              created_at: T,
            },
          ],
          blocked: false,
        }),
    });
    renderAt("/directory/l1");
    expect(await screen.findByText(/Tips aren't switched on yet/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send a tip" })).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Subject"), "The Pigeons");
    await userEvent.type(screen.getByLabelText("Message"), "Who held the licence?");
    await userEvent.click(screen.getByRole("button", { name: "Send enquiry" }));
    expect(await screen.findByText("Who held the licence?")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      subject: "The Pigeons",
      body: "Who held the licence?",
    });
  });

  it("lists your drafts with what to fix, and finds the area on the map", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/directory": () =>
        json({
          listings: [],
          kinds: [{ key: "historian", label: "Local historian" }],
          offers: [{ key: "talks", label: "Talks" }],
          searched: "",
          place_note: null,
        }),
      "GET /api/v1/me/listings": () =>
        json([
          {
            ...LISTING,
            mine: true,
            status: "draft",
            problems: ["Leave out email addresses: people contact you through ArchiveHub."],
          },
        ]),
      "GET /api/v1/locate-place": () =>
        json({ name: "Newbury", latitude: 51.4014, longitude: -1.3231 }),
      "POST /api/v1/me/listings": () => json({ ...LISTING, status: "draft", problems: [] }, 201),
    });
    renderAt("/directory/mine");
    const fix = await screen.findByRole("list", { name: "To fix before listing" });
    expect(within(fix).getByText(/Leave out email addresses/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "List in the directory" })).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "New listing" }));
    await userEvent.type(screen.getByLabelText("Name"), "Thatcham walks");
    await userEvent.type(screen.getByLabelText("Area you cover"), "Newbury");
    await userEvent.click(screen.getByRole("button", { name: "Find on the map" }));
    expect(await screen.findByText("Centre: 51.4014, -1.3231")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    const sent = calls.find((c) => c.method === "POST")?.body as Record<string, unknown>;
    expect(sent).toMatchObject({ name: "Thatcham walks", area_name: "Newbury", latitude: 51.4014 });
  });
});

describe("Account", () => {
  it("shows credits aren't charged yet and can't be bought", async () => {
    installFetch({
      ...base,
      "GET /api/v1/credits": () =>
        json({
          balance: 10,
          charging: false,
          can_buy: false,
          note: "Credits aren't being charged yet.",
          entries: [
            {
              at: T,
              kind: "grant",
              kind_label: "Given by ArchiveHub",
              credits: 10,
              reason: "Pilot",
            },
          ],
        }),
    });
    renderAt("/credits");
    expect(await screen.findByText("10 credits")).toBeInTheDocument();
    expect(screen.getByText("Credits aren't being charged yet.")).toBeInTheDocument();
    expect(screen.getByText(/hasn't set up a payment provider/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Buy credits" })).not.toBeInTheDocument();
    expect(screen.getByText("+10")).toBeInTheDocument();
  });

  it("lets moderators act on a report with a reason", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/moderation/reports": () =>
        json([
          {
            id: "r1",
            kind: "post",
            object_id: "p2",
            reason: "Details of someone who may be living",
            detail: "address",
            status: "open",
            outcome: "",
            created_at: T,
            item: {
              title: "The Pigeons, 1890",
              text: "Her address is 4 X St",
              author: "Bob",
              author_id: "u2",
              link: "/forums/threads/t1",
              hidden: false,
            },
          },
        ]),
      "GET /api/v1/moderation/log": () => json([]),
      "POST /api/v1/moderation/post/p2": () => json({ action: "hide" }),
    });
    renderAt("/moderation");
    expect(await screen.findByText("Her address is 4 X St")).toBeInTheDocument();
    const reports = screen.getByRole("list", { name: "Reports" });
    const hide = within(reports).getByRole("button", { name: "Hide" });
    expect(hide).toBeDisabled();
    await userEvent.type(within(reports).getByLabelText(/Reason/), "Rule 2");
    await userEvent.click(hide);
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      action: "hide",
      reason: "Rule 2",
    });
  });

  it("profile shows the public name and blocked people", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/forums": () => json(forums({ rules_accepted: true, public_name: "Alice M" })),
      "GET /api/v1/blocks": () => json([{ user_id: "u3", name: "Rude" }]),
      "DELETE /api/v1/blocks/u3": () => new Response(null, { status: 204 }),
    });
    renderAt("/profile");
    expect(await screen.findByDisplayValue("Alice M")).toBeInTheDocument();
    expect(screen.getByText(/is never shown to other members/)).toBeInTheDocument();
    const blocked = screen.getByRole("region", { name: "Blocked" });
    await userEvent.click(within(blocked).getByRole("button", { name: "Unblock" }));
    expect(calls.some((c) => c.method === "DELETE" && c.path === "/api/v1/blocks/u3")).toBe(true);
  });
});
