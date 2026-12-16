import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "../../app/routes";
import { installFetch, json } from "../../test/fakeServer";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };
const base = {
  "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
  "GET /api/v1/projects": () => json([]),
  "GET /api/v1/chats": () => json([]),
};
const PUBS = {
  slug: "pub-history",
  title: "Pub History",
  tagline: "Inns of a market town",
  url: "/h/pub-history/",
  posts: 3,
  last_published: "2026-12-01T10:00:00Z",
  mine: false,
};
const group = (slug: string, name: string, members = 4) => ({
  slug,
  name,
  description: `${name} talk`,
  topic: "other",
  topic_label: "Something else",
  members,
  joined: slug === "casual",
  role: null,
  restricted: false,
  official: true,
  hidden: false,
});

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

describe("Home", () => {
  it("shows homepages to search, the forum groups and your own homepage", async () => {
    const calls = installFetch({
      ...base,
      "GET /api/v1/homepages": (url) =>
        json(new URL(url).searchParams.get("q") === "zzz" ? [] : [PUBS]),
      "GET /api/v1/communities": () =>
        json({
          communities: [
            group("casual", "Casual", 12),
            group("pubs-and-breweries", "Pubs and breweries"),
          ],
          topics: [],
        }),
      "GET /api/v1/home": () =>
        json({
          slug: "me",
          title: "My research",
          tagline: "",
          about: "",
          live: true,
          listed: true,
          url: "/h/me/",
        }),
    });
    renderAt("/home");
    expect(await screen.findByRole("heading", { name: "Home", level: 1 })).toBeInTheDocument();
    const pages = await screen.findByRole("list", { name: "Homepages" });
    expect(within(pages).getByRole("link", { name: "Pub History" })).toHaveAttribute(
      "href",
      "/h/pub-history/",
    );
    expect(within(pages).getByText(/3 posts · last 1 Dec 2026/)).toBeInTheDocument();

    const groups = await screen.findByRole("list", { name: "Forum groups" });
    expect(within(groups).getByRole("link", { name: "Casual" })).toHaveAttribute(
      "href",
      "/forums/casual",
    );
    expect(within(groups).getByText("12 members · Joined")).toBeInTheDocument();

    const side = screen.getByRole("complementary", { name: "Your homepage" });
    expect(
      await within(side).findByRole("link", { name: "View and edit my homepage" }),
    ).toHaveAttribute("href", "/homepage");
    expect(within(side).getByText("On, and listed here.")).toBeInTheDocument();

    const main = screen.getByRole("navigation", { name: "Main" });
    expect(within(main).getByRole("link", { name: "Home" })).toHaveAttribute(
      "aria-current",
      "page",
    );

    await userEvent.type(screen.getByLabelText("Search homepages"), "zzz");
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("No homepages match “zzz”.")).toBeInTheDocument();
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/homepages?q=zzz")).toBe(true));
  });

  it("offers to set up a homepage if you haven't got one", async () => {
    installFetch({
      ...base,
      "GET /api/v1/homepages": () => json([]),
      "GET /api/v1/communities": () => json({ communities: [], topics: [] }),
      "GET /api/v1/home": () => json(null),
    });
    renderAt("/home");
    expect(await screen.findByRole("link", { name: "Set up my homepage" })).toHaveAttribute(
      "href",
      "/homepage",
    );
    expect(await screen.findByText("Nobody has listed a homepage yet.")).toBeInTheDocument();
  });
});
