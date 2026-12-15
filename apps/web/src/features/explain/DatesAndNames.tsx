/**
 * Old dates and names: read a date as written (double dates, feasts, regnal years,
 * Julian dates), a birth year from an age, and the forms of a name to search for.
 * Worked out on our server; nothing is sent anywhere else.
 */
import { type FormEvent, useState } from "react";
import { request } from "../../lib/api";

interface Reading {
  kind: "day" | "feast" | "regnal" | "double";
  as_written?: string;
  gregorian?: string;
  feast?: string;
  region?: string;
  notes: string[];
  readings?: { monarch: string; year: number; from: string; to: string; note: string }[];
}
interface DateResult {
  readings: Reading[];
  note: string | null;
}
interface BornResult {
  born: string;
  notes: string[];
}
interface NameResult {
  name: string;
  given?: { stands_for: string[]; latin: string[]; pet_names: string[]; abbreviations: string[] };
  surname: { name: string; spellings: string[]; soundex: string; daitch_mokotoff: string[] };
  note: string;
}

const field = "min-h-11 rounded-lg border border-control bg-surface px-3";
const go = "min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white";
const q = (o: Record<string, string>) => new URLSearchParams(o).toString();

function Notes({ notes }: { notes: string[] }) {
  return notes.length ? (
    <ul className="m-0 flex flex-col gap-1 pl-5 text-sm text-muted">
      {notes.map((n) => (
        <li key={n}>{n}</li>
      ))}
    </ul>
  ) : null;
}

function DateReading({ r }: { r: Reading }) {
  if (r.kind === "regnal")
    return (
      <div className="flex flex-col gap-1">
        {r.readings!.map((x) => (
          <p key={x.monarch} className="m-0">
            <strong>
              Year {x.year} of {x.monarch}
            </strong>
            : {x.from} to {x.to}
            {x.note && <span className="text-muted"> ({x.note})</span>}
          </p>
        ))}
        <Notes notes={r.notes} />
      </div>
    );
  return (
    <div className="flex flex-col gap-1">
      <p className="m-0">
        {r.feast && <strong>{r.feast}: </strong>}
        {r.as_written}
        {r.gregorian && <span> (in today&apos;s calendar, {r.gregorian})</span>}
      </p>
      <Notes notes={r.notes} />
    </div>
  );
}

interface PlacePeriod {
  from: number;
  to: number | null;
  state: string;
  unit: string;
  called: string;
  languages: string;
}

interface PlaceResult {
  found: boolean;
  summary: string;
  region?: string;
  today?: string;
  basis?: string;
  note?: string;
  search_today?: string;
  then: PlacePeriod[];
  timeline: PlacePeriod[];
}

