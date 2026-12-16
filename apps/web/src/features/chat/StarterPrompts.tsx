import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type ChatOpener } from "../../lib/api";

/** How many buttons a new chat shows: two rows of four on wider screens. */
export const SHOWN = 8;

/** A different order for each seed, the same order for the same seed. */
export function pick<T>(items: T[], seed: number, count = SHOWN): T[] {
  let state = Math.floor(seed * 2 ** 32) >>> 0;
  const next = () => {
    // mulberry32
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
  };
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(next() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out.slice(0, count);
}

/**
 * The buttons on a new chat, a random few of everything the assistant can do. Picking one
 * starts the chat with a short reply saying what to send next; typing instead works too.
 */
export function StarterPrompts({
  onPick,
  busy = false,
}: {
  onPick: (opener: ChatOpener) => void;
  busy?: boolean;
}) {
  const openers = useQuery({
    queryKey: ["chat-openers"],
    queryFn: api.chatOpeners,
    staleTime: Infinity,
  });
  const [seed] = useState(() => Math.random());
  const shown = openers.data ? pick(openers.data, seed) : [];

  return (
    <div className="mx-auto my-auto flex w-full max-w-[760px] flex-col gap-5 py-8">
      <div>
        <h1 className="m-0 font-serif text-[34px] leading-[1.15] font-semibold text-ink/80">
          What would you like to do?
        </h1>
        <p className="mt-1 mb-0 text-muted">Pick one of these, or just start typing below.</p>
      </div>
      {shown.length > 0 && (
        <ul className="m-0 grid list-none grid-cols-2 gap-3 p-0 sm:grid-cols-4">
          {shown.map((o) => (
            <li key={o.key} className="flex">
              <button
                type="button"
                disabled={busy}
                onClick={() => onPick(o)}
                className="min-h-16 w-full cursor-pointer rounded-xl border border-line bg-surface/60 px-3 py-3 text-left text-[15px] leading-snug font-medium text-ink/75 transition-colors hover:border-control hover:bg-surface hover:text-ink focus-visible:text-ink disabled:cursor-default disabled:opacity-60"
              >
                {o.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
