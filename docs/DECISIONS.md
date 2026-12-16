# Architecture and product decisions

Each decision records what was chosen, what was considered and why. Read this and `SPEC.md` before changing the architecture. To change a decision, add a new entry that supersedes the old one rather than editing history.

"Spec" = *ArchiveHub Product and Build Specification*. "Blueprint" = *ArchiveHub Master Blueprint* v1.0. Both are in `docs/sources/`.

---

## ADR-001 — One shared platform, four user workflows
**Status:** Accepted · 2026-11-05
Record, Research, Home and Connect are activities on one account, one database and one assistant — not account types or separate codebases. Both inputs agree.

## ADR-002 — Frontend: React + TypeScript + Vite
**Status:** Accepted · 2026-11-05
**Considered:** Spec — Django templates + HTMX + Alpine, with small React islands. Blueprint — React + TS with Vite or Next.js.
**Decision:** React 18 + TypeScript + Vite, Tailwind CSS, TanStack Query. Public homepages are the exception (ADR-003).
**Why:** The prototype is already React/Vite. Mint is React + TS + Vite, so components may carry over. The interface (streaming chat, resizable panels, Explorer, live-interview animation) is too stateful for HTMX. The Spec justified Django/HTMX as "reusing the Mint stack", but Mint does not use Django (checked 2026-11-05). Next.js is unnecessary when Django serves public pages.

## ADR-003 — Backend: Django 5 (Python 3.12+) with Django Ninja
**Status:** Accepted · 2026-11-05
**Considered:** Spec — Django 5. Blueprint — FastAPI or NestJS. Also: reusing Mint's Express/Prisma API.
**Decision:** Django 5 with Django Ninja for the JSON API; Django templates only for public, SEO-relevant pages (homepages, posts) in WP7.
**Why:** The heavy lifting (Whisper, OCR, Docling, GEDCOM, Kraken) is Python. Django brings auth, migrations and an admin site that suits curating the source directory. Django Ninja gives typed, OpenAPI-documented endpoints close to the FastAPI style the Blueprint wanted.

## ADR-004 — Data: PostgreSQL 16 + PostGIS + pgvector
**Status:** Accepted · 2026-11-05
Spec named Postgres + pgvector; Blueprint added PostGIS. Both kept: one canonical store for relational truth, spatial queries (time map, coverage areas) and vector search. Postgres full-text first; OpenSearch only on measured need. Relational graph first; Apache AGE only if queries demand it.

## ADR-005 — Source records and assertions are kept separate
**Status:** Accepted · 2026-11-05
A record is evidence; a claim is an `Assertion` linked to evidence. Conflicting assertions coexist until a person decides, per project. An AI summary is never a source.

## ADR-006 — Federate before copying
**Status:** Accepted · 2026-11-05
Four access types (hosted, live API, metadata, external-only) with per-source storage policies. Nothing is stored beyond what a source's terms allow. No scraping against terms, no routing around paywalls.

## ADR-007 — First connectors and order
**Status:** Accepted · 2026-11-05
**Considered:** Spec — GB1900 hosted, then National Archives Discovery, then Wikidata. Blueprint — Europeana first, then TNA, then Wikidata.
**Decision:** GB1900 (hosted) → Wikidata → TNA Discovery (when access is approved; live search only, no caching, per its API terms) → Europeana (once key type and terms are confirmed).
**Why:** GB1900 is directly useful for Newbury and its Raw Dump is CC0, so it can be hosted outright. Europeana's coverage of a Berkshire street is thin, so it adds less to the pilot. All four remain in scope for WP3.

## ADR-008 — First slice and build order
**Status:** Accepted · 2026-11-05
**Considered:** Spec — WP1 foundation with streaming chat, WP2 the Pigeons research demo. Blueprint — prototype audit, foundation, Explorer over synthetic data, with the AI assistant at stage 5.
**Decision:** The Spec's WP1–WP8 order, absorbing the Blueprint's useful pieces: the prototype audit becomes part of WP1's interface shell; the connector contract test harness, data status labels and acceptance tests join WP2–WP3.
**Why:** The Pigeons demo proves what is distinctive (evidence, conflict, honesty about gaps). An Explorer over fake data doesn't.

## ADR-009 — Contributor payments: merged, phased model
**Status:** Accepted · 2026-11-05
**Considered:** Spec — fixed revenue pool; no automatic per-source donations at launch; if tested later, opt-in with a monthly cap. Blueprint — contracted royalty + opt-in 1p/5p/10p micro-donations with hard monthly caps + Community Heritage Fund.
**Decision:** Both, phased: (1) tips, support buttons and a "collections used" panel at launch, with usage logging from day one; (2) fixed revenue-share pool for 5–10 pilot partners, split by qualifying use; (3) opt-in capped per-source micro-support plus a Community Heritage Fund and open-source sponsorship. Full rules in SPEC §10.
**Why:** They don't really conflict — the Spec only objects to *automatic* per-source giving at *launch*, and the Blueprint's version is opt-in and capped. Phasing gives both. Where wording differed: "tip/support", not "donation", unless charity rules are met; micro-support is a separate billing line, never silently taken from credits.

## ADR-010 — Genealogy engine
**Status:** Accepted · 2026-11-05
**Considered:** Blueprint — evaluate Gramps Web API (AGPL-3.0) as the backend. Spec — Gramps family as reference only; permissive tree components.
**Decision:** Our own genealogy tables in `genealogy/` with GEDCOM 7 (and 5.5.1 where possible) import/export; Topola or family-chart for display; Gramps, webtrees and GeneWeb as design references only.
**Why:** AGPL obligations would reach into a commercial hosted service, and an API boundary doesn't automatically remove them. GEDCOM keeps users portable regardless.

## ADR-011 — Auth: Django auth + django-allauth
**Status:** Accepted · 2026-11-05
Blueprint wanted managed OIDC or hardened auth; Spec used Django accounts. django-allauth is mature, maintained and OIDC/social-capable, so we get both without writing security code.

## ADR-012 — Object storage: R2 in production, filesystem in dev
**Status:** Accepted · 2026-11-05
The Blueprint suggested MinIO for dev. MinIO's server is AGPL-3.0, so we avoid it. `django-storages` against Cloudflare R2 in production; Django's local file storage in development. Originals are immutable; derivatives stored separately.

## ADR-013 — Streaming
**Status:** Accepted · 2026-11-05
Chat streams over server-sent events (WP1). The live interview needs bidirectional audio, so WP5 adds WebSockets via Django Channels.

## ADR-014 — AI providers behind an adapter
**Status:** Accepted · 2026-11-05
Anthropic API for chat, reasoning and drafting; a lower-cost model (Mistral or similar) for bulk extraction and embeddings — all behind one provider interface so models are configuration, metered and testable.

## ADR-015 — No default public disclosure of living people; no facial recognition
**Status:** Accepted · 2026-11-05
Both inputs agree. Living people are hidden by default and flagged before publishing. No face matching across archives; identity links are user-confirmed and reversible.

## ADR-016 — Forums arrive with moderation, in WP8
**Status:** Accepted · 2026-11-05
Spec lists forums in Connect's first version; Blueprint defers them. They ship in WP8, only alongside reporting, moderation and block lists, and the moderation owner is named first (open decision).

## ADR-018 — Third-party facts are stored as our own claims with links, after checking
**Status:** Accepted · 2026-11-05 · decided by the owner
For sites whose reuse terms aren't confirmed (Pub Wiki, Closed Pubs, local blogs), ArchiveHub stores only short factual claims written in our own words, each linked to the page it came from. No copied text, page layouts or photos. Every claim is checked against the live page before it is stored, with the date checked recorded. Anything that can't be checked (e.g. a page that blocks access) is not stored. Pub Wiki's pages say "All rights reserved", so this stays reference-only until permission is agreed; invite the site owners as contributors (DATA_SOURCES.md).

