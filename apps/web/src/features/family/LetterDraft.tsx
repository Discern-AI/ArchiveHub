/** Draft a letter to an archive about someone who has died (ADR-062). The person edits and
 * sends it themselves: nothing is sent or saved here. */
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { request } from "../../lib/api";

interface Options {
  wants: { key: string; label: string }[];
  to: { name: string; why: string; url: string }[];
}

interface Draft {
  to: string;
  subject: string;
  body: string;
  checks: string[];
  note: string;
}

const field = "min-h-11 rounded-lg border border-control bg-surface px-3";

export function LetterDraft({ projectId, personId }: { projectId: string; personId: string }) {
  const url = `/api/v1/projects/${projectId}/people/${personId}/letter`;
  const [open, setOpen] = useState(false);
  const options = useQuery({
    queryKey: ["letter-options", projectId, personId],
    queryFn: () => request<Options>("GET", url),
    enabled: open,
  });
  const [form, setForm] = useState({ to: "", wants: "general", details: "" });
  const [draft, setDraft] = useState<Draft | null>(null);
  const [text, setText] = useState({ subject: "", body: "" });
  const [msg, setMsg] = useState("");

  async function make(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      const d = await request<Draft>("POST", url, form);
      setDraft(d);
      setText({ subject: d.subject, body: d.body });
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(`${text.subject}\n\n${text.body}`);
      setMsg("Copied. Paste it into an email or the archive's enquiry form.");
    } catch {
      setMsg("Couldn't copy. Select the text and copy it yourself.");
    }
  }

  const mailto = `mailto:?subject=${encodeURIComponent(text.subject)}&body=${encodeURIComponent(text.body)}`;

  return (
    <details
      className="rounded-lg border border-line bg-surface p-3"
      onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}
    >
      <summary className="min-h-11 cursor-pointer py-2 font-medium">Write to an archive</summary>
      {options.isError && <p className="m-0 text-warning">{(options.error as Error).message}</p>}
      {options.data && (
        <form onSubmit={make} className="flex flex-col gap-3 pt-2">
          <label className="flex flex-col gap-1 text-sm font-medium">
            What you&apos;re asking for
            <select
              value={form.wants}
              onChange={(e) => setForm({ ...form, wants: e.target.value })}
              className={field}
            >
              {options.data.wants.map((w) => (
                <option key={w.key} value={w.key}>
                  {w.label}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            To
            <input
              list={`letter-to-${personId}`}
              value={form.to}
              placeholder="The archive or record office"
              onChange={(e) => setForm({ ...form, to: e.target.value })}
              className={field}
            />
          </label>
          <datalist id={`letter-to-${personId}`}>
            {options.data.to.map((t) => (
              <option key={t.name} value={t.name}>
                {t.why}
              </option>
            ))}
          </datalist>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Anything else to say (optional)
            <textarea
              rows={2}
              value={form.details}
              onChange={(e) => setForm({ ...form, details: e.target.value })}
              className="rounded-lg border border-control bg-surface p-3"
            />
          </label>
          <button
            type="submit"
            className="min-h-11 cursor-pointer self-start rounded-lg bg-accent px-4 font-semibold text-white"
          >
            Draft the letter
          </button>
        </form>
      )}
      {draft && (
        <section aria-label="Letter draft" className="flex flex-col gap-2 pt-3">
          <p className="m-0 text-sm font-medium text-warning">{draft.note}</p>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Subject
            <input
              value={text.subject}
              onChange={(e) => setText({ ...text, subject: e.target.value })}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            Letter
            <textarea
              rows={16}
              value={text.body}
              onChange={(e) => setText({ ...text, body: e.target.value })}
              className="rounded-lg border border-control bg-surface p-3 font-normal"
            />
          </label>
          <ul className="m-0 flex flex-col gap-1 pl-5 text-sm">
            {draft.checks.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={copy}
              className="min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3 font-medium"
            >
              Copy
            </button>
            <a
              href={mailto}
              className="flex min-h-11 items-center rounded-lg border border-control px-3 font-medium"
            >
              Open in your email
            </a>
          </div>
        </section>
      )}
      {msg && (
        <p role="status" className="m-0 pt-2 text-sm">
          {msg}
        </p>
      )}
    </details>
  );
}
