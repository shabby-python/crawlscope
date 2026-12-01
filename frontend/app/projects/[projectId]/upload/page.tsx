"use client";

import { useCallback, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, ApiError } from "@/lib/api-client";
import type { ParsingJobProgress, Upload, UploadFileSummary } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status-badge";

const KNOWN_FORMATS = [
  { value: "apache_common", label: "Apache Common Log Format" },
  { value: "apache_combined", label: "Apache Combined Log Format" },
  { value: "nginx", label: "Nginx access log" },
  { value: "csv", label: "Generic CSV" },
  { value: "cloudflare_csv", label: "Cloudflare CSV export" },
];

function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`;
  return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

function FileRow({ file, projectId }: { file: UploadFileSummary; projectId: string }) {
  const queryClient = useQueryClient();
  const [selectedFormat, setSelectedFormat] = useState(file.detected_format ?? "apache_combined");

  const showsProgress = ["waiting", "processing", "completed", "completed_with_warnings", "failed", "cancelled"].includes(
    file.status
  ) && file.status !== "uploaded";

  const { data: progress } = useQuery({
    queryKey: ["progress", file.id],
    queryFn: () => apiFetch<ParsingJobProgress>(`/upload-files/${file.id}/progress`),
    enabled: showsProgress,
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === "processing" || s === "waiting" ? 1500 : false;
    },
  });

  const confirmFormat = useMutation({
    mutationFn: () =>
      apiFetch(`/upload-files/${file.id}/confirm-format`, {
        method: "POST",
        body: { format: selectedFormat },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["upload-files", projectId] });
      queryClient.invalidateQueries({ queryKey: ["progress", file.id] });
    },
  });

  const cancel = useMutation({
    mutationFn: () => apiFetch(`/upload-files/${file.id}/cancel`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["progress", file.id] }),
  });

  const remove = useMutation({
    mutationFn: async () => {
      // Use the parsing job's status: a file can also be "waiting" for its
      // format to be confirmed, in which case there's no job to cancel.
      const status = progress?.status;
      if (status === "processing" || status === "waiting") {
        // A file can't be removed mid-parse: stop it first, then wait for the
        // worker to acknowledge (it checks every few thousand lines).
        await apiFetch(`/upload-files/${file.id}/cancel`, { method: "POST" });
        for (let i = 0; i < 60; i++) {
          await new Promise((r) => setTimeout(r, 2000));
          const p = await apiFetch<ParsingJobProgress>(`/upload-files/${file.id}/progress`);
          if (p.status !== "processing" && p.status !== "waiting") break;
        }
      }
      await apiFetch(`/upload-files/${file.id}`, { method: "DELETE" });
    },
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ["progress", file.id] });
      queryClient.invalidateQueries({ queryKey: ["upload-files", projectId] });
    },
  });

  function onRemove() {
    if (window.confirm(`Remove "${file.original_filename}" and all log data parsed from it?`)) remove.mutate();
  }

  const pct =
    progress && progress.total_lines > 0
      ? Math.min(100, Math.round((progress.processed_lines / progress.total_lines) * 100))
      : 0;

  return (
    <Card>
      <CardContent className="space-y-2 pt-4">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium">{file.original_filename}</p>
            <p className="text-xs text-muted-foreground">
              {formatBytes(file.size_bytes)} · sha256:{file.sha256_checksum.slice(0, 12)}…
            </p>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge status={progress?.status ?? file.status} />
            <Button size="sm" variant="outline" onClick={onRemove} disabled={remove.isPending}>
              {remove.isPending ? "Removing…" : "Remove"}
            </Button>
          </div>
        </div>
        {remove.isError && (
          <p role="alert" className="text-xs text-destructive">
            Could not remove this file. Please try again.
          </p>
        )}

        {file.status === "uploaded" && (
          <div className="flex items-center gap-2 pt-1">
            <span className="text-xs text-muted-foreground">
              Detected format:{" "}
              <strong>
                {file.detected_format ?? "unknown"}
                {file.detection_confidence != null ? ` (${Math.round(file.detection_confidence * 100)}% confidence)` : ""}
              </strong>
            </span>
          </div>
        )}

        {(file.status === "uploaded" || !file.detected_format) && (
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <select
              className="h-8 rounded-md border border-border bg-background px-2 text-xs"
              value={selectedFormat}
              onChange={(e) => setSelectedFormat(e.target.value)}
            >
              {KNOWN_FORMATS.map((f) => (
                <option key={f.value} value={f.value}>
                  {f.label}
                </option>
              ))}
            </select>
            <Button size="sm" onClick={() => confirmFormat.mutate()} disabled={confirmFormat.isPending}>
              {confirmFormat.isPending ? "Starting…" : "Confirm format & start processing"}
            </Button>
            <a
              href={`/projects/${projectId}/upload/custom-mapping?uploadFileId=${file.id}`}
              className="text-xs text-primary underline"
            >
              Or define a custom mapping
            </a>
          </div>
        )}

        {progress && showsProgress && (
          <div className="space-y-1 pt-1">
            <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full bg-primary transition-all"
                style={{ width: `${progress.status === "completed" || progress.status === "completed_with_warnings" ? 100 : pct}%` }}
              />
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
              <span>{progress.processed_lines.toLocaleString()} / {progress.total_lines.toLocaleString()} lines</span>
              <span>{progress.valid_rows.toLocaleString()} valid</span>
              <span>{progress.rejected_rows.toLocaleString()} rejected</span>
              {progress.lines_per_second != null && <span>{progress.lines_per_second.toLocaleString()} lines/sec</span>}
              {progress.status === "processing" && progress.lines_per_second && progress.total_lines > progress.processed_lines && (
                <span>
                  ~{Math.max(0, Math.round((progress.total_lines - progress.processed_lines) / Math.max(1, progress.lines_per_second)))}s remaining
                </span>
              )}
            </div>
            {progress.status === "processing" && (
              <Button size="sm" variant="outline" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
                Cancel
              </Button>
            )}
            {progress.error_message && <p className="text-xs text-destructive">{progress.error_message}</p>}
            {progress.sample_errors?.length > 0 && (
              <details className="text-xs text-muted-foreground">
                <summary className="cursor-pointer">Sample parsing errors ({progress.sample_errors.length}+)</summary>
                <ul className="mt-1 space-y-1 font-mono">
                  {progress.sample_errors.slice(0, 10).map((e, i) => (
                    <li key={i}>
                      Line {e.line_number}: {e.reason}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default function UploadPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const { data: uploadFiles, isError: filesError, refetch: refetchFiles } = useQuery({
    queryKey: ["upload-files", projectId],
    queryFn: () => apiFetch<UploadFileSummary[]>(`/projects/${projectId}/upload-files`),
    // The free-tier backend can be mid-restart; keep trying quietly.
    retry: 5,
    retryDelay: (attempt) => Math.min(2000 * 2 ** attempt, 15000),
  });

  const ensureUpload = useCallback(async () => {
    if (uploadId) return uploadId;
    const created = await apiFetch<Upload>(`/projects/${projectId}/uploads`, { method: "POST" });
    setUploadId(created.id);
    return created.id;
  }, [uploadId, projectId]);

  const uploadFiles_ = useCallback(
    async (files: FileList) => {
      setUploadError(null);
      setUploading(true);
      try {
        const uid = await ensureUpload();
        for (const file of Array.from(files)) {
          const formData = new FormData();
          formData.append("file", file);
          await apiFetch(`/uploads/${uid}/files`, { method: "POST", body: formData, isFormData: true });
        }
        queryClient.invalidateQueries({ queryKey: ["upload-files", projectId] });
      } catch (err) {
        setUploadError(err instanceof ApiError ? err.message : "Upload failed. Please try again.");
      } finally {
        setUploading(false);
      }
    },
    [ensureUpload, projectId, queryClient]
  );

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="text-lg font-semibold">Upload logs</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        Upload .txt, .log, .gz, or .csv access log files. Format is detected automatically — confirm or adjust it
        before processing starts.
      </p>

      <div
        className={`mt-4 rounded-lg border-2 border-dashed p-8 text-center text-sm transition-colors ${
          dragActive ? "border-primary bg-primary/5" : "border-border"
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          if (e.dataTransfer.files.length) uploadFiles_(e.dataTransfer.files);
        }}
      >
        <p className="text-muted-foreground">Drag and drop log files here, or</p>
        <Button className="mt-2" variant="outline" onClick={() => inputRef.current?.click()} disabled={uploading}>
          {uploading ? "Uploading…" : "Choose files"}
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".txt,.log,.gz,.csv"
          className="hidden"
          onChange={(e) => e.target.files && uploadFiles_(e.target.files)}
        />
        {uploadError && (
          <p role="alert" className="mt-2 text-sm text-destructive">
            {uploadError}
          </p>
        )}
      </div>

      <div className="mt-6 space-y-3">
        {filesError && (
          <p role="alert" className="text-sm text-destructive">
            Could not load your uploaded files — the server may be waking up.{" "}
            <button type="button" className="underline" onClick={() => refetchFiles()}>
              Try again
            </button>
          </p>
        )}
        {uploadFiles?.length === 0 && <p className="text-sm text-muted-foreground">No files uploaded yet.</p>}
        {uploadFiles?.map((f) => (
          <FileRow key={f.id} file={f} projectId={projectId} />
        ))}
      </div>
    </AppShell>
  );
}