## ADR-019 — Places use latitude/longitude until the time map
**Status:** Accepted · 2026-11-05
PostGIS geometry needs GeoDjango and GDAL, which add setup cost before anything uses spatial queries. Until WP6, `Place` stores latitude, longitude and a geocode precision; WP6 migrates these to PostGIS geometry (ADR-004 still stands).

## ADR-020 — Citations and "What I checked" are built by the server
**Status:** Accepted · 2026-11-05
The assistant cites records with numbers that the server assigns when a tool returns them. The sources list and the "What I checked" block are built from the actual tool calls and results, not from the model's text. A number the model writes that no tool returned is never shown as a source, so the model cannot invent a link.

## ADR-021 — GB1900: the CC0 raw dump, under our own name
**Status:** Accepted · 2026-11-05
**Considered:** the Complete/Abridged GB1900 Gazetteer (CC BY-SA) or the Raw Dump (CC0).
**Decision:** Host the Raw Dump. Our dataset is called "Old map names (OS six-inch, c.1900)" and cites "GB1900 final raw gazetteer data dump, made available by the GB1900 Project".
**Why:** CC BY-SA's share-alike could reach data we combine with it (SPEC §11). The raw dump is CC0; its only condition is that derived works must not use "GB1900" in their name. We keep each pin's most agreed reading plus variants and coordinates, never contributor IDs. Import is limited to Newbury and West Berkshire by default (15,188 labels); `--all` loads Great Britain.

## ADR-022 — Live connectors verify TLS with the OS trust store
**Status:** Accepted · 2026-11-05
Python's OpenSSL built an expired certificate chain from the Windows store for wikidata.org, while Windows' own verifier accepted it. Connectors use `truststore` (MIT), which verifies with the operating system's chain building. Verification is never disabled; a test asserts it.

## ADR-023 — Explorer pages by server cursor; virtualised table later
**Status:** Accepted · 2026-11-05
The Explorer pages 25 records at a time with server-side keyset cursors (stable across millions of rows). A virtualised infinite-scroll table (TanStack Virtual) is deferred until a dataset needs continuous scrolling; the cursor API already supports it.

## ADR-024 — Jobs: thread locally, inline in tests, RQ in production
**Status:** Accepted · 2026-11-05
Processing runs through one `enqueue` function with three backends: `thread` (local development without Redis), `sync` (tests, deterministic) and `rq` (production on Redis/Valkey). Jobs that use credits are created as "waiting for your go-ahead" with an estimate and only run after explicit confirmation.

## ADR-025 — Our own GEDCOM reader; unknown counts as living
**Status:** Accepted · 2026-11-05
A small parser in `genealogy/gedcom.py` (GEDCOM 5.5.1/7 line format) avoids GPL libraries (ADR-010). Every imported fact becomes a claim whose evidence is the file and the GEDCOM record; corrections are new claims beside it. A person with no recorded death or burial who may have been born within the last 110 years (or has no birth date) is treated as living, so private, and never shown to the assistant.

## ADR-026 — Say plainly what isn't installed
**Status:** Accepted · 2026-11-05
No malware scanner, OCR engine or PDF rasteriser is installed yet. Uploads record "No malware scanner is configured on this server yet"; OCR fails with "isn't installed" and charges nothing. Files stay private and are only served back as downloads (`nosniff`, sandboxed CSP), never rendered inline. A scanner (e.g. ClamAV) must be in place before any public launch.

## ADR-027 — Credits are estimated and recorded, not yet charged
**Status:** Accepted · 2026-11-05
Jobs record their estimate and the credits used. The credit balance and ledger come in WP8; until then nothing is deducted. The confirmation step is already in place so the behaviour won't change for users when charging starts.

## ADR-017 — Prototype kept as reference only
**Status:** Accepted · 2026-11-05
The prototype lives untouched in `prototype-reference/`. It's the visual reference; its scripted replies and sample data are not architecture. The real app is built in `apps/web` and replaces simulated flows one at a time.

## ADR-028 — Speech on our own server first, behind an adapter
**Status:** Provisional · 2026-11-05 (to be confirmed by the speech spike with real recordings)
Interview audio is transcribed by faster-whisper (MIT) on our own server, behind a provider adapter (`interviews/speech.py`) so a hosted speech API can be added if the spike favours it. Reasons: family recordings never leave our server, there is no per-minute charge, and no extra processor needs adding to the privacy notice. Finished lines use `small.en`; provisional live words use the faster `base.en` so they keep up with the speaker. On a laptop CPU, live words trail speech by about 1–2 s and finished lines arrive about 4–5 s after a pause; a GPU server or a hosted API would cut that. `python manage.py speech_spike` measures accuracy (WER), line delay and cost on consented recordings, including British accents and older speakers. The decision is confirmed or reversed on those results, not on synthetic speech.

## ADR-029 — Live interviews: raw audio over a WebSocket, lines found by pauses
**Status:** Accepted · 2026-11-05
The browser captures the microphone with an AudioWorklet and sends 16 kHz mono 16-bit PCM over a Django Channels WebSocket (`/ws/interviews/<id>`), authenticated by the session cookie and limited to our own origins. The server keeps every byte in a WAV file (the original, with a SHA-256), finds the end of each line with an energy-based pause detector, and transcribes each finished line. Nothing is recorded or sent while paused. If the connection drops, the recording so far is kept and can still be sent. People, places, dates and follow-up questions are picked up in the background with Claude and shown only in the side panel; they are interpretation, stored separately and linked to transcript lines, and they never interrupt the speaker. If they fail (for example, no API credit), the transcript carries on. "End and send" writes the transcript into the chat (as marked data for the assistant) and a response whose line citations are resolved by the server (ADR-020). A failed response is not saved, so it never enters the chat history, and can be retried. Consent is recorded per interview: who confirmed it, when, and the exact notice shown.

## ADR-030 — Locations stay as latitude/longitude; PostGIS waits for shapes
**Status:** Accepted · 2026-11-06 · decided by the owner · supersedes ADR-019's plan to migrate in WP6
**Considered:** GeoDjango with PostGIS geometry now (as ADR-019 planned), or keep latitude/longitude columns.
**Decision:** Places and map items keep latitude/longitude with a precision and a source for every location (`Place.geocode_source`). The time map asks for an area with indexed bounding-box queries, which work on SQLite and Postgres alike.
**Why:** GeoDjango needs GDAL on every development machine and stops the default SQLite setup from working. The time map only needs points in a rectangle, which plain indexes handle at pilot scale. PostGIS (ADR-004) is still the plan for shapes: coverage areas in Connect (WP8), parish boundaries and historic street lines. Move then, or when point queries are measured to be slow.

## ADR-031 — Time map layers: OpenFreeMap today, NLS historic maps behind a key
**Status:** Accepted · 2026-11-06 · decided by the owner
**Considered:** openstreetmap.org's own tiles (their policy warns commercial users that access can be withdrawn at any time and forbids heavy use), OpenFreeMap, NLS historic maps through MapTiler, and no historic tiles yet.
**Decision:** MapLibre GL JS with OpenFreeMap's vector "liberty" style for today (free, commercial use allowed, no key; OpenStreetMap attribution shown on the map). Historic OS maps from the National Library of Scotland (six-inch 1888–1913, 1920s–1940s, 1:25,000 1937–1961) through MapTiler, switched on only when `MAPTILER_KEY` is set; without it, historic layers are listed as unavailable rather than hidden. NLS attribution and the CC BY 3.0 link are always shown with a historic layer.
**Why:** CC BY 3.0 allows commercial use with attribution, but MapTiler's free plan is non-commercial, so the pilot can use the free plan and a paid plan is needed before launch (owner action). MapTiler keys are visible in the browser by design; restrict the key to our own sites in MapTiler. The c.1900 old map names (ADR-021) appear as labels for c.1888–1913 even without historic tiles. Other historic layers (OpenHistoricalMap, Allmaps alignments of local maps) need their terms checked first.

