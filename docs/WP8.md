# WP8 — Connect

From [SPEC.md](SPEC.md) (WP8). Decisions in ADR-051 (forums and moderation), ADR-052 (directory and enquiries) and ADR-053 (credits).

## What was built (4 Dec 2026)

- **Forums** (`/forums`): six starting categories (brick walls, photo identification, pubs and breweries, military records, local areas, research methods; add more in `/admin`). Before a first post, people read the rules and choose a public name. Threads, replies, editing your own posts and taking them down (their place stays). Report and block on every post.
- **Moderation** (`/moderation`, moderators only): the reports queue with the reported text, hide, lock, "no action needed" and pausing someone's posting, each with a reason; the log of every action. Moderators can also hide, restore and lock from the thread itself.
- **Directory** (`/directory`): search by topic, kind, what's offered and near a place. Listing pages show the area (with a map link), fees, availability and the lister's homepage if they have one, and an enquiry form. Tips say they aren't switched on yet.
- **Your listings** (`/directory/mine`): drafts with a list of what to fix, "Find on the map" for the area (or type the centre), list and unlist, delete.
- **Enquiries** (`/enquiries`): private conversations with an unread marker. Email notices carry only a link. Close or block from the conversation; report a message.
- **Credits** (`/credits`): balance, whether charging is on, and the history. Charging is off by default; buying is off until a payment provider is chosen.
- **Profile** (`/profile`): your public name, links to your listings, enquiries and credits, and the people you've blocked.
- **Search** now covers forum threads and directory listings.
- **The time map** has a "Local historians and services" option listing who covers the middle of the map.
- **The assistant** has `find_service_provider`: who could help with a topic near a place, with links, saying listings aren't endorsed.

## Acceptance (SPEC.md)

| Done when | Status |
|---|---|
| People can find and contact local experts, with safety tools in place before forums open | Built and tested (19 API tests, 10 page tests). Needs moderators appointed, a real email service, and the takedown policy: owner actions |
| Tips and credits | Ledger and charging built, switched off. Payments need a provider and legal advice: owner decision |

## Still to do

- A payment provider for credits and tips (after the owner's decision and legal advice), and the contributor pool (ADR-009 phases 2–3).
- Email preferences (turn notices off), and a digest instead of one email per message.
- Moderation of public homepages and posts (WP7) through the same queue.
- Coverage circles drawn on the map itself (the panel lists them now).
- Verified badges for organisations, once there's a way to check them.
