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
const PERSON = {
  id: "a",
  name: "Walter Sample",
  living: false,
  birth: "1890",
  death: "",
  parents: [],
  partners: [],
  children: [],
  facts: [],
};
const FROM_ASSISTANT = {
  id: "l1",
  person_id: "a",
  where: "Open Archives",
  source_key: "open-archives",
  searched_for: "Walter Sample",
  method: "Searched Open Archives through its API for “Walter Sample”; 0 shown.",
  result: "nothing",
  result_label: "Nothing found",
  found: null,
  url: "",
  note: "",
  searched_on: "2026-12-14",
  by_assistant: true,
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

describe("Research log", () => {
  it("lists searches and logs a 'nothing found' with its method", async () => {
    let logged = [FROM_ASSISTANT];
    const calls = installFetch({
      "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
      "GET /api/v1/projects": () => json([PROJECT]),
      "GET /api/v1/projects/p1": () => json(PROJECT),
      "GET /api/v1/chats": () => json([]),
      "GET /api/v1/projects/p1/people/a": () => json(PERSON),
      "GET /api/v1/projects/p1/research-log": () => json(logged),
      "POST /api/v1/projects/p1/research-log": (_u, init) => {
        const body = JSON.parse(String(init.body));
        logged = [
          {
            ...FROM_ASSISTANT,
            ...body,
            id: "l2",
            result_label: "Nothing found",
            by_assistant: false,
          },
          ...logged,
        ];
        return json(logged[0], 201);
      },
    });
    renderAt("/projects/p1/people/a?view=facts");
    const log = await screen.findByRole("region", { name: "Research log" });
    expect(await within(log).findByText(/by the assistant/)).toBeInTheDocument();
    expect(within(log).getByText(/How: Searched Open Archives/)).toBeInTheDocument();

    await userEvent.click(within(log).getByRole("button", { name: "Log a search" }));
    await userEvent.type(within(log).getByLabelText("Where you searched"), "FreeBMD");
    expect(within(log).getByLabelText("What you looked for")).toHaveValue("Walter Sample");
    expect(within(log).getByRole("radio", { name: "Nothing found" })).toBeChecked();
    expect(within(log).getByText(/only means something for the/)).toBeInTheDocument();
    await userEvent.type(
      within(log).getByLabelText("How you searched"),
      "Sample and Sampel, births 1888–1892, all districts",
    );
    await userEvent.click(within(log).getByRole("button", { name: "Save to the log" }));
    expect(await within(log).findByText(/How: Sample and Sampel/)).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      where: "FreeBMD",
      searched_for: "Walter Sample",
      method: "Sample and Sampel, births 1888–1892, all districts",
      result: "nothing",
      url: "",
      note: "",
      searched_on: null,
      person_id: "a",
    });
  });
});
