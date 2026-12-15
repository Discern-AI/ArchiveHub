import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { AppRoutes } from "../../app/routes";
import { installFetch, json } from "../../test/fakeServer";

// Synthetic people only.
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
const brief = (id: string, name: string) => ({ id, name, living: false, birth: "", death: "" });
const PERSON = {
  ...brief("sam", "Sam Sample"),
  parents: [],
  partners: [],
  children: [],
  facts: [],
};
const WALTER = { id: "w", name: "Walter Sample" };
const EDITH = { id: "e", name: "Edith Sample" };
const RELATED = {
  found: true,
  summary: "Joe Sample is Sam Sample's first cousin once removed",
  ways: [
    {
      kind: "blood",
      term: "first cousin once removed",
      summary: "Joe Sample is Sam Sample's first cousin once removed",
      path: [
        { id: "sam", name: "Sam Sample" },
        { id: "tom", name: "Tom Sample" },
        WALTER,
        { id: "ann", name: "Ann Sample" },
        { id: "kate", name: "Kate Sample" },
        { id: "joe", name: "Joe Sample" },
      ],
      through: [WALTER, EDITH],
    },
  ],
  note: "Worked out from the parent and partner links in this tree.",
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

describe("How are we related?", () => {
  it("shows the relationship and the line between two people", async () => {
    const calls = installFetch({
      "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
      "GET /api/v1/projects": () => json([PROJECT]),
      "GET /api/v1/projects/p1": () => json(PROJECT),
      "GET /api/v1/chats": () => json([]),
      "GET /api/v1/projects/p1/people/sam": () => json(PERSON),
      "GET /api/v1/projects/p1/people": () =>
        json([brief("sam", "Sam Sample"), brief("joe", "Joe Sample")]),
      "GET /api/v1/projects/p1/research-log": () => json([]),
      "GET /api/v1/projects/p1/relationship": () => json(RELATED),
    });
    renderAt("/projects/p1/people/sam?view=facts");
    await userEvent.click(await screen.findByText("How are we related?"));
    const pick = screen.getByLabelText("How is Sam Sample related to…");
    expect(within(pick).queryByRole("option", { name: "Sam Sample" })).toBeNull();
    await userEvent.selectOptions(
      pick,
      await within(pick).findByRole("option", { name: "Joe Sample" }),
    );
    expect(
      await screen.findByText("Joe Sample is Sam Sample's first cousin once removed."),
    ).toBeInTheDocument();
    const line = screen.getByRole("list", { name: "The line from Sam Sample" });
    expect(
      within(line)
        .getAllByRole("link")
        .map((a) => a.textContent),
    ).toEqual([
      "Sam Sample",
      "Tom Sample",
      "Walter Sample",
      "Ann Sample",
      "Kate Sample",
      "Joe Sample",
    ]);
    expect(
      screen.getByText(/Shared ancestors: Walter Sample and Edith Sample/),
    ).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/api/v1/projects/p1/relationship?a=sam&b=joe")).toBe(true);
  });
});