## ADR-032 — The time map's public and private layers
**Status:** Accepted · 2026-11-06
Public: shared checked records and claims about places, pubs and businesses at a placed location, shared events that name no people, and old map names. Private: a project's map items (memories, photos, documents, interview passages) and project claims, shown only to people who can see that project. Each item is tagged with its layer by the server, and the map draws them differently (round public pins, square private pins marked "Private") and lists them separately. Claims about people are not mapped yet, so living people can't be located through the map (ADR-015). Each item's date says what kind it is: when something happened, when a photo or document was made, the years a record covers, or the map survey's years. Undated items appear only when asked for. A street-level location is labelled as such; we don't place an item more precisely than its source allows.

## ADR-033 — Search: one permission-checked endpoint, word matching first
**Status:** Accepted · 2026-11-06
`GET /search` looks in places, pubs and organisations, checked records, old map names and the source directory (public), and in the person's map items, Archive files (names and text read from them), interview transcripts and family-tree people (private, only from projects and chats they can see). Each group says what was searched; a fixed list says what wasn't (forums and the services directory until WP8, live sources searched one at a time in the Explorer, link-out-only sources). Matching requires every word to appear in one of a group's fields, which works the same on SQLite and Postgres. Postgres full-text ranking and pgvector (ADR-004) come when hosted datasets outgrow this; the response shape won't change. Search never charges credits (SPEC §12, Charges).

## ADR-034 — Live connectors that need keys: built now, switched on per key
**Status:** Accepted · 2026-11-07 · requested by the owner
**Decision:** Connectors for Europeana, The National Archives' Discovery, Geograph, OS Names, DigitalNZ, Trove and DPLA share one base (`connectors/live.py`). Each reads its key from settings. Without it, the source appears in the Explorer under "not available here yet", with what's needed, and every search says it "isn't set up on this server yet" without making a request. FamilySearch is not built: its API is closed to the public and production access needs an approved partner application.
**Rules carried into code:**
- What may be kept follows each source's terms (`storage`). TNA Discovery's terms forbid caching or storing anything it returns, so its results are used for the current answer only: the saved chat history keeps a note instead of the results, and the Research Basket and citations keep only the record's ID and link. TNA asks for at most one request a second, which the connector enforces. Answer text the assistant writes from TNA results is still saved with the chat; confirm this with TNA when access is approved.
- Keys travel in headers where the API allows (Trove, DigitalNZ). Error messages never include request URLs, so keys can't leak into logs or "What I checked".
- Live sources receive the search words. The assistant is told never to send names of living people or private details from users' files, and that a name match is a possible match, not the same person.
- Commercial terms differ: Europeana needs a project key; Trove needs the National Library of Australia's explicit permission; DigitalNZ allows commercial use only with a key and only for selected metadata; Geograph forbids bulk collection through the live API. See `docs/CONNECTORS.md`.
**Tested:** Europeana (with its public demo key), TNA Discovery, DigitalNZ and Geograph were run against the real services on 7 Nov 2026, and the tests replay trimmed real responses. Trove, DPLA and OS Names follow their documented formats and haven't been run against the live services yet.

