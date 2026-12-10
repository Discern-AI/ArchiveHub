/** Forum rules (SPEC §3.4): accepted once, with a public name, before posting anywhere.
 * The forum pages themselves are in features/forums (WP15 stage 3). */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { connectApi, type ForumsHome } from "../../lib/connect";
import { Card, errorText, input, primary } from "./ui";

/** The rules, and the name people will see. Needed once before posting. */
export function RulesForm({ home }: { home: ForumsHome }) {
  const qc = useQueryClient();
  const [name, setName] = useState(home.public_name);
  const [agree, setAgree] = useState(false);
  const accept = useMutation({
    mutationFn: () => connectApi.acceptRules(name),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["forums"] }),
  });
  return (
    <Card label="Forum rules">
      <h2 className="m-0 text-lg font-semibold">Before you post</h2>
      <ol className="m-0 list-decimal space-y-1 pl-5">
        {home.rules.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ol>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          accept.mutate();
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-medium">
          Your public name
          <input
            className={input}
            value={name}
            maxLength={60}
            onChange={(e) => setName(e.target.value)}
          />
          <span className="font-normal text-muted">
            Shown next to your posts. Your email address is never shown.
          </span>
        </label>
        <label className="flex items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            className="size-5"
            checked={agree}
            onChange={(e) => setAgree(e.target.checked)}
          />
          I've read the rules and will follow them
        </label>
        {accept.isError && <p className="m-0 text-warning">{errorText(accept.error)}</p>}
        <div>
          <button type="submit" className={primary} disabled={!agree || accept.isPending}>
            Accept and continue
          </button>
        </div>
      </form>
    </Card>
  );
}