export function DatesAndNames() {
  const [date, setDate] = useState({ text: "", place: "" });
  const [dates, setDates] = useState<DateResult | null>(null);
  const [age, setAge] = useState({ age: "", year: "", record: "" });
  const [born, setBorn] = useState<BornResult | null>(null);
  const [where, setWhere] = useState({ place: "", year: "" });
  const [placeThen, setPlaceThen] = useState<PlaceResult | null>(null);
  const [name, setName] = useState("");
  const [names, setNames] = useState<NameResult | null>(null);
  const [error, setError] = useState<Record<string, string>>({});

  const run = (key: string, fn: () => Promise<void>) => async (e: FormEvent) => {
    e.preventDefault();
    setError((x) => ({ ...x, [key]: "" }));
    try {
      await fn();
    } catch (err) {
      setError((x) => ({ ...x, [key]: (err as Error).message }));
    }
  };

  return (
    <section
      aria-labelledby="dates-names"
      className="flex flex-col gap-4 rounded-lg border border-line bg-surface p-4"
    >
      <div>
        <h2 id="dates-names" className="m-0 text-xl font-semibold">
          Old dates, places and names
        </h2>
        <p className="m-0 mt-1 text-sm text-muted">
          Worked out here, from the date, place or name as it&apos;s written. Nothing is sent
          anywhere.
        </p>
      </div>

      <form
        onSubmit={run("date", async () =>
          setDates(await request<DateResult>("GET", `/api/v1/old-dates?${q(date)}`)),
        )}
        className="flex flex-col gap-2"
      >
        <h3 className="m-0 text-base font-semibold">Read a date</h3>
        <div className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]">
          <label className="flex flex-col gap-1 text-sm font-medium">
            The date as written
            <input
              required
              value={date.text}
              placeholder="10 Feb 1723/4, Michaelmas 1730, 5 Geo. III"
              onChange={(e) => setDate({ ...date, text: e.target.value })}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Where (country or county)
            <input
              value={date.place}
              placeholder="Berkshire, England"
              onChange={(e) => setDate({ ...date, place: e.target.value })}
              className={field}
            />
          </label>
          <button type="submit" className={`${go} self-end`}>
            Read it
          </button>
        </div>
        {error.date && (
          <p role="alert" className="m-0 text-warning">
            {error.date}
          </p>
        )}
        {dates && (
          <div aria-label="Date readings" className="flex flex-col gap-2 rounded-lg bg-tint p-3">
            {dates.readings.map((r, i) => (
              <DateReading key={i} r={r} />
            ))}
            {dates.note && <p className="m-0">{dates.note}</p>}
          </div>
        )}
      </form>

      <form
        onSubmit={run("age", async () =>
          setBorn(
            await request<BornResult>(
              "GET",
              `/api/v1/born-from-age?${q(Object.fromEntries(Object.entries(age).filter(([, v]) => v)))}`,
            ),
          ),
        )}
        className="flex flex-col gap-2 border-t border-line pt-3"
      >
        <h3 className="m-0 text-base font-semibold">A birth year from an age</h3>
        <div className="grid gap-2 sm:grid-cols-[8rem_8rem_1fr_auto]">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Age
            <input
              required
              type="number"
              min={0}
              max={120}
              value={age.age}
              onChange={(e) => setAge({ ...age, age: e.target.value })}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            In the year
            <input
              required
              type="number"
              min={1000}
              max={2100}
              value={age.year}
              onChange={(e) => setAge({ ...age, year: e.target.value })}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Record (optional)
            <input
              value={age.record}
              placeholder="1841 census"
              onChange={(e) => setAge({ ...age, record: e.target.value })}
              className={field}
            />
          </label>
          <button type="submit" className={`${go} self-end`}>
            Work it out
          </button>
        </div>
        {error.age && (
          <p role="alert" className="m-0 text-warning">
            {error.age}
          </p>
        )}
        {born && (
          <div aria-label="Birth year" className="flex flex-col gap-1 rounded-lg bg-tint p-3">
            <p className="m-0">
              Born <strong>{born.born}</strong>
            </p>
            <Notes notes={born.notes} />
          </div>
        )}
      </form>

      <form
        onSubmit={run("place", async () =>
          setPlaceThen(await request<PlaceResult>("GET", `/api/v1/place-then?${q(where)}`)),
        )}
        className="flex flex-col gap-2 border-t border-line pt-3"
      >
        <h3 className="m-0 text-base font-semibold">A place as it was</h3>
        <div className="grid gap-2 sm:grid-cols-[1fr_8rem_auto]">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Place name
            <input
              required
              value={where.place}
              placeholder="Lemberg, Galicia or Abingdon, Berkshire"
              onChange={(e) => setWhere({ ...where, place: e.target.value })}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            In which year
            <input
              required
              type="number"
              min={1000}
              max={2100}
              value={where.year}
              onChange={(e) => setWhere({ ...where, year: e.target.value })}
              className={field}
            />
          </label>
          <button type="submit" className={`${go} self-end`}>
            Look it up
          </button>
        </div>
        {error.place && (
          <p role="alert" className="m-0 text-warning">
            {error.place}
          </p>
        )}
        {placeThen && (
          <div aria-label="Place then" className="flex flex-col gap-2 rounded-lg bg-tint p-3">
            <p className="m-0">{placeThen.summary}</p>
            {placeThen.found && (
              <>
                {placeThen.then.map((p) => (
                  <p key={p.from} className="m-0 text-sm">
                    Records were kept in: {p.languages}.
                  </p>
                ))}
                <details>
                  <summary className="min-h-11 cursor-pointer py-2 text-sm font-medium">
                    Every change for {placeThen.region}
                  </summary>
                  <ol className="m-0 flex flex-col gap-1 pl-5 text-sm">
                    {placeThen.timeline.map((p) => (
                      <li key={p.from}>
                        <strong>
                          {p.from}–{p.to ?? "today"}
                        </strong>
                        : {p.state}; {p.unit}
                      </li>
                    ))}
                  </ol>
                  <p className="m-0 mt-1 text-sm text-muted">Based on: {placeThen.basis}</p>
                </details>
                <p className="m-0 text-sm text-muted">
                  {placeThen.note} Search the archives of {placeThen.search_today}.
                </p>
              </>
            )}
          </div>
        )}
      </form>

      <form
        onSubmit={run("name", async () =>
          setNames(await request<NameResult>("GET", `/api/v1/name-variants?${q({ name })}`)),
        )}
        className="flex flex-col gap-2 border-t border-line pt-3"
      >
        <h3 className="m-0 text-base font-semibold">Forms of a name to search</h3>
        <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Name as written
            <input
              required
              value={name}
              placeholder="Gulielmus Smyth, Jno Sample, Polly Brown"
              onChange={(e) => setName(e.target.value)}
              className={field}
            />
          </label>
          <button type="submit" className={`${go} self-end`}>
            Find forms
          </button>
        </div>
        {error.name && (
          <p role="alert" className="m-0 text-warning">
            {error.name}
          </p>
        )}
        {names && (
          <dl
            aria-label="Name forms"
            className="m-0 grid gap-x-4 gap-y-1 rounded-lg bg-tint p-3 sm:grid-cols-[auto_1fr]"
          >
            {names.given?.stands_for.length ? (
              <>
                <dt className="font-medium">First name stands for</dt>
                <dd className="m-0">{names.given.stands_for.join(", ")}</dd>
              </>
            ) : null}
            {names.given && (
              <>
                <dt className="font-medium">Other forms</dt>
                <dd className="m-0">
                  {[
                    ...names.given.latin,
                    ...names.given.pet_names,
                    ...names.given.abbreviations,
                  ].join(", ") || "None we know of"}
                </dd>
              </>
            )}
            <dt className="font-medium">Spellings of {names.surname.name}</dt>
            <dd className="m-0">{names.surname.spellings.join(", ") || "None suggested"}</dd>
            <dt className="font-medium">Soundex</dt>
            <dd className="m-0">{names.surname.soundex}</dd>
            <dt className="font-medium">Daitch–Mokotoff</dt>
            <dd className="m-0">{names.surname.daitch_mokotoff.join(", ")}</dd>
            <dd className="m-0 text-sm text-muted sm:col-span-2">{names.note}</dd>
          </dl>
        )}
      </form>
    </section>
  );
}
