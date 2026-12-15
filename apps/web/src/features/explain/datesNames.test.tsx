import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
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

describe("Old dates, places and names", () => {
  it("reads a date, a birth year from an age, a place in a year and the forms of a name", async () => {
    const calls = installFetch({
      "GET /_allauth/browser/v1/auth/session": () => json({ data: { user: USER } }),
      "GET /api/v1/projects": () => json([]),
      "GET /api/v1/chats": () => json([]),
      "GET /api/v1/old-dates": () =>
        json({
          readings: [
            {
              kind: "regnal",
              notes: ["Regnal years ran from the day the reign began."],
              readings: [
                {
                  monarch: "George III",
                  year: 5,
                  from: "25 October 1764",
                  to: "24 October 1765",
                  note: "",
                },
              ],
            },
          ],
          note: null,
        }),
      "GET /api/v1/born-from-age": () =>
        json({ born: "in 1791–1796", notes: ["The 1841 census rounded adults' ages down."] }),
      "GET /api/v1/place-then": () =>
        json({
          found: true,
          summary:
            "Lemberg in 1890: Austria (Austria-Hungary from 1867); Kingdom of Galicia and Lodomeria. A record of the time would say “Lemberg, Galicia, Austria”. Today: Ukraine.",
          region: "Galicia",
          today: "Ukraine",
          basis: "First Partition of Poland (1772); the end of Austria-Hungary (1918).",
          note: "Record the place as it was named then, with today's name beside it.",
          search_today: "Poland, Ukraine and Austria",
          then: [
            {
              from: 1772,
              to: 1918,
              state: "Austria",
              unit: "Galicia",
              called: "Lemberg, Galicia, Austria",
              languages: "Latin, German and Polish",
            },
          ],
          timeline: [
            { from: 1772, to: 1918, state: "Austria", unit: "Galicia", called: "", languages: "" },
            {
              from: 1945,
              to: null,
              state: "Ukraine",
              unit: "Lviv Oblast",
              called: "",
              languages: "",
            },
          ],
        }),
      "GET /api/v1/name-variants": () =>
        json({
          name: "Gulielmus Smyth",
          given: {
            stands_for: ["William"],
            latin: ["Gulielmus"],
            pet_names: ["Bill"],
            abbreviations: ["Wm"],
          },
          surname: {
            name: "Smyth",
            spellings: ["Smith"],
            soundex: "S530",
            daitch_mokotoff: ["463000"],
          },
          note: "Spellings are suggestions.",
        }),
    });
    renderAt("/explain");
    const panel = await screen.findByRole("region", { name: "Old dates, places and names" });

    await userEvent.type(within(panel).getByLabelText("The date as written"), "5 Geo. III");
    await userEvent.click(within(panel).getByRole("button", { name: "Read it" }));
    const readings = await within(panel).findByLabelText("Date readings");
    expect(readings).toHaveTextContent("Year 5 of George III: 25 October 1764 to 24 October 1765");

    await userEvent.type(within(panel).getByLabelText("Age"), "45");
    await userEvent.type(within(panel).getByLabelText("In the year"), "1841");
    await userEvent.type(within(panel).getByLabelText("Record (optional)"), "1841 census");
    await userEvent.click(within(panel).getByRole("button", { name: "Work it out" }));
    expect(await within(panel).findByLabelText("Birth year")).toHaveTextContent(
      "Born in 1791–1796",
    );

    await userEvent.type(within(panel).getByLabelText("Place name"), "Lemberg, Galicia");
    await userEvent.type(within(panel).getByLabelText("In which year"), "1890");
    await userEvent.click(within(panel).getByRole("button", { name: "Look it up" }));
    const then = await within(panel).findByLabelText("Place then");
    expect(then).toHaveTextContent("would say “Lemberg, Galicia, Austria”");
    expect(then).toHaveTextContent("Records were kept in: Latin, German and Polish.");
    expect(then).toHaveTextContent("1945–today: Ukraine; Lviv Oblast");
    expect(then).toHaveTextContent("Search the archives of Poland, Ukraine and Austria.");

    await userEvent.type(within(panel).getByLabelText("Name as written"), "Gulielmus Smyth");
    await userEvent.click(within(panel).getByRole("button", { name: "Find forms" }));
    const forms = await within(panel).findByLabelText("Name forms");
    expect(forms).toHaveTextContent("First name stands forWilliam");
    expect(forms).toHaveTextContent("S530");

    expect(calls.map((c) => c.path)).toEqual(
      expect.arrayContaining([
        "/api/v1/old-dates?text=5+Geo.+III&place=",
        "/api/v1/born-from-age?age=45&year=1841&record=1841+census",
        "/api/v1/name-variants?name=Gulielmus+Smyth",
        "/api/v1/place-then?place=Lemberg%2C+Galicia&year=1890",
      ]),
    );
  });
});
