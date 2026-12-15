import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "../../app/routes";
import { installFetch, json } from "../../test/fakeServer";

const USER = { id: "u1", email: "alice@example.com", display: "alice" };
const PROJECT = {
  id: "p1",
  title: "Sample family",
  summary: "",
  visibility: "private",
  is_owner: true,
  created_at: "",
  updated_at: "",
};
const ENDPOINT = "https://archivehub.example/api/v1/mcp";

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

describe("Connect your own AI tool", () => {
  it("makes a key shown once, and turns keys off", async () => {
    const key = {
      id: "k1",
      name: "Claude on my laptop",
      hint: "ahk_abc123",
      made_by: "You",
      created_at: "2026-12-15T10:00:00Z",
      expires_at: "2027-12-15T10:00:00Z",
      last_used_at: null,
      active: true,
      revoked: false,
    };
    let keys: (typeof key)[] = [];
    const calls = installFetch({
      "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
      "GET /api/v1/projects": () => json([PROJECT]),
      "GET /api/v1/projects/p1": () => json(PROJECT),
      "GET /api/v1/chats": () => json([]),
      "GET /api/v1/projects/p1/connection-keys": () =>
        json({ endpoint: ENDPOINT, can_make: true, keys }),
      "POST /api/v1/projects/p1/connection-keys": () => {
        keys = [key];
        return json({ ...key, key: "ahk_abc123secret", endpoint: ENDPOINT }, 201);
      },
      "DELETE /api/v1/connection-keys/k1": () => {
        keys = [{ ...key, active: false, revoked: true }];
        return new Response(null, { status: 204 });
      },
    });
    renderAt("/projects/p1/connect");
    expect(
      await screen.findByText("People who may be living are never shared."),
    ).toBeInTheDocument();
    await userEvent.type(await screen.findByLabelText("What it's for"), "Claude on my laptop");
    await userEvent.click(screen.getByRole("button", { name: "Make a key" }));

    const made = await screen.findByRole("region", { name: "Your new key" });
    expect(within(made).getByText("ahk_abc123secret")).toBeInTheDocument();
    expect(within(made).getByText(/won't be shown again/)).toBeInTheDocument();
    expect(
      within(made).getByText(
        `claude mcp add --transport http archivehub ${ENDPOINT} --header "Authorization: Bearer ahk_abc123secret"`,
      ),
    ).toBeInTheDocument();

    const list = screen.getByRole("region", { name: "Keys" });
    expect(await within(list).findByText(/not used yet/)).toBeInTheDocument();
    await userEvent.click(
      within(list).getByRole("button", { name: "Turn off Claude on my laptop" }),
    );
    expect(await within(list).findByText(/turned off/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Your new key" })).toBeNull();
    expect(calls.filter((c) => c.method !== "GET").map((c) => c.method)).toEqual([
      "POST",
      "DELETE",
    ]);
  });
});
