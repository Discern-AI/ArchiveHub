/** The directory (SPEC §3.4): find historians, societies and services near a place,
 * contact them privately, and manage your own listings. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, NavLink, useNavigate, useParams, useSearchParams } from "react-router";
import { connectApi, type Listing, type ListingInput, type Option } from "../../lib/connect";
import {
  Card,
  errorText,
  input,
  Page,
  primary,
  ReportButton,
  secondary,
  textarea,
  when,
} from "./ui";

const NOT_ENDORSED =
  "Listings are written by the people themselves. ArchiveHub doesn't check or endorse them.";

function ListingCard({ x }: { x: Listing }) {
  return (
    <li className="flex flex-col gap-1 rounded-lg border border-line bg-surface p-4">
      <Link to={`/directory/${x.id}`} className="font-semibold">
        {x.name}
      </Link>
      <p className="m-0 text-sm text-muted">
        {x.kind_label} · {x.area_name}
        {x.distance_km !== undefined &&
          (x.covers ? " · Covers this place" : ` · ${x.distance_km} km away`)}
      </p>
      <p className="m-0 text-sm">{x.summary}</p>
      {x.offers.length > 0 && (
        <p className="m-0 text-sm text-muted">{x.offers.map((o) => o.label).join(" · ")}</p>
      )}
    </li>
  );
}

/** The Directory's three parts: finding people, your own listings, and enquiries. */
function DirectoryTabs() {
  const unread = useQuery({ queryKey: ["enquiries"], queryFn: connectApi.enquiries });
  const n = unread.data?.filter((e) => e.unread).length ?? 0;
  const tab = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-11 items-center rounded-lg px-3 font-medium no-underline ${
      isActive ? "bg-tint-strong text-ink" : "text-accent hover:bg-tint"
    }`;
  return (
    <nav aria-label="Directory" className="flex flex-wrap gap-1 border-b border-line pb-2">
      <NavLink to="/directory" end className={tab}>
        Find people and services
      </NavLink>
      <NavLink to="/directory/mine" className={tab}>
        Your listings
      </NavLink>
      <NavLink to="/directory/enquiries" end className={tab}>
        Enquiries{n > 0 && ` (${n} new)`}
      </NavLink>
    </nav>
  );
}

export function DirectoryPage() {
  const [params, setParams] = useSearchParams();
  const current = {
    q: params.get("q") ?? "",
    place: params.get("place") ?? "",
    kind: params.get("kind") ?? "",
    offer: params.get("offer") ?? "",
  };
  const [form, setForm] = useState(current);
  const result = useQuery({
    queryKey: ["directory", current],
    queryFn: () => connectApi.directory(current),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    setParams(Object.fromEntries(Object.entries(form).filter(([, v]) => v.trim())));
  }

  const kinds = result.data?.kinds ?? [];
  const offers = result.data?.offers ?? [];
  return (
    <Page
      title="Directory"
      intro="Local historians, genealogists, societies, speakers and services. Contact them through ArchiveHub; your email address stays private."
    >
      <DirectoryTabs />
      <form role="search" onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-sm font-medium">
          Topic or name
          <input
            className={input}
            value={form.q}
            placeholder="Pubs, brick walls, the canal"
            onChange={(e) => setForm({ ...form, q: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Near a place
          <input
            className={input}
            value={form.place}
            placeholder="A town or village"
            onChange={(e) => setForm({ ...form, place: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Kind
          <select
            className={input}
            value={form.kind}
            onChange={(e) => setForm({ ...form, kind: e.target.value })}
          >
            <option value="">Any</option>
            {kinds.map((k) => (
              <option key={k.key} value={k.key}>
                {k.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Offers
          <select
            className={input}
            value={form.offer}
            onChange={(e) => setForm({ ...form, offer: e.target.value })}
          >
            <option value="">Anything</option>
            {offers.map((o) => (
              <option key={o.key} value={o.key}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <div>
          <button type="submit" className={primary}>
            Search the directory
          </button>
        </div>
      </form>
      {result.isPending && <p className="m-0 text-muted">Loading…</p>}
      {result.isError && <p className="m-0 text-warning">{errorText(result.error)}</p>}
      {result.data && (
        <>
          {result.data.place_note && <p className="m-0 text-warning">{result.data.place_note}</p>}
          {result.data.listings.length === 0 ? (
            <p className="m-0 text-muted">Nobody matches yet.</p>
          ) : (
            <ul aria-label="Listings" className="m-0 flex list-none flex-col gap-3 p-0">
              {result.data.listings.map((x) => (
                <ListingCard key={x.id} x={x} />
              ))}
            </ul>
          )}
          <p className="m-0 text-sm text-muted">
            {result.data.searched} {NOT_ENDORSED}
          </p>
        </>
      )}
    </Page>
  );
}

function EnquiryForm({ listing }: { listing: Listing }) {
  const navigate = useNavigate();
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const send = useMutation({
    mutationFn: () => connectApi.sendEnquiry(listing.id, subject, body),
    onSuccess: (e) => navigate(`/directory/enquiries/${e.id}`),
  });
  return (
    <Card label="Send an enquiry">
      <h2 className="m-0 text-lg font-semibold">Send an enquiry</h2>
      <p className="m-0 text-sm text-muted">
        {listing.owner_name} gets an email saying there's a message, with a link. Your email address
        isn't shared.
      </p>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          send.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Subject
          <input
            className={input}
            value={subject}
            maxLength={200}
            onChange={(e) => setSubject(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Message
          <textarea
            className={textarea}
            value={body}
            maxLength={5000}
            onChange={(e) => setBody(e.target.value)}
          />
        </label>
        {send.isError && <p className="m-0 text-warning">{errorText(send.error)}</p>}
        <div>
          <button
            type="submit"
            className={primary}
            disabled={!subject.trim() || !body.trim() || send.isPending}
          >
            Send enquiry
          </button>
        </div>
      </form>
    </Card>
  );
}

function TipButton({ listing }: { listing: Listing }) {
  const tip = useMutation({ mutationFn: () => connectApi.tip(listing.id) });
  if (!listing.tips_available)
    return (
      <p className="m-0 text-sm text-muted">
        Tips aren't switched on yet: ArchiveHub hasn't set up a payment provider. You can still send
        a message to say thank you.
      </p>
    );
  return (
    <div>
      <button type="button" className={secondary} onClick={() => tip.mutate()}>
        Send a tip
      </button>
      {tip.isError && <p className="m-0 text-warning">{errorText(tip.error)}</p>}
    </div>
  );
}

export function ListingPage() {
  const { listingId = "" } = useParams();
  const listing = useQuery({
    queryKey: ["listing", listingId],
    queryFn: () => connectApi.listing(listingId),
  });
  if (listing.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (listing.isError) return <p className="p-8 text-warning">{errorText(listing.error)}</p>;
  const x = listing.data;
  return (
    <Page title={x.name} intro={`${x.kind_label} · ${x.area_name}`}>
      <Link to="/directory" className="text-sm">
        ← Directory
      </Link>
      {x.status !== "live" && (
        <p className="m-0 text-warning">
          {x.status === "hidden" ? x.hidden_reason : "This is a draft: only you can see it."}
        </p>
      )}
      <Card label="About">
        <p className="m-0 whitespace-pre-wrap">{x.summary}</p>
        <dl className="m-0 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[max-content_1fr]">
          {x.topics.length > 0 && (
            <>
              <dt className="font-semibold">Topics</dt>
              <dd className="m-0">{x.topics.join(", ")}</dd>
            </>
          )}
          {x.period && (
            <>
              <dt className="font-semibold">Period</dt>
              <dd className="m-0">{x.period}</dd>
            </>
          )}
          <dt className="font-semibold">Offers</dt>
          <dd className="m-0">{x.offers.map((o) => o.label).join(", ")}</dd>
          {x.fees && (
            <>
              <dt className="font-semibold">Fees</dt>
              <dd className="m-0">{x.fees}</dd>
            </>
          )}
          {x.availability && (
            <>
              <dt className="font-semibold">Availability</dt>
              <dd className="m-0">{x.availability}</dd>
            </>
          )}
          <dt className="font-semibold">Area</dt>
          <dd className="m-0">
            {x.area_name}, about {x.radius_km} km around{" "}
            <Link to={`/map?lat=${x.latitude}&lng=${x.longitude}`}>(map)</Link>
          </dd>
          <dt className="font-semibold">Listed by</dt>
          <dd className="m-0">
            {x.owner_name}
            {x.homepage && (
              <>
                {" · "}
                <a href={x.homepage}>Homepage</a>
              </>
            )}
          </dd>
        </dl>
        <p className="m-0 text-sm text-muted">{NOT_ENDORSED}</p>
      </Card>
      {x.mine ? (
        <Link to="/directory/mine">Edit your listing</Link>
      ) : (
        <>
          {x.status === "live" &&
            (x.accepts_enquiries ? (
              <EnquiryForm listing={x} />
            ) : (
              <p className="m-0 text-muted">This listing isn't taking enquiries at the moment.</p>
            ))}
          <TipButton listing={x} />
          <ReportButton kind="listing" id={x.id} />
        </>
      )}
    </Page>
  );
}

// --- Your listings -----------------------------------------------------------

const BLANK: ListingInput = {
  kind: "historian",
  name: "",
  summary: "",
  topics: [],
  period: "",
  offers: ["enquiries"],
  fees: "",
  availability: "",
  area_name: "",
  latitude: 0,
  longitude: 0,
  radius_km: 15,
  accepts_enquiries: true,
};

function toInput(x: Listing): ListingInput {
  return {
    kind: x.kind,
    name: x.name,
    summary: x.summary,
    topics: x.topics,
    period: x.period,
    offers: x.offers.map((o) => o.key),
    fees: x.fees,
    availability: x.availability,
    area_name: x.area_name,
    latitude: x.latitude,
    longitude: x.longitude,
    radius_km: x.radius_km,
    accepts_enquiries: x.accepts_enquiries,
  };
}

function ListingEditor({
  listing,
  kinds,
  offers,
  onDone,
}: {
  listing: Listing | null;
  kinds: Option[];
  offers: Option[];
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [f, setF] = useState<ListingInput>(listing ? toInput(listing) : BLANK);
  const [topics, setTopics] = useState(f.topics.join(", "));
  const set = (patch: Partial<ListingInput>) => setF({ ...f, ...patch });
  const locate = useMutation({
    mutationFn: () => connectApi.locate(f.area_name),
    onSuccess: (p) => set({ latitude: p.latitude, longitude: p.longitude }),
  });
  const save = useMutation({
    mutationFn: () => {
      const data = {
        ...f,
        topics: topics
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      };
      return listing ? connectApi.updateListing(listing.id, data) : connectApi.createListing(data);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["my-listings"] });
      onDone();
    },
  });
  const located = f.latitude !== 0 || f.longitude !== 0;
  return (
    <Card label={listing ? "Edit listing" : "New listing"}>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Name
            <input
              className={input}
              value={f.name}
              maxLength={150}
              onChange={(e) => set({ name: e.target.value })}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Kind
            <select
              className={input}
              value={f.kind}
              onChange={(e) => set({ kind: e.target.value })}
            >
              {kinds.map((k) => (
                <option key={k.key} value={k.key}>
                  {k.label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label className="flex flex-col gap-1 text-sm font-medium">
          Summary
          <textarea
            className={textarea}
            value={f.summary}
            maxLength={2000}
            onChange={(e) => set({ summary: e.target.value })}
          />
          <span className="font-normal text-muted">
            What you know about and how you can help. Leave out email addresses and phone numbers:
            people contact you through ArchiveHub.
          </span>
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Topics (separated by commas)
            <input className={input} value={topics} onChange={(e) => setTopics(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Period
            <input
              className={input}
              value={f.period}
              placeholder="1750–1950"
              onChange={(e) => set({ period: e.target.value })}
            />
          </label>
        </div>
        <fieldset className="m-0 flex flex-wrap gap-x-4 gap-y-2 border-0 p-0">
          <legend className="mb-1 text-sm font-medium">What you offer</legend>
          {offers.map((o) => (
            <label key={o.key} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-5"
                checked={f.offers.includes(o.key)}
                onChange={(e) =>
                  set({
                    offers: e.target.checked
                      ? [...f.offers, o.key]
                      : f.offers.filter((k) => k !== o.key),
                  })
                }
              />
              {o.label}
            </label>
          ))}
        </fieldset>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm font-medium">
            Fees (optional)
            <input
              className={input}
              value={f.fees}
              onChange={(e) => set({ fees: e.target.value })}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Availability (optional)
            <input
              className={input}
              value={f.availability}
              onChange={(e) => set({ availability: e.target.value })}
            />
          </label>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-1 flex-col gap-1 text-sm font-medium">
            Area you cover
            <input
              className={input}
              value={f.area_name}
              placeholder="Newbury and Thatcham"
              onChange={(e) => set({ area_name: e.target.value })}
            />
          </label>
          <button
            type="button"
            className={secondary}
            disabled={!f.area_name.trim() || locate.isPending}
            onClick={() => locate.mutate()}
          >
            Find on the map
          </button>
          <label className="flex w-28 flex-col gap-1 text-sm font-medium">
            Radius (km)
            <input
              type="number"
              min={1}
              max={500}
              className={input}
              value={f.radius_km}
              onChange={(e) => set({ radius_km: Number(e.target.value) })}
            />
          </label>
        </div>
        <p className="m-0 text-sm text-muted">
          {located
            ? `Centre: ${f.latitude.toFixed(4)}, ${f.longitude.toFixed(4)}`
            : "Not placed on the map yet."}
          {locate.isError && <span className="text-warning"> {errorText(locate.error)}</span>}
        </p>
        <details className="text-sm">
          <summary className="cursor-pointer">Enter the centre yourself</summary>
          <div className="mt-2 flex gap-3">
            <label className="flex flex-col gap-1">
              Latitude
              <input
                type="number"
                step="any"
                className={input}
                value={f.latitude}
                onChange={(e) => set({ latitude: Number(e.target.value) })}
              />
            </label>
            <label className="flex flex-col gap-1">
              Longitude
              <input
                type="number"
                step="any"
                className={input}
                value={f.longitude}
                onChange={(e) => set({ longitude: Number(e.target.value) })}
              />
            </label>
          </div>
        </details>
        <label className="flex items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            className="size-5"
            checked={f.accepts_enquiries}
            onChange={(e) => set({ accepts_enquiries: e.target.checked })}
          />
          Take enquiries
        </label>
        {save.isError && <p className="m-0 text-warning">{errorText(save.error)}</p>}
        <div className="flex gap-2">
          <button type="submit" className={primary} disabled={save.isPending}>
            Save
          </button>
          <button type="button" className={secondary} onClick={onDone}>
            Cancel
          </button>
        </div>
      </form>
    </Card>
  );
}

function MyListing({ x, onEdit }: { x: Listing; onEdit: () => void }) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["my-listings"] });
  const publish = useMutation({
    mutationFn: () => connectApi.publishListing(x.id),
    onSuccess: refresh,
  });
  const unpublish = useMutation({
    mutationFn: () => connectApi.unpublishListing(x.id),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: () => connectApi.deleteListing(x.id),
    onSuccess: refresh,
  });
  const status = { draft: "Draft", live: "In the directory", hidden: "Hidden by a moderator" }[
    x.status
  ];
  const error = publish.error ?? unpublish.error ?? remove.error;
  return (
    <li className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4">
      <p className="m-0">
        <Link to={`/directory/${x.id}`} className="font-semibold">
          {x.name || "Untitled listing"}
        </Link>{" "}
        <span className="text-sm text-muted">· {status}</span>
      </p>
      {x.problems && x.problems.length > 0 && (
        <ul aria-label="To fix before listing" className="m-0 pl-5 text-sm text-warning">
          {x.problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
      {error && <p className="m-0 text-warning">{errorText(error)}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className={secondary} onClick={onEdit}>
          Edit
        </button>
        {x.status === "live" ? (
          <button type="button" className={secondary} onClick={() => unpublish.mutate()}>
            Take out of the directory
          </button>
        ) : (
          <button
            type="button"
            className={primary}
            disabled={!!x.problems?.length}
            onClick={() => publish.mutate()}
          >
            List in the directory
          </button>
        )}
        <button
          type="button"
          className={secondary}
          onClick={() => {
            if (window.confirm(`Delete “${x.name}”? Its enquiries are deleted too.`))
              remove.mutate();
          }}
        >
          Delete
        </button>
      </div>
    </li>
  );
}

export function MyListingsPage() {
  const mine = useQuery({ queryKey: ["my-listings"], queryFn: connectApi.myListings });
  const options = useQuery({
    queryKey: ["directory", {}],
    queryFn: () => connectApi.directory({}),
  });
  const [editing, setEditing] = useState<Listing | "new" | null>(null);
  const kinds = options.data?.kinds ?? [];
  const offers = options.data?.offers ?? [];
  return (
    <Page
      title="Your listings"
      intro="Offer help, talks, walks or research. Listings start as drafts; they're checked before they go in the directory."
    >
      <DirectoryTabs />
      {mine.isError && <p className="m-0 text-warning">{errorText(mine.error)}</p>}
      {editing ? (
        <ListingEditor
          key={editing === "new" ? "new" : editing.id}
          listing={editing === "new" ? null : editing}
          kinds={kinds}
          offers={offers}
          onDone={() => setEditing(null)}
        />
      ) : (
        <div>
          <button type="button" className={primary} onClick={() => setEditing("new")}>
            New listing
          </button>
        </div>
      )}
      {mine.data && mine.data.length === 0 && !editing && (
        <p className="m-0 text-muted">You haven't made a listing yet.</p>
      )}
      <ul className="m-0 flex list-none flex-col gap-3 p-0">
        {mine.data?.map((x) => (
          <MyListing key={x.id} x={x} onEdit={() => setEditing(x)} />
        ))}
      </ul>
    </Page>
  );
}

// --- Enquiries ---------------------------------------------------------------

export function EnquiriesPage() {
  const list = useQuery({ queryKey: ["enquiries"], queryFn: connectApi.enquiries });
  return (
    <Page
      title="Enquiries"
      intro="Private conversations about directory listings. Only the two of you can read them."
    >
      <DirectoryTabs />
      {list.isPending && <p className="m-0 text-muted">Loading…</p>}
      {list.isError && <p className="m-0 text-warning">{errorText(list.error)}</p>}
      {list.data?.length === 0 && (
        <p className="m-0 text-muted">
          No enquiries yet. <Link to="/directory">Browse the directory</Link>.
        </p>
      )}
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {list.data?.map((e) => (
          <li key={e.id} className="rounded-lg border border-line bg-surface p-3">
            <Link
              to={`/directory/enquiries/${e.id}`}
              className={e.unread ? "font-bold" : "font-medium"}
            >
              {e.subject}
            </Link>
            {e.unread && <span className="ml-2 text-sm text-accent">New</span>}
            <p className="m-0 text-sm text-muted">
              {e.role === "received" ? `From ${e.with}` : `To ${e.with}`} · {e.listing.name} ·{" "}
              {when(e.last_message_at)}
              {e.status === "closed" && " · Closed"}
            </p>
          </li>
        ))}
      </ul>
    </Page>
  );
}

export function EnquiryPage() {
  const { enquiryId = "" } = useParams();
  const qc = useQueryClient();
  const e = useQuery({
    queryKey: ["enquiry", enquiryId],
    queryFn: () => connectApi.enquiry(enquiryId),
  });
  const [body, setBody] = useState("");
  const done = (data: unknown) => {
    qc.setQueryData(["enquiry", enquiryId], data);
    qc.invalidateQueries({ queryKey: ["enquiries"] });
  };
  const reply = useMutation({
    mutationFn: () => connectApi.replyEnquiry(enquiryId, body),
    onSuccess: (d) => {
      setBody("");
      done(d);
    },
  });
  const close = useMutation({
    mutationFn: () => connectApi.closeEnquiry(enquiryId),
    onSuccess: done,
  });
  const block = useMutation({
    mutationFn: () => connectApi.block(e.data?.with_id ?? ""),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["enquiry", enquiryId] }),
  });
  if (e.isPending) return <p className="p-8 text-muted">Loading…</p>;
  if (e.isError) return <p className="p-8 text-warning">{errorText(e.error)}</p>;
  const d = e.data;
  const open = d.status === "open" && !d.blocked;
  return (
    <Page title={d.subject} intro={`With ${d.with}, about ${d.listing.name}`}>
      <Link to="/directory/enquiries" className="text-sm">
        ← Enquiries
      </Link>
      <ol className="m-0 flex list-none flex-col gap-3 p-0">
        {d.messages.map((m) => (
          <li
            key={m.id}
            className={`flex flex-col gap-1 rounded-lg border p-3 ${
              m.mine ? "border-line bg-tint" : "border-line bg-surface"
            }`}
          >
            <p className="m-0 text-sm text-muted">
              <span className="font-semibold text-ink">{m.mine ? "You" : m.author}</span> ·{" "}
              {when(m.created_at)}
            </p>
            {m.hidden ? (
              <p className="m-0 text-muted italic">Hidden by a moderator.</p>
            ) : (
              <p className="m-0 whitespace-pre-wrap">{m.body}</p>
            )}
            {!m.mine && !m.hidden && <ReportButton kind="message" id={m.id} />}
          </li>
        ))}
      </ol>
      {d.blocked && <p className="m-0 text-muted">One of you has blocked the other.</p>}
      {d.status === "closed" && <p className="m-0 text-muted">This conversation is closed.</p>}
      {open && (
        <form
          aria-label="Reply"
          className="flex flex-col gap-2"
          onSubmit={(ev) => {
            ev.preventDefault();
            reply.mutate();
          }}
        >
          <label className="flex flex-col gap-1 text-sm font-medium">
            Your reply
            <textarea
              className={textarea}
              value={body}
              maxLength={5000}
              onChange={(ev) => setBody(ev.target.value)}
            />
          </label>
          {reply.isError && <p className="m-0 text-warning">{errorText(reply.error)}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="submit" className={primary} disabled={!body.trim() || reply.isPending}>
              Send
            </button>
            <button type="button" className={secondary} onClick={() => close.mutate()}>
              Close the conversation
            </button>
            <button
              type="button"
              className={secondary}
              onClick={() => {
                if (
                  window.confirm(
                    `Block ${d.with}? Neither of you will be able to message the other.`,
                  )
                )
                  block.mutate();
              }}
            >
              Block {d.with}
            </button>
          </div>
        </form>
      )}
    </Page>
  );
}
