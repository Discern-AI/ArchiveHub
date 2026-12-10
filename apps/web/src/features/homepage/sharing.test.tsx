import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../../app/routes";
import { graphemes, measure } from "../../lib/sharing";
import { installFetch, json } from "../../test/fakeServer";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };
const LINK = "https://archivehub.example/h/janes-history/the-mill-fire/";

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
  "GET /api/v1/communities": () =>
    json({
      communities: [{ slug: "speen", name: "Speen and Newbury" }],
      topics: [],
    }),
};

const BSKY = {
  id: "a1",
  platform: "bluesky",
  platform_name: "Bluesky",
  handle: "@jane.bsky.social",
  profile_url: "https://bsky.app/profile/jane.bsky.social",
  needs_reconnect: false,
  limits: { max_characters: 300 },
  last_used_at: null,
};

function version(platform: string, name: string, over: object = {}) {
  return {
    platform,
    name,
    note: `Notes for ${name}.`,
    direct: platform === "bluesky" || platform === "mastodon",
    share_url: platform === "x" ? "https://x.com/intent/post?text=x" : "",
    text: `The mill fire\n\n${LINK}`,
    count: 40,
    limit: platform === "x" ? 280 : 300,
    fits: true,
    ...over,
  };
}

function options(over: object = {}) {
  return {
    title: "The mill fire",
    link: LINK,
    link_note: "",
    versions: [
      version("bluesky", "Bluesky"),
      version("x", "X"),
      version("substack", "Substack", {
        limit: null,
        title: "The mill fire",
        html: "<p>It burned.</p>",
      }),
    ],
    accounts: [BSKY],
    connect_enabled: true,
    warnings: [],
    blockers: [],
    pictures: [],
    shares: [],
    ...over,
  };
}

afterEach(() => vi.restoreAllMocks());

describe("Sharing a post", () => {
  it("shows a version for each site, counts as it's edited and fills in share pages", async () => {
    installFetch({ ...base, "GET /api/v1/home/posts/p1/share": () => json(options()) });
    renderAt("/homepage/posts/p1/share");
    const x = await screen.findByRole("region", { name: "X" });
    const words = within(x).getByLabelText("Words for X");
    // The link counts as 23 on X, whatever its length.
    expect(within(x).getByText("38 of 280")).toBeInTheDocument();
    await userEvent.clear(words);
    await userEvent.type(words, "Fire!");
    expect(within(x).getByText("5 of 280")).toBeInTheDocument();
    expect(within(x).getByRole("link", { name: "Open X" })).toHaveAttribute(
      "href",
      "https://x.com/intent/post?text=Fire!",
    );
    const sub = screen.getByRole("region", { name: "Substack" });
    expect(within(sub).getByRole("button", { name: "Copy as formatted text" })).toBeInTheDocument();
    expect(within(sub).getByRole("button", { name: "Copy title" })).toBeInTheDocument();
  });

  it("warns when the words are too long and won't post them", async () => {
    installFetch({ ...base, "GET /api/v1/home/posts/p1/share": () => json(options()) });
    renderAt("/homepage/posts/p1/share");
    const bsky = await screen.findByRole("region", { name: "Bluesky" });
    const words = within(bsky).getByLabelText("Words for Bluesky");
    await userEvent.clear(words);
    await userEvent.click(words);
    await userEvent.paste("x".repeat(305));
    expect(within(bsky).getByText(/shorten it by 5/)).toBeInTheDocument();
    expect(within(bsky).getByRole("button", { name: "Post as @jane.bsky.social" })).toBeDisabled();
  });

  it("posts to Bluesky only after confirming, with the edited words", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home/posts/p1/share": () => json(options()),
      "POST /api/v1/home/posts/p1/share": () =>
        json(
          {
            id: "s1",
            platform: "bluesky",
            destination: "@jane.bsky.social",
            text: "x",
            pictures: 0,
            status: "sent",
            url: "https://bsky.app/profile/did:plc:abc/post/3k",
            error: "",
            created_at: "2026-12-10T10:00:00Z",
            sent_at: "2026-12-10T10:00:00Z",
          },
          201,
        ),
    });
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValue(true);
    renderAt("/homepage/posts/p1/share");
    const bsky = await screen.findByRole("region", { name: "Bluesky" });
    const words = within(bsky).getByLabelText("Words for Bluesky");
    await userEvent.type(words, " #history");
    const postButton = within(bsky).getByRole("button", { name: "Post as @jane.bsky.social" });
    await userEvent.click(postButton);
    expect(calls.some((c) => c.method === "POST")).toBe(false);
    await userEvent.click(postButton);
    expect(confirm.mock.calls[1][0]).toMatch(
      /to Bluesky as @jane.bsky.social now\? It will be public/,
    );
    await waitFor(() =>
      expect(calls.find((c) => c.method === "POST")?.body).toEqual({
        account_id: "a1",
        text: `The mill fire\n\n${LINK} #history`,
        with_pictures: false,
        confirm: true,
        confirm_warnings: false,
        pictures_allowed: false,
        again: false,
      }),
    );
    expect(await within(bsky).findByRole("link", { name: /see it on Bluesky/ })).toHaveAttribute(
      "href",
      "https://bsky.app/profile/did:plc:abc/post/3k",
    );
  });

  it("asks again about living people and pictures shared with permission", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home/posts/p1/share": () =>
        json(
          options({
            warnings: [{ kind: "living", text: "Mary Smith may be living." }],
            pictures: [
              { id: "i1", name: "mill.jpg", rights: "permission", credit: "BRO", open: false },
            ],
            shares: [
              {
                id: "s0",
                platform: "bluesky",
                destination: "@jane.bsky.social",
                text: "x",
                pictures: 1,
                status: "sent",
                url: "https://bsky.app/x",
                error: "",
                created_at: "2026-12-09T10:00:00Z",
                sent_at: "2026-12-09T10:00:00Z",
              },
            ],
          }),
        ),
      "POST /api/v1/home/posts/p1/share": () => json({}, 201),
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderAt("/homepage/posts/p1/share");
    expect(await screen.findByText("Mary Smith may be living.")).toBeInTheDocument();
    const bsky = screen.getByRole("region", { name: "Bluesky" });
    expect(within(bsky).queryByRole("button", { name: /Post/ })).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText(/fine to share on other sites too/));
    await userEvent.click(screen.getByLabelText(/covers posting on other sites too/));
    await userEvent.click(
      within(bsky).getByRole("button", { name: "Post again as @jane.bsky.social" }),
    );
    await waitFor(() =>
      expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({
        with_pictures: true,
        confirm_warnings: true,
        pictures_allowed: true,
        again: true,
      }),
    );
    expect(screen.getByRole("region", { name: "Posted from here" })).toHaveTextContent(
      "@jane.bsky.social",
    );
  });

  it("shares to a community", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/home/posts/p1/share": () => json(options()),
      "POST /api/v1/home/posts/p1/share/community": () =>
        json({ id: "t1", url: "/forums/threads/t1" }, 201),
    });
    renderAt("/homepage/posts/p1/share");
    const card = await screen.findByRole("region", { name: "Share to a community" });
    await userEvent.selectOptions(await within(card).findByLabelText("Community"), "speen");
    expect(within(card).getByLabelText("Title there")).toHaveValue("The mill fire");
    await userEvent.click(within(card).getByRole("button", { name: "Share there" }));
    expect(
      await within(card).findByRole("link", { name: /see it in the community/ }),
    ).toHaveAttribute("href", "/forums/threads/t1");
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      community: "speen",
      title: "The mill fire",
      comment: "",
    });
  });

  it("says to publish first", async () => {
    installFetch({
      ...base,
      "GET /api/v1/home/posts/p1/share": () =>
        json({ detail: "Publish the post on your homepage first." }, 409),
    });
    renderAt("/homepage/posts/p1/share");
    expect(await screen.findByText("Publish the post on your homepage first.")).toBeInTheDocument();
  });
});