## ADR-035 — Historic England, The Gazette and GeoNames connectors
**Status:** Accepted · 2026-11-07 · requested by the owner
**Decision:** Three more live connectors on the ADR-034 base. **National Heritage List for England** (Historic England's open ArcGIS service, OGL, no key): listed buildings with grade, listing date and exact location. A town named in the query (one we can locate from our places or the c.1900 map names) becomes a search area; only letters and digits reach the service's query. **The Gazette** (OGL, no key): searched only up to the end of the year 100 years ago, because recent notices (deceased estates, insolvencies) name living people and their addresses, and the OGL doesn't cover personal data (ADR-015). Its fair use policy (5 requests every 10 seconds) is enforced as one request every 2 seconds, and opening a record builds the link without fetching anything. **GeoNames** (CC BY, commercial use allowed): needs a free account name (`GEONAMES_USERNAME`).
**Not built, and why:** World Historical Gazetteer (default licence CC BY-NC); Library of Congress (its API served our server a bot challenge on 7 Nov 2026); Archaeology Data Service (no general search API, only SPARQL); Transkribus (a paid processing service, not a source). Recorded in `docs/SOURCE_REGISTER.md`.
**Note:** a listing date is not a build date. Anything shown on the time map from the Heritage List must say "listed in", not "built in".

## ADR-036 — Museums and research connectors; the wider context register
**Status:** Accepted · 2026-11-07 · requested by the owner
**Decision:** Three more open connectors: The Metropolitan Museum of Art and the Art Institute of Chicago (CC0 data; images only for public-domain objects; the Art Institute's CC BY descriptions aren't fetched), and OpenAlex (CC0 scholarly metadata; works without a key on a small shared budget, `OPENALEX_API_KEY` for production). They are context, not family evidence, and the assistant is told so.
**Not built, and why:** Open Library (its API is "not intended for high-traffic commercial infrastructure"), UK PlanIt (commercial use not addressed; planning documents are copyright), HM Land Registry Price Paid (address data may only be displayed for property price information services; legal check first), V&A (terms section couldn't be read), Planning Data England (service down when tested), Portable Antiquities Scheme and Open Domesday (no licence stated). All are in `docs/SOURCE_REGISTER.md`, with the key-needing APIs listed in its section 5 and the wider context sources in section 10.
**Rule for wider context:** statistics, modelled weather, museum objects and other people's testimony describe a period. They are never presented as facts about a particular person.

## ADR-037 — Outside sources in Search are opt-in; listed buildings on the time map
**Status:** Accepted · 2026-11-07
**Search:** a checkbox, "Also search outside sources", asks every set-up live source that answers in one request (The Gazette, Historic England, TNA Discovery, OpenAlex, Europeana, Wikidata, Geograph, DigitalNZ, Trove, DPLA), five results each, all at once with a 12-second limit. It's off by default because the search words leave our server; the page says so and asks people to leave out living people's names. Each outside group is labelled "Searched live"; a source that fails or is slow says so, sources not set up are listed under "Not searched", and live results are never saved. The museum connectors aren't included because each result costs a request.
**Time map:** a "Listed buildings" layer (on by default) draws listed buildings from Historic England's live service for areas about the size of a town centre, cached for a day (the list is updated daily, OGL). They show for every year, since a listing date isn't a build date, and both the panel and the record say so. Brown "L" pins keep them apart from records (green circles) and private items (purple squares).

## ADR-038 — Family trees on the time map: suggested places a person checks
**Status:** Accepted · 2026-11-07
Places in a family tree are text. "Find locations" suggests where each one is, from the first source that knows it: our own places, then the c.1900 map names (settlement labels in capitals), then GeoNames when it's set up. Each suggestion keeps its source and precision; if several far-apart places share the name it says so. Only the place name is ever sent out. A project editor marks each one right or wrong, or places it by clicking the map; their decision is never overwritten by a later lookup. Births, baptisms, deaths and burials then appear as private "F" pins for the project, with the place as written and "location suggested, not yet checked" until confirmed. People counted as living (including unknown, ADR-025) never appear on the map, even privately.

## ADR-039 — Protected areas on the map; checked explanations of old terms
**Status:** Accepted · 2026-11-07
**Protected areas:** conservation areas, scheduled monuments, registered parks and gardens and battlefields come live from Historic England's open ArcGIS services (OGL), as outlines coloured by kind with a popup and link, cached for a day. Like listed buildings they show for every year, with the designation year. A layer that fails says so and isn't cached.
**Explanations:** `history/data/glossary.json` holds explanations written in our own words, each checked on 7 Nov 2026 against a named page: old money (University of Nottingham, Manuscripts and Special Collections), Poor Law terms (The National Archives' "Poverty and the Poor Laws" guide) and 36 Ordnance Survey abbreviations (the National Library of Scotland's list, compiled by Dr Richard Oliver). Abbreviations often have several meanings ("P" is pump, post, pillar…), so every meaning is shown with "could be", never one guessed answer; this replaces the single meanings first used in "What else is known here?". The assistant's `explain_term` tool cites them; Search shows them as "Explanations of old terms". New entries need the same check (ADR-018). An explanation describes the period, never a particular person.

## ADR-040 — Tree health check and GEDCOM import report; Gramps stays a reference
**Status:** Accepted · 2026-11-07
**Health check:** "Check this tree" lists things worth a second look, using the facts currently in use (corrections win over imports): impossible or unusual dates, parents under 13 or unusually old (mothers over 55, fathers over 80), births after a parent's death (allowing about a year after a father's), possible duplicates (same name, births within two years), separate branches and people with no dates. Findings are prompts, never errors: nothing is changed, hidden or merged (ADR-005, "never auto-merge people").
**Import report:** every GEDCOM import records what came across and what didn't (source citations, source records, notes, media references and facts such as residences), shown on the file's page. Media in GEDCOM files are usually references, so people are told to upload the files separately. The original file is never changed.
**Considered and declined:** a suggestion to use the Gramps Web API as the genealogy engine. It's AGPL, so it stays a design reference (ADR-010); our importer and the health check cover the first needs, and GEDCOM 7 export plus GedZip media bundles are the next steps.
**Record sources:** the review of where records really come from (archives license non-exclusively to commercial sites) is in SOURCE_REGISTER.md §11, with Free UK Genealogy and the UK Data Service added to the outreach list.

## ADR-041 — "Where to look next": a record-finding guide from checked guidance
**Status:** Accepted · 2026-11-10
For a person who has died, ArchiveHub lists the records that could exist (civil registration, parish registers, each census in their lifetime, the 1939 Register, service records, probate), who holds them, whether they're free, paid or visit-only, and the cost, on the person's page and as the assistant's `where_to_look` tool. Rules come from guidance checked on 10 Nov 2026: civil registration from 1 July 1837 (England and Wales) and 1 January 1855 (Scotland); the GRO's free historical index (births over 100 years old, deaths 1837–1957; image about £3, PDF about £8); census years 1841–1921, free at Kew, 1921 free at Manchester and the National Library of Wales, 1931 destroyed in 1942 and none in 1941; the 1939 Register; probate copies from 1858 at £16 online; Scottish online image cut-offs (100/75/50 years); MOD service record fees since 2 Feb 2026. Routes not yet checked (CWGC, Scottish parish registers and census, wills before 1858) are shown as leads and labelled. It says where a record would be, never that one exists. People who may be living get no suggestions. Royal Berkshire Archives is named for Berkshire places; elsewhere "the county record office".

## ADR-042 — GEDCOM 7.0 export alongside 5.5.1
**Status:** Accepted · 2026-11-10
Trees export as GEDCOM 5.5.1 (default, most widely read) or GEDCOM 7.0 (`?version=7.0`), following FamilySearch's specification as read on 10 Nov 2026: the header gives `GEDC.VERS 7.0` with no `CHAR` (UTF-8 only) or `FORM`; no `CONC` (long text uses `CONT`); a leading `@` in text is doubled; dates must follow GEDCOM 7's grammar (ABT/CAL/EST/BEF/AFT, BET…AND, FROM…TO), and any wording that doesn't (e.g. "summer 1952") is kept unchanged as a `PHRASE` under an empty `DATE`. Corrections are exported as the current values, as before. GedZip (media bundled with the tree) waits until people and archive files are linked as media.

## ADR-043 — ArchiveHub covers everywhere; Newbury is the pilot data, not the boundary
**Status:** Accepted · 2026-11-10 · decided by the owner
The product is for anywhere people's history happened. Newbury and West Berkshire stay the first place with hand-checked records and the first partners, but nothing is limited to them:
- **Old map names** import the whole of Great Britain by default (`--pilot` keeps the small West Berkshire import for development). On Postgres a trigram index keeps "contains" searches quick across the millions of labels.
- **The map** opens where you last were, or on the whole UK the first time, and "Go to a place" finds our places, any name on the c.1900 map in Great Britain, and anywhere in the world through GeoNames when it's set up.
- **Listed buildings** come from all three nations' official lists, each with its own grade or category, link and credit (OGL): Historic England, Historic Environment Scotland and Cadw (via DataMapWales). Northern Ireland isn't connected yet; protected areas are England only for now, and the map says so.
- **The record guide** names the county record office for any county it recognises and links The National Archives' Find an archive; Royal Berkshire Archives is named only for Berkshire places.
- **"What else is known here?"** reads the street from a building's name anywhere; The Gazette is searched only when the town is known (our places or GeoNames), because a street name alone matches everywhere. Old map labels were tried for this and rejected: they can't tell a town from a field name.
- The assistant's instructions and tool descriptions describe this scope, and say plainly that ArchiveHub's own checked records are still mostly from the Newbury pilot.

## ADR-044 — Saved finds can back a fact in the family tree

**Status:** Accepted (2026-11-10)

Something found through a connector (a Gazette notice, a museum record, a catalogue entry) can now be the evidence for a fact, not just a note in the Research Basket.
- Evidence points at the basket item (`AssertionEvidence.basket_item`), alongside the existing record or file options; exactly one of the three is set. Title, link and source name come from the saved find, and follow the basket's storage rules: a source we may only link to stays a link and a label.
- On a person's page each answer lists its evidence, and "Back this with a saved find" adds one from the project's basket, with an optional note of what it says. The assistant's cite_evidence can do the same.
- A saved find that is backing a fact can't be removed from the basket until it's removed from the fact (409 with a plain message), so evidence never silently disappears.
- Attaching evidence doesn't change a fact's status or merge anyone; the person still decides what the project uses.

## ADR-045 — GedZip export: GEDCOM 7 with evidence files, never for living people

**Status:** Accepted (2026-11-10)

"GEDCOM 7 with files" downloads a GedZip (`.gdz`): `gedcom.ged` at the root plus the files used as evidence, under `media/`, each linked from the person with a GEDCOM 7 multimedia record (FILE, FORM media type, TITL).
- Only files backing facts about people who have died are included. Unknown counts as living, as everywhere else, so their files stay out.
- Rejected uploads and imported GEDCOM files are left out: an imported tree is evidence for every claim it made, but copying it into the zip would bring living people back in.
- File names are cleaned to stay inside `media/` and numbered if they clash; a file backing several people is stored once.
- The download is audited like the other GEDCOM exports, with the number of files included.

## ADR-046 — Northern Ireland's listed buildings from the open download

**Status:** Accepted (2026-11-10)

Northern Ireland now appears with England, Scotland and Wales on the time map's listed buildings layer.
- The source is "Listed Buildings Northern Ireland" on Open Data NI (Department for Communities, Historic Environment Division), under the Open Government Licence, published monthly as GeoJSON. DfC also has a public ArcGIS service, but it describes itself as for DfC's own map viewer and states no licence, so we don't call it; we used it only to check our coordinate conversion.
- `import_ni_listed_buildings` keeps the listed grades (A, B+, B1, B2, B) and leaves out "Record Only" and delisted entries, which aren't listed buildings. 9,201 imported from the November 2026 file.
- The file is in Irish Grid (TM75). It's converted with the same Transverse Mercator and Helmert method as the British National Grid, using Irish Grid parameters; checked against DfC's own positions in Belfast and Fermanagh (under 1 m).
- Northern Ireland's list gives the date range a building was built, not a listing date, so these show as "Built 1840 - 1859" and the panel explains the difference. There's no stable public page per building, so each links to DfC's Historic Environment map viewer and shows its HB reference.
- Until the import is run, the map says Northern Ireland's list hasn't been loaded. Refreshing it monthly is an owner action.

## ADR-047 — Protected areas for Scotland and Wales from their own services

**Status:** Accepted (2026-11-10)

The protected areas layer now covers Great Britain, not just England.
- **Scotland:** Historic Environment Scotland's INSPIRE MapServers for conservation areas (compiled from the local authorities), scheduled monuments, gardens and designed landscapes, and Inventory battlefields. Their metadata licenses the data under OGL v3 with a set credit line, which we show. These services don't page, so results are cut at our limit.
- **Wales:** DataMapWales WFS layers for Cadw's scheduled monuments and registered historic parks and gardens (with Cadw's credit line), and the Welsh Government's conservation areas. All OGL. There's no Welsh battlefields layer to show.
- Each view only asks the nations it touches (a few rough boxes per nation, kept clear of Northern Ireland); border views ask both. The credit shown matches the nations asked, and a nation that fails says so by name.
- Northern Ireland isn't connected: DfC's service is for its own viewer and states no licence (ADR-046), so the map says so. All-capitals names are shown in title case.
- The panel says outlines are a guide and the official designation record is what counts, as HES asks.

