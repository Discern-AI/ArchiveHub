/** Small pieces shared by the Connect pages. */
import { useMutation } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { ApiError } from "../../lib/api";
import { connectApi, REPORT_REASONS, type ReportKind, type ReportReason } from "../../lib/connect";

export const input = "min-h-11 rounded-lg border border-control bg-surface px-2 font-normal";
export const textarea = "min-h-28 rounded-lg border border-control bg-surface p-2 font-normal";
export const primary =
  "min-h-11 cursor-pointer rounded-lg bg-accent px-4 font-semibold text-white disabled:opacity-60";
export const secondary =
  "min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3 disabled:opacity-60";
export const linkButton =
  "cursor-pointer border-0 bg-transparent p-0 text-sm text-accent underline disabled:opacity-60";

export const errorText = (e: unknown, fallback = "Something went wrong. Try again.") =>
  e instanceof ApiError ? e.message : fallback;

export function when(iso: string): string {
  return new Date(iso).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function Page({
  title,
  intro,
  children,
}: {
  title: string;
  intro?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="mx-auto flex w-full max-w-[900px] flex-col gap-5 px-4 py-8 sm:px-10">
      <div>
        <h1 className="m-0 font-serif text-[32px] font-semibold">{title}</h1>
        {intro && <p className="mt-1 mb-0 text-muted">{intro}</p>}
      </div>
      {children}
    </div>
  );
}

export function Card({ label, children }: { label?: string; children: ReactNode }) {
  return (
    <section
      aria-label={label}
      className="flex flex-col gap-3 rounded-lg border border-line bg-surface p-4"
    >
      {children}
    </section>
  );
}

/** "Report" opens a short form; reports go to the moderators. */
export function ReportButton({ kind, id }: { kind: ReportKind; id: string }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<ReportReason>("spam");
  const [detail, setDetail] = useState("");
  const send = useMutation({ mutationFn: () => connectApi.report(kind, id, reason, detail) });
  if (send.isSuccess) return <span className="text-sm text-muted">{send.data.note}</span>;
  if (!open)
    return (
      <button type="button" className={linkButton} onClick={() => setOpen(true)}>
        Report
      </button>
    );
  return (
    <form
      aria-label="Report"
      className="flex flex-col gap-2 rounded-lg border border-line-soft p-3 text-sm"
      onSubmit={(e) => {
        e.preventDefault();
        send.mutate();
      }}
    >
      <label className="flex flex-col gap-1 font-medium">
        What's wrong?
        <select
          className={input}
          value={reason}
          onChange={(e) => setReason(e.target.value as ReportReason)}
        >
          {Object.entries(REPORT_REASONS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 font-medium">
        Anything moderators should know (optional)
        <textarea
          className={textarea}
          value={detail}
          maxLength={2000}
          onChange={(e) => setDetail(e.target.value)}
        />
      </label>
      {send.isError && <p className="m-0 text-warning">{errorText(send.error)}</p>}
      <div className="flex gap-2">
        <button type="submit" className={primary} disabled={send.isPending}>
          Send report
        </button>
        <button type="button" className={secondary} onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
    </form>
  );
}