describe("Connected accounts", () => {
  it("connects Bluesky with an app password and disconnects", async () => {
    let accounts: object[] = [];
    const calls = installFetch({
      ...base,
      "GET /api/v1/sharing/accounts": () => json({ enabled: true, accounts }),
      "POST /api/v1/sharing/bluesky": () => {
        accounts = [BSKY];
        return json(BSKY, 201);
      },
      "DELETE /api/v1/sharing/accounts/a1": () => {
        accounts = [];
        return new Response(null, { status: 204 });
      },
    });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderAt("/homepage/sharing");
    const form = await screen.findByRole("region", { name: "Connect Bluesky" });
    expect(within(form).getByText(/not your Bluesky password/)).toBeInTheDocument();
    await userEvent.type(within(form).getByLabelText("Your handle"), "jane.bsky.social");
    await userEvent.type(within(form).getByLabelText("App password"), "abcd-efgh-ijkl-mnop");
    await userEvent.click(within(form).getByRole("button", { name: "Connect Bluesky" }));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      handle: "jane.bsky.social",
      app_password: "abcd-efgh-ijkl-mnop",
    });
    const list = await screen.findByRole("list", { name: "Your accounts" });
    expect(within(list).getByText("@jane.bsky.social")).toBeInTheDocument();
    await userEvent.click(within(list).getByRole("button", { name: "Disconnect" }));
    await waitFor(() => expect(calls.some((c) => c.method === "DELETE")).toBe(true));
  });

  it("shows what came back from Mastodon, and says when connecting is off", async () => {
    installFetch({
      ...base,
      "GET /api/v1/sharing/accounts": () => json({ enabled: false, accounts: [] }),
    });
    renderAt("/homepage/sharing?error=Mastodon%20wasn%E2%80%99t%20connected.");
    expect(await screen.findByRole("alert")).toHaveTextContent("Mastodon wasn’t connected.");
    expect(await screen.findByText(/isn't switched on for this site yet/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Connect Bluesky" })).not.toBeInTheDocument();
  });
});

describe("Counting", () => {
  it("counts links as 23 on X and Mastodon, and graphemes on Bluesky", () => {
    const link = "https://archivehub.example/" + "x".repeat(100);
    expect(measure("x", `Hi ${link}`)).toBe(26);
    expect(measure("mastodon", `Hi ${link}`, 23)).toBe(26);
    expect(measure("bluesky", "Café 👍🏽")).toBe(graphemes("Café 👍🏽"));
    expect(measure("x", "日本")).toBe(4);
  });
});