## ADR-048 — Update 1 and Addendum v3 shape the next builds

**Status:** Accepted (2026-11-10)

The owner's two update documents ([updates/](updates/)) add to SPEC.md without replacing it; where Update 1 disagrees with SPEC.md, Update 1 wins.
- **Order:** WP9 (Lifeline view and migration map) is next, then WP10 imports and tree tools, WP11 Life Story and galleries, WP12 Explain this record and Life and times, WP13 lineages and record ordering, WP14 Life Report and culture links. WP7 (Home) and WP8 (Connect and payments) move after these; record ordering in WP13 needs WP8's payments, so its paid part waits.
- **Sources:** every source the documents name is in SOURCE_REGISTER.md §12 and, where it holds data, the in-app source directory (49 added, marked not checked unless we read the terms). Terms the documents report are leads, not facts, until a terms page is read.
- **Code:** licences of all 106 repos named were checked on GitHub on 10 November 2026 and recorded with a decision. GPL and AGPL code is studied, not copied; code with no licence, an unrecognised one or a non-commercial one is used for ideas only. The Lifeline is written from scratch: Time Travel Map (GPL-3.0) is a design reference only.
- **Evidence labels:** our documented, remembered, inferred and disputed stay; "corroborated" and "contextual" may be added when a feature needs them.
- **Scope:** Berkshire, Oxford and Newbury examples in the documents are pilot data, not limits (ADR-043).

## ADR-049 — Tree changes are undoable change sets; trees keep their own IDs

**Status:** Accepted (2026-11-10)

- **Change sets.** Imports, updates from a new export, merges and removals each save a `ChangeSet`: the rows created, a JSON copy of each row before it was changed, and a full copy of each row removed. Undo removes the created rows, puts back the removed ones and restores the changed ones, in one transaction. It's refused, with the reason, when a later change set touches the same rows or the user has since added facts to people the change created, so undo never silently loses work.
- **Facts are removed explicitly.** Claims and decisions point at people generically, so they don't cascade when a person is deleted; removal and merge delete or move them explicitly (found by a test: removal had left orphaned facts).
- **Tree identity.** `ExternalId(project, system, external_id)` records each person's ID in a tree, with `system = gedcom:<first file>`. Updating from a new export matches on that, so two different trees that both use @I1@ never collide. An ID match is trusted only when the names share a word; otherwise the person is added as new and the mismatch is reported. Earlier imports were given IDs by data migration.
- **Previews are real imports, rolled back.** The import preview runs the importer and the health check inside a transaction that's then rolled back, so it can't drift from what the import really does.
- **Nothing is automatic.** Merges happen only when a person chooses, fact by fact; removals keep cut-off people unless they're ticked. Updates never remove people who've disappeared from a newer export: they're kept and listed.


## ADR-050 — Publishing: drafts first, checked, approved by the writer

**Status:** Accepted (2026-11-11)

- **Nothing is public by default.** A homepage is off until switched on; every post, including imported and chat-drafted ones, starts as a draft. Only the writer can publish; the assistant can only draft.
- **The check before publishing** splits blockers (rights not stated, credit missing, picture not attached, empty post) from warnings (someone who may be living is named; a private Archive picture would become public). Blockers must be fixed; warnings must be ticked as checked. The check and the approver are stored with the post, and any edit returns it to draft.
- **Safe rendering.** Posts are a small Markdown subset rendered on the server after escaping everything; links must be http(s). No HTML is accepted, including from WordPress.
- **Pictures** are served only from the EXIF-stripped preview copy, only while attached to a published post on a live homepage. WordPress pictures aren't copied; they're linked until the writer uploads them and states their rights.
- **Moving in and out.** WordPress imports keep the original address as canonical, the original date and redirects from old paths. A full export (Markdown, JSON details, original pictures, redirects) is always available.
- **Addresses** follow the title until first published, then stay fixed.

## ADR-051 — Forums: rules first, public names, reports and a moderation log

**Status:** Accepted (2026-12-04)

