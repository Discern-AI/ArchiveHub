/** Choose a picture from your Archive (any of your projects), or upload a new one. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, ApiError, archiveApi, uploadFile } from "../../lib/api";
import { homepageApi } from "../../lib/homepage";

export function PicturePickerInline({
  value,
  onPick,
  accept = "image",
}: {
  value: string;
  onPick: (id: string) => void;
  accept?: "image" | "video";
}) {
  const qc = useQueryClient();
  const projects = useQuery({ queryKey: ["projects"], queryFn: api.projects });
  const [chosen, setChosen] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const projectId = chosen || projects.data?.[0]?.id || "";
  const files = useQuery({
    queryKey: ["archive-files", projectId, "all"],
    queryFn: () => archiveApi.files(projectId),
    enabled: !!projectId,
  });
  const usable = (files.data ?? []).filter((f) =>
    accept === "image" ? f.kind === "image" && f.has_preview : f.kind === "video",
  );
  const upload = async (file: File) => {
    setBusy(true);
    setError("");
    try {
      const { id } = await homepageApi.uploadsProject();
      const f = await uploadFile(id, file);
      await qc.invalidateQueries({ queryKey: ["projects"] });
      await qc.invalidateQueries({ queryKey: ["archive-files", id] });
      setChosen(id);
      onPick(f.id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The upload failed.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-tint p-2">
      <div className="flex flex-wrap items-center gap-2">
        {(projects.data?.length ?? 0) > 1 && (
          <select
            aria-label="Project to choose from"
            value={projectId}
            onChange={(e) => setChosen(e.target.value)}
            className="min-h-9 rounded border border-control bg-surface px-1 text-sm"
          >
            {projects.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        )}
        <label className="inline-flex min-h-9 cursor-pointer items-center rounded border border-control bg-surface px-2 text-sm">
          {busy ? "Uploading…" : accept === "image" ? "Upload a picture" : "Upload a video"}
          <input
            type="file"
            className="sr-only"
            accept={accept === "image" ? "image/*" : "video/*"}
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) upload(f);
              e.target.value = "";
            }}
          />
        </label>
        {value && (
          <button
            type="button"
            className="min-h-9 cursor-pointer rounded border border-control bg-surface px-2 text-sm"
            onClick={() => onPick("")}
          >
            Use none
          </button>
        )}
      </div>
      {files.isSuccess && usable.length === 0 && (
        <p className="m-0 text-sm text-muted">
          No {accept === "image" ? "pictures" : "videos"} in this project yet.
        </p>
      )}
      <div className="grid grid-cols-3 gap-1">
        {usable.map((f) => (
          <button
            key={f.id}
            type="button"
            aria-pressed={f.id === value}
            title={f.name}
            onClick={() => onPick(f.id)}
            className={`cursor-pointer overflow-hidden rounded border-2 bg-surface p-0 text-left text-xs ${
              f.id === value ? "border-accent" : "border-transparent"
            }`}
          >
            {f.kind === "image" ? (
              <img
                src={`/api/v1/files/${f.id}/preview`}
                alt={f.name}
                className="aspect-square w-full object-cover"
              />
            ) : (
              <span className="flex aspect-video items-center justify-center p-1">▶ {f.name}</span>
            )}
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="m-0 text-sm text-warning">
          {error}
        </p>
      )}
    </div>
  );
}
