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
  id: "w",
  name: "Walter Sample",
  living: false,
  birth: "1851",
  death: "1902",
  parents: [],
  partners: [],
  children: [],
  facts: [],
};
const BODY =
  "Dear Sample Record Office team,\n\nI am researching my family history…\n\n[Your name]";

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

describe("Write to an archive", () => {
  it("drafts a letter to edit and send yourself; nothing is sent", async () => {
    const calls = installFetch({
      "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
      "GET /api/v1/projects": () => json([PROJECT]),
      "GET /api/v1/projects/p1": () => json(PROJECT),
      "GET /api/v1/chats": () => json([]),
      "GET /api/v1/projects/p1/people/w": () => json(PERSON),
      "GET /api/v1/projects/p1/research-log": () => json([]),
      "GET /api/v1/projects/p1/people/w/letter": () =>
        json({
          wants: [
            { key: "general", label: "Anything about them" },
            { key: "baptism", label: "A baptism" },
          ],
          to: [{ name: "Sample Record Office", why: "Record office for Sampleton", url: "" }],
        }),
      "POST /api/v1/projects/p1/people/w/letter": () =>
        json({
          to: "Sample Record Office",
          subject: "Enquiry: a baptism for Walter Sample (1851)",
          body: BODY,
          checks: ["Fill in your name and how they can reply."],
          note: "A draft for you to edit and send yourself. ArchiveHub hasn't sent or saved it.",
        }),
    });
    renderAt("/projects/p1/people/w?view=facts");
    await userEvent.click(await screen.findByText("Write to an archive"));
    await userEvent.selectOptions(
      await screen.findByLabelText("What you're asking for"),
      "baptism",
    );
    await userEvent.type(screen.getByLabelText("To"), "Sample Record Office");
    await userEvent.click(screen.getByRole("button", { name: "Draft the letter" }));

    const draft = await screen.findByRole("region", { name: "Letter draft" });
    expect(within(draft).getByText(/hasn't sent or saved it/)).toBeInTheDocument();
    const letter = within(draft).getByLabelText("Letter");
    expect(letter).toHaveValue(BODY);
    await userEvent.clear(letter);
    await userEvent.type(letter, "My own words");
    const mail = within(draft).getByRole("link", { name: "Open in your email" });
    expect(mail.getAttribute("href")).toContain("body=My%20own%20words");
    expect(mail.getAttribute("href")).toMatch(/^mailto:\?subject=Enquiry/);

    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      to: "Sample Record Office",
      wants: "baptism",
      details: "",
    });
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(1);
  });
});