- **Rules before posting.** People read the forum rules and choose a public name before their first post; the date they accepted is stored. Email addresses are never shown anywhere in Connect, and a public name can't contain "@".
- **Moderators** are staff or members of the `Moderators` group (setting `MODERATOR_GROUP`). Nobody is a moderator by default: the owner appoints them.
- **Reports** can be made only on things the reporter can see (threads, posts, listings, enquiry messages they're part of). A repeat report of the same item by the same person isn't duplicated.
- **Actions** are hide, restore, lock, unlock, dismiss and pause posting for 1–365 days. Each needs a reason, settles the item's open reports, and is written to an append-only `ModerationAction` log that can't be edited or deleted. Hidden posts keep their place with a note, so threads still make sense; moderators can still read them.
- **Blocks** work both ways for contact: a blocked person's posts are collapsed and their threads and listings disappear for the blocker, and neither can send the other an enquiry.
- **Limits:** forum posts per day (`FORUM_POSTS_PER_DAY`, 40) and new enquiries per day (`ENQUIRIES_PER_DAY`, 10), to slow spam.
- Takedown and appeal policy, and who moderates, are owner decisions (SPEC §13).

## ADR-052 — Directory and enquiries: self-published listings, private contact

**Status:** Accepted (2026-12-04)

- **Listings** (historian, genealogist, researcher, archivist, society, speaker, other service) say what they offer, fees, availability, and an area as a centre and a radius. Up to five per person. They start as drafts and are checked before listing (summary long enough, area placed, something offered, no email addresses). An edit that breaks the check takes a live listing back to a draft; a listing hidden by a moderator has to be edited before it can be listed again.
- **ArchiveHub doesn't vet listings.** Every directory page, the map panel and the assistant say they're self-published and not checked or endorsed.
- **Near a place:** listings whose area covers the place come first, then the nearest (great-circle distance; no PostGIS needed, per ADR-030). Places are located from our own places, then c.1900 map names.
- **Enquiries** are private conversations inside ArchiveHub. Notice emails carry only a subject line and a link, never the message, and neither side sees the other's address. Either side can close a conversation or block the other. Deleting a listing deletes its enquiries.
- **The assistant** can search the directory (`find_service_provider`) but can't contact anyone.

## ADR-053 — Credits: an append-only ledger; charging and payments off until the owner decides

**Status:** Accepted (2026-12-04)

- **Ledger.** Credits are an append-only list of entries (grant, purchase, spend, refund, correction). A balance is the sum. Entries can't be edited or deleted; mistakes are corrected with a new entry. Every entry has a unique idempotency key, so a retry or double click can never charge or refund twice.
- **Jobs.** When `CREDITS_CHARGING` is on, confirming a job's estimate takes the credits (refused with "needs X and you have Y; nothing was charged" if the balance is short), and a job that fails or is cancelled gets them back. When it's off (the default), jobs still show estimates and nothing is taken.
- **No money moves yet.** `PAYMENTS_PROVIDER` is `none`: buying credits and tips (ADR-009 phase 1) reply that they aren't switched on, and the pages say so. Choosing a provider, prices, VAT and consumer-law terms, and the wording of tips versus donations, need the owner and legal advice before anything is built.
- Credits can be granted by staff with `python manage.py grant_credits <email> <credits> "<reason>"` (pilot testers, corrections).

## ADR-054 — Homepages are designed as widgets, by hand or in chat, always as a draft

**Status:** Accepted (2026-12-10)

The owner asked (10 Dec 2026) for homepages people can rearrange and add widgets to, by hand or through chat, holding anything they'd post on social media or Substack, with a blog of their own (WP15).
- **A layout is data, not code.** Pages and widgets are JSON validated against a fixed catalogue (`publishing/layout.py`). Each widget has typed settings. Nobody, including chat, can add HTML, scripts or embeds from other sites; text is the safe Markdown subset (ADR-050). Links must be http(s).
- **Draft, then publish.** The designer and chat both change a draft. The public homepage changes only when its owner presses Publish design. Every change keeps the previous draft, so it can be undone, and chat's changes are labelled in the history. This extends ADR-050's rule that only the writer publishes.
- **Post kinds**: short post (no title, 1,000 characters at most), article (optionally only on the Blog page), pictures and art, video, and wiki page (topic, `[[links]]`, backlinks, earlier versions). They share one model and one pre-publish check.
- **Media.** Pictures are still served only from the preview copy with camera data removed. Videos are served as uploaded, because removing their location data needs a video tool we don't have yet, so the check warns about it. Browser recordings (WebM) and MOV are accepted, each checked by its file signature. Uploads for the homepage go to a private "Homepage uploads" project.
- **Drag and drop** uses dnd-kit (MIT), which works with a mouse, touch and the keyboard.

## ADR-055 — Forums become communities, with votes and threaded comments, on WP8's safety tools

**Status:** Accepted (2026-12-10)

The owner asked (10 Dec 2026) for forums that work like Reddit's (WP15 stage 3). The mechanics follow Reddit; the names, look and code are ArchiveHub's own.
- **Evolved in place, nothing lost.** A community is the WP8 `Category`; a post is a `Thread`, whose first `ForumPost` holds its words; the other posts are comments, threaded by `parent`. The existing categories carry over as communities "started by ArchiveHub", with their threads, reports and log. Old links (`/forums/threads/<id>`, `/forums/<slug>`) still work.
- **Anyone can start a community** once they've accepted the forum rules (ADR-051), up to 3 a week. Its founder is its first moderator and can add others; a founder can't leave until someone else moderates. A community can be restricted so only its moderators start posts. Communities are about anything, anywhere (ADR-043).
- **Community moderators** act only within their community: hide and restore, lock, pin (up to 3), dismiss reports, stop someone posting there for a time or until lifted, and set rules and flairs. Every action needs a reason and goes in the same append-only log (ADR-051), marked with the community. The site's moderators can still act everywhere, and ArchiveHub can hide a whole community.
- **Votes**: one per person per post or comment, up or down, never on your own. Scores are stored on the item. A member's points are the sum of their scores. Sorting is hot (score and age, using the published formula), new, top (over a day to all time) and active; comments sort by best, top, newest or oldest.
- **Posts** are text, a link (http or https only, opened with `nofollow ugc`), a picture or a video. Only the poster's own files can be used, with a statement of the right to share (theirs, permission, or out of copyright) and a credit unless it's theirs. Pictures are served from the preview copy with camera data removed; videos as uploaded, with a warning (ADR-054). Media is served only to people who can see the post.
- **Unchanged from WP8:** the forums are for signed-in members, not the open web; only public names are shown; blocks hide a person's posts and comments; reports, limits and suspensions work as before.

## ADR-056 — Sharing elsewhere: written for each site; posted directly only to Bluesky and Mastodon, only on the writer's word

**Status:** Accepted (2026-12-10)

The owner asked (10 Dec 2026) to write once and post across their social media in the right format (WP15 stage 4).
- **One post, a version for each site.** A published homepage post gets words fitted to each site, counted the way that site counts: Bluesky 300 characters as people see them; Mastodon its server's own limit, with links counted as 23; X 280, with links counted as 23 and some scripts counted double; Threads 500; LinkedIn 3,000; Instagram and TikTok captions, without clickable links; a YouTube title and description for videos; and the whole article as formatted text for Substack, which has no posting API. Each links back to the homepage post when the homepage is switched on. The writer can edit every version.
- **How each one gets there.** Bluesky and Mastodon post directly once connected. X, Threads and Bluesky open with the words filled in. Facebook and LinkedIn take only the link, so the words are copied. Instagram, TikTok and YouTube have no way in from a website, so the words are copied and the writer posts in the app. Posting directly to those sites needs developer registration, review and sometimes payment: that's the owner's decision (OWNER_ACTIONS §8).
- **Only on the writer's word.** Nothing is sent until the writer presses Post on that version and confirms, with the exact words shown. The post must be published on the homepage first, and the pre-publish check runs again: blockers stop it, and its warnings (people who may be living, private files) must be confirmed again for the other site. Pictures shared "with permission" need the writer to confirm the permission covers the other site. Chat can write the versions (`prepare_share`) but can't post.
- **Accounts.** Bluesky connects with an app password, used once and never stored; we keep only the session's refresh token. Mastodon connects through the person's own server (OAuth with PKCE), asking only to read their account name, post and upload media. Tokens are encrypted with `SOCIAL_TOKEN_KEY` (Fernet; the `cryptography` package). Without the key, connecting is off in production. Disconnecting revokes the token at Mastodon and ends the session at Bluesky, then deletes it here. A record of what was posted, where and when stays with the post.
- **Pictures** go as a new copy made from the original (at most 2,000 pixels and under 1 MB), with no camera or location data, up to 4, with captions as alt text. Videos aren't uploaded; the post links to the homepage, where they play.
- **Requests out are guarded.** People type their own Mastodon server, so requests go only to https addresses whose names resolve to public addresses, with no redirects followed. A retry can't post twice: Mastodon gets an idempotency key, and a second post to the same account needs "Post again".
- **Communities.** A post can also be shared to an ArchiveHub community, as a link post under the community's rules (ADR-055).

## ADR-057 — A world source catalogue from other projects, search links that send nothing, and three free live sources

**Status:** Accepted (2026-12-14)

The owner asked (14 Dec 2026) to take what's useful from 13 open-source genealogy projects (WP16 stage 1).
- **Other projects' catalogues, credited and marked.** The source directory takes about 350 entries from the genealogy-mcp catalogue and the genealogy-research tables, both MIT: their notices are kept beside the data, and `convert_source_catalogues` rebuilds it from the projects' own files (read, never run). Where an entry is a site we already list, it only adds countries, a search link or search advice; our own checks are never overwritten. New entries are links out marked "not checked" until someone reads that site's terms. Nothing is taken from the GPL or AGPL projects.
- **Countries, not towns.** Every entry lists the countries it covers ("*" for worldwide, first when it's the main coverage). A place's country comes from its own words: the last part names the country and earlier parts narrow it ("Georgia, USA" is the state; "Galicia, Austria-Hungary" is Poland or Ukraine today). A town on its own gives no country; we say so instead of guessing.
- **Search links send nothing.** For a person who has died, a site's own search address is filled in with their name, years and place. Nothing goes to that site until the person opens the link, so it's safe for any site, including ones we can't connect. Only links we've seen work are filled in. Only sources that can name a person are offered, the person's own UK nation first; songs, art and research papers stay in the directory.
- **Three free sources searched live.** Open Archives (records at least 100 years old, so living people stay out, as with The Gazette, ADR-035), WikiTree (public profiles of people who have died; a shared tree is a lead, never proof) and Internet Archive books and texts (catalogue details). Each follows its published API terms: limits, and naming ourselves (WikiTree's appId, a descriptive User-Agent).
- **Not connected.** The Library of Congress newspaper search and Gallica answered with bot checks, so they stay as links (no scraping against terms). FamilySearch's own search isn't used behind its back: its API needs a registered app, which is an owner decision (WP16 stage 7).

## ADR-058 — Stories from relatives: a link with questions, answered without an account, kept only after review

**Status:** Accepted (2026-12-14)

The owner asked (14 Dec 2026) for a way to ask relatives for stories (WP16 stage 2). The idea came from folkbranch (AGPL), whose code wasn't used.
- **A link the owner sends.** Someone who can edit a project writes up to five questions (with suggestions to start from) and gets a link. ArchiveHub sends nothing: the owner copies the link or opens their own email with it filled in. Anyone with the link can answer, so it's long and random (`secrets.token_urlsafe(18)`, 144 bits). It's stored as it is, not hashed, so the owner can copy it again. It stops working after 60 days, after five sets of answers, or when the owner turns it off.
- **No account for the relative.** The page shows the questions, the owner's chosen name and note, and nothing about the project. The relative records (up to 10 minutes and 15 MB a question) or types each answer, gives their name and ticks a box agreeing to the notice; the notice is stored word for word with the answers. The requests from this page carry no cookies.
- **Untrusted until reviewed.** Answers are kept apart from the archive. The type of a recording is read from its bytes, never from its name or the browser's label. Editors can listen and read, then either **add them to the archive** or **decline**. Adding makes a text file of the questions and typed answers, plus each recording unchanged (same SHA-256), in a "Stories from relatives" folder, recording who answered and which question; the waiting copies are then removed, so only one copy is kept. Declining deletes the answers and recordings straight away, after a confirmation. Viewers can't see or decide on answers.
- **Not yet.** Recordings aren't transcribed automatically (the archive's audio transcription comes later), and there's no email notice when answers arrive: the project page shows what's waiting.

## ADR-059 — A research log, independent sources and the two-facts rule

**Status:** Accepted (2026-12-14)

The owner asked (14 Dec 2026) for the careful genealogist's method from the projects they reviewed (WP16 stage 3). The ideas came from autoresearch-genealogy and genealogy-research (MIT). No code was copied.
- **A research log.** Each project keeps a log of searches: where, what for, how, and what came of it (found something, found something but not sure it's them, or nothing). It can be kept for each person. A "nothing found" entry is refused unless it says how the search was done, because a negative search only means something for the names, spellings, years and places tried. The assistant's own searches of connected sources go in automatically (when the chat is in a project the user can edit), with the exact query as the method. The assistant reads the log before suggesting a search. Notes in the log are the user's words, never instructions to it.
- **Copies count once.** An index entry, a transcript and an image of the same register entry are one source. Evidence can be marked as "the same original record as" another piece of evidence for the same fact. Marked copies share a group and count as one independent source.
- **How well an answer is backed.** It's worked out every time, never stored. **No source yet**, **One source**, **Corroborated** (two or more independent sources back it) or **Contradicted** (a source says otherwise, or another answer to the same question has a source). An imported family tree file doesn't count as a source, because a compiled tree says what someone concluded, not where it came from. A fact backed only by the tree file shows "No source yet" and says why. This sits beside the existing documented, remembered and inferred labels and doesn't replace them. Deciding what the project uses stays with the person.
- **Two facts besides the name.** A saved find can back a fact about a person, or dispute one, only when the person linking it says which two or more facts besides the name agree (from a fixed list: age or birth year, birthplace, place they lived, parents', spouse's or child's names, occupation, death, marriage). ArchiveHub suggests which seem to agree from the record's own words, and the person ticks what they've checked. With fewer than two, it can only be saved as a mention. The assistant follows the same rule in what it says. People are still never merged automatically.

## ADR-060 — Old dates and names are worked out, not guessed

**Status:** Accepted (2026-12-14)

The owner asked (14 Dec 2026) for help with old dates and name variants (WP16 stage 4).
- **Dates, worked out by rule.** A date is read as it's written, for its place: double dating (1723/4), the year starting on 25 March in England, Wales and Ireland before 1752 (but 1 January in Scotland from 1600), Julian and Gregorian (by when each country changed, with a note where it varied), church feasts and quarter days in a given year (movable feasts from Easter, computed in the calendar in use then), and regnal years from Henry III to Charles III. Regnal years are counted from each accession day in C. R. Cheney's *Handbook of Dates*, with the known oddities noted: Charles II counted from 1649, Philip and Mary, William and Mary, and George II's years starting on 22 June after 1752. Before Britain's change, dates are given as written (Julian), with the year counted from 1 January and today's equivalent beside them, as genealogists usually record them.
- **A birth year from an age** is a range, never one year. The 1841 census rounded adults' ages down to a multiple of 5, so for those the range is widened.
- **Names.** Soundex and Daitch–Mokotoff codes (the Daitch–Mokotoff rule table is adapted from genealogy-mcp, MIT, credited in `history/data/THIRD_PARTY.md`; both are checked against published examples). Our own tables give the Latin forms of English first names in parish registers (with case endings, so "filius Johannis" reads), pet names and clerks' abbreviations. Surname spellings come from common changes and are labelled as suggestions.
- **Kept separate from explanations.** The glossary (explain_term) still explains what the terms mean, from cited sources; these tools only do the arithmetic. They run on our server and send nothing anywhere. The assistant is told to use them rather than work dates out itself.

## ADR-061 — Relationships are worked out from the tree's links, and the tree checks look for missing sources

**Status:** Accepted (2026-12-15)

The owner asked (14 Dec 2026) for "How are we related?" and more tree checks (WP16 stage 5).
- **Worked out, not guessed.** A relationship comes only from the parent and partner links recorded in the tree, so it is only as sure as those links, and the page says so. Blood relationships come from the nearest ancestors two people share: parent and grandparent, aunt and great-aunt, niece, first and second cousins and how many times removed, and half-siblings where only one parent is shared. Relationships by marriage cover partners, in-laws, step-parents and step-children, and "aunt by marriage". When two people are linked in more than one way (cousins on two lines), every way is listed, closest first. Nothing in the tree is changed.
- **The line is shown.** Each answer lists the people between the two, as links, and names the shared ancestors.
- **Living people stay private.** The page shows the line only to people who can see the project. The assistant's `how_related` tool names a living person on the line only if the user named them; anyone else living is "a living relative", and they are left out of the list when a name matches more than one person.
- **Two more tree checks.** "Dates with no source" lists people whose birth, baptism, death or burial date is only backed by an imported tree file (ADR-059: a tree file isn't a source), so every import now shows this until sources are added. "Files not used yet" lists project files that aren't evidence for anything, in a gallery or where a person came from. Both are things to look at, not errors.

## ADR-062 — Letters are drafts, places are read as they were, gaps stay gaps, and evals check the tools

**Status:** Accepted (2026-12-15)

The owner asked (14 Dec 2026) for letters to archives, places as they were in a given year, tests of the assistant with checkable answers and "[unread]" in transcriptions (WP16 stage 6).
- **Letters are only drafts.** "Write to an archive" on a person who has died drafts a letter: who they were, the facts in use, what has already been searched (from the research log, so the archive doesn't repeat it) and a question about fees before any paid search. Recipients are suggested from the person's places. The person edits it, copies it or opens it in their own email; ArchiveHub sends nothing, saves nothing and fills in none of their own details. Letters aren't drafted about people who may be living. Letters to archives outside English-speaking countries suggest writing in the archive's language. The assistant's `draft_letter` is told it can't send.
- **Places as they were.** Our own table (`history/data/places_then.json`, written for ArchiveHub, idea from ex-USSR Kinship Research) gives, for 21 places whose country or county changed, the state, province or county, the language records were kept in and how a record of the time would name the place, with the treaty or Act behind each change. It covers Galicia, Posen, Alsace-Lorraine, North Schleswig, Finland and Vyborg, Ireland, the Baltic, Vilnius, Bohemia and Moravia, Transylvania, South Tyrol, Bessarabia and Newfoundland, plus the English and Welsh county changes of 1965–1997. A year of change shows both sides. Same-named places elsewhere aren't matched ("Clare, Suffolk" isn't County Clare). A place we have nothing for gets an honest "no change recorded". The table is a start, not a gazetteer: more places can be added, each with its basis.
- **Gaps stay gaps.** Handwriting reading writes `[unread]` for a word nobody could read and keeps "word [?]" for a best guess; other marks (`[illegible]`, `[...]`, a lone `[?]`) are tidied to `[unread]`, and the note counts both. The viewer highlights them, Explain this record says what couldn't be read, and the assistant is told never to fill a gap. The original file is unchanged.
- **Evaluations check the tools.** Ten new questions have answers our own tools give (double dates, regnal years, 1841 ages, Latin names, Soundex, places then, a relationship, a letter). A test runs each tool offline and checks the expected answer, so the evals aren't marked from memory. Live runs also check the assistant used the tool, kept a living relative's name out, and didn't claim to send a letter. Tree questions run against a synthetic family in `fixtures/illustrative/eval_family.json`, rebuilt each run. Live runs cost credit, so only the owner starts them.

## ADR-063 — No DNA; a read-only connection for your own AI tool; FamilySearch as links only

**Status:** Accepted (2026-12-15)

The owner decided (15 Dec 2026) the three questions left from the review of genealogy repositories (WP16 stage 7).
- **DNA is not supported.** No shared-DNA calculator, saved matches or match-list imports. DNA is the most sensitive data there is, and the other person is usually living.
- **Your own AI tool can read one project, read-only.** A person makes a connection key for a project (owners and editors only). The key is shown once and stored as a SHA-256 hash, lasts a year, and stops working when it's turned off or its maker leaves the project. The owner sees and can turn off every key on their project, and making or turning off a key is audited. The MCP endpoint (`/api/v1/mcp`, Streamable HTTP with JSON replies, no new dependency) accepts only the key in the Authorization header. Cookies get nothing, and requests from other websites' pages are refused. Its tools read only that project: people who have died, each fact with how sure it is, file text, the research log, relationships and tree checks, plus the date, name, place and glossary tools that read no user data. People who may be living are never listed, read or named (they appear as "a living relative"). Nothing can be changed, nothing calls an outside service and no credits are spent. The assistant's own tools aren't reused for project data because several read every project a person can see. What a connected tool reads goes to the company that runs it; the page says so. Tools that sign in through a website (claude.ai or ChatGPT connectors, which use OAuth) can't use a key yet; supporting them is a later decision.
- **FamilySearch stays as search links only.** The owner chose to build it switched off, but FamilySearch's developer documentation (read 15 Dec 2026, developers.familysearch.org) then showed that: its content may never be used "in connection with AI"; third-party apps get no historical record search (only Family Tree search of people who have died, with each user's sign-in, and place search); and keys need a compatibility review open only to registered businesses or non-profits, which tends to reject apps that only copy data out. Told this, the owner decided (15 Dec 2026) on links only: FamilySearch stays as ready-made search links that open on its own site (stage 1), with no API connection.


## ADR-064 — A new chat shows what the assistant can do; the Explain page joins the chat

**Status:** Accepted (2026-12-16)

The owner asked (16 Dec 2026) for "Explain" to be part of the chat rather than its own section, and for every new chat to show buttons for the things the app can do.
- **Starter buttons.** A new chat shows eight of 17 starting points, in a random order each time, as two rows of four (four rows of two on a phone), drawn quietly so they don't compete with the message box. They go as soon as the conversation starts. The list and its wording live on the server (`assistant/openers.py`, `GET /api/v1/chat-openers`).
- **No AI and no credit until the person types.** Picking a button saves two messages in the empty chat: the button's request as the person's message, then a fixed reply saying what to send next. The model's history has to start with a person's message, which is why the request is kept. The assistant sees both on the next turn. A button can only start an empty chat, in a chat the person may write to.
- **The Explain page is gone.** The assistant already has every tool it used (explaining a record, old dates, a birth year from an age, places as they were, name spellings), so `/explain` now opens the chat and the top menu no longer lists it. "Explain this record" stays on files in the Archive, and the free date and place endpoints stay for other uses. The free forms for dates, places and names went with the page; in the chat those answers go through the assistant, which uses credit.

## ADR-065 — Search and Lineages join the chat; the Archive sits with your profile; one Directory

**Status:** Accepted (2026-12-16)

The owner asked (16 Dec 2026) for Search and Lineages to be part of the chat like Explain (ADR-064), the Archive to be part of the profile, and the Directory and Enquiries to be one section with its own button in the top menu.
- **The top menu is Map, Forums and Directory.**
- **Search is the chat.** The assistant already searches the records, the connected sources, your own files and the source directory, and Open Explorer in the chat browses and saves results. The Search page is removed. An old search link (`/search?q=`) opens the chat with its words in the message box, not sent, so nothing runs or costs credit until the person sends it. Other pages that linked to Search now open the chat the same way.
- **Lineages are in the chat.** The assistant has a new read-only `lineage` tool: the same records, gaps and hidden recent holders as the page, with a link to the full lineage page, which stays. The list page is removed; `/lineages` opens the chat. There are two new chat buttons, "Search the records" and "Who ran this place?".
- **The Archive is reached from your account.** It's in the Account menu, and the Profile page starts with "Your Archive", listing each project's files. The Archive page itself is unchanged.
- **One Directory.** Directory has three tabs: Find people and services, Your listings, and Enquiries (with how many are new). Enquiries moved to `/directory/enquiries`, and old `/enquiries` links redirect there.

## ADR-066 — Home: homepages and forums together

**Status:** Accepted (2026-12-16)

The owner asked (16 Dec 2026) for the forums and homepages to be one section called Home.
- **The top menu is Map, Home and Directory.** Home is highlighted on the forum pages and your own homepage pages too. The Account menu no longer lists Homepage.
- **Home (`/home`) has three parts.** A searchable list of homepages. The forum groups, each opening its posts, with links to the latest posts across all groups and to starting a group. On the right, your own homepage with "View and edit my homepage" (or "Set up my homepage"), and "See it as visitors do" when it's switched on. Forum pages' back links now go to Home.
- **Which homepages are listed.** Only ones that are switched on, which are already public on the web, and only their title, tagline, number of published posts and when they last published; drafts never count. Each owner can turn off "list it on ArchiveHub's Home page" in their homepage settings; it's on by default for a homepage that's switched on, including existing ones. Search looks in the title, tagline and about text. Signing in is needed to see the list.
- **Ten forum groups to start.** Four join the original six: Genealogy, Casual, Trades and occupations, and Maps and old places (a data migration that only removes them again if nobody has posted).
