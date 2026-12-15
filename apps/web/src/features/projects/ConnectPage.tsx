/**
 * Connect your own AI tool (ADR-063): a key that lets a person's own Claude or other MCP
 * client read this project. Read-only; living people are never shared.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useParams } from "react-router";
import { api, request } from "../../lib/api";

interface Key {
  id: string;
  name: string;
  hint: string;
  made_by: string;
  created_at: string;
  expires_at: string;
  last_used_at: string | null;
  active: boolean;
  revoked: boolean;
}

interface Keys {
  endpoint: string;
  can_make: boolean;
  keys: Key[];
}

const card = "flex flex-col gap-3 rounded-lg border border-line bg-surface p-4";
const button = "min-h-11 cursor-pointer rounded-lg border border-control bg-surface px-3";
const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

export function ConnectPage() {
  const { projectId = "" } = useParams();
  const qc = useQueryClient();
  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.project(projectId),
  });
  const keys = useQuery({
    queryKey: ["connection-keys", projectId],
    queryFn: () => request<Keys>("GET", `/api/v1/projects/${projectId}/connection-keys`),
  });
  const [name, setName] = useState("");
  const [made, setMade] = useState<(Key & { key: string; endpoint: string }) | null>(null);
  const [msg, setMsg] = useState("");

  async function make(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      setMade(
        await request("POST", `/api/v1/projects/${projectId}/connection-keys`, {
          name: name || "My AI tool",
        }),
      );
      setName("");
      await qc.invalidateQueries({ queryKey: ["connection-keys", projectId] });
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function turnOff(k: Key) {
    try {
      await request("DELETE", `/api/v1/connection-keys/${k.id}`);
      if (made?.id === k.id) setMade(null);
      await qc.invalidateQueries({ queryKey: ["connection-keys", projectId] });
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setMsg("Copied.");
    } catch {
      setMsg("Couldn't copy. Select the text and copy it yourself.");
    }
  }

  const command = made
    ? `claude mcp add --transport http archivehub ${made.endpoint} --header "Authorization: Bearer ${made.key}"`
    : "";

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-4 p-4 sm:p-8">
      <Link to={`/projects/${projectId}`} className="flex min-h-11 items-center self-start">
        ← {project.data?.title ?? "Project"}
      </Link>
      <h1 className="m-0 text-2xl font-semibold">Connect your own AI tool</h1>
      <section className={card}>
        <p className="m-0">
          A connection key lets an AI tool you use, such as Claude Code or Claude Desktop, read this
          project: the people in your tree who have died, their facts and how sure each one is, the
          text of your files and your research log. It can&apos;t change anything.
        </p>
        <ul className="m-0 flex flex-col gap-1 pl-5 text-sm">
          <li>People who may be living are never shared.</li>
          <li>
            What it reads goes to the company that runs your AI tool, under their terms. Only
            connect tools you trust with your family&apos;s papers.
          </li>
          <li>Keys last a year. Turn one off at any time and it stops working straight away.</li>
          <li>
            Tools that need you to sign in on a website (claude.ai or ChatGPT connectors) can&apos;t
            use a key yet.
          </li>
        </ul>
      </section>

      {keys.data?.can_make && (
        <form onSubmit={make} className={card}>
          <h2 className="m-0 text-lg font-semibold">Make a key</h2>
          <label className="flex flex-col gap-1 text-sm font-medium">
            What it&apos;s for
            <input
              value={name}
              maxLength={80}
              placeholder="Claude on my laptop"
              onChange={(e) => setName(e.target.value)}
              className="min-h-11 rounded-lg border border-control bg-surface px-3"
            />
          </label>
          <button
            type="submit"
            className="min-h-11 cursor-pointer self-start rounded-lg bg-accent px-4 font-semibold text-white"
          >
            Make a key
          </button>
        </form>
      )}

      {made && (
        <section aria-label="Your new key" className={card}>
          <h2 className="m-0 text-lg font-semibold">Your new key</h2>
          <p className="m-0 font-medium text-warning">
            Copy it now: it won&apos;t be shown again. Anyone with it can read this project, so keep
            it private.
          </p>
          <code className="rounded-lg bg-tint p-3 text-sm break-all">{made.key}</code>
          <button type="button" onClick={() => copy(made.key)} className={`${button} self-start`}>
            Copy the key
          </button>
          <p className="m-0 text-sm">
            Address: <code className="break-all">{made.endpoint}</code>
          </p>
          <p className="m-0 text-sm">For Claude Code, run:</p>
          <code className="rounded-lg bg-tint p-3 text-sm break-all">{command}</code>
          <button type="button" onClick={() => copy(command)} className={`${button} self-start`}>
            Copy the command
          </button>
          <p className="m-0 text-sm text-muted">
            Other tools: add an MCP server with this address, using HTTP, and the header
            Authorization: Bearer followed by the key.
          </p>
        </section>
      )}

      {msg && (
        <p role="status" className="m-0 text-sm">
          {msg}
        </p>
      )}

      <section className={card} aria-label="Keys">
        <h2 className="m-0 text-lg font-semibold">Keys for this project</h2>
        {keys.data && keys.data.keys.length === 0 && <p className="m-0 text-muted">None yet.</p>}
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {(keys.data?.keys ?? []).map((k) => (
            <li key={k.id} className="flex flex-col gap-1 border-t border-line-soft pt-2">
              <strong>{k.name}</strong>
              <span className="text-sm text-muted">
                {k.hint}… · made by {k.made_by} on {day(k.created_at)} ·{" "}
                {k.last_used_at ? `last used ${day(k.last_used_at)}` : "not used yet"} ·{" "}
                {k.revoked
                  ? "turned off"
                  : k.active
                    ? `works until ${day(k.expires_at)}`
                    : "expired"}
              </span>
              {k.active && (
                <button type="button" onClick={() => turnOff(k)} className={`${button} self-start`}>
                  Turn off {k.name}
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
