"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import type { UploadFileSummary } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { StatusBadge } from "@/components/ui/status-badge";

function formatBytes(n: number) {
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`;
  return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

export default function UploadHistoryPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { data: files, isLoading } = useQuery({
    queryKey: ["upload-files", projectId],
    queryFn: () => apiFetch<UploadFileSummary[]>(`/projects/${projectId}/upload-files`),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="text-lg font-semibold">Upload history</h1>
      {isLoading && <p className="mt-4 text-sm text-muted-foreground">Loading…</p>}
      <div className="mt-4 overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-sm">
          <thead className="bg-muted/40 text-left text-xs text-muted-foreground">
            <tr>
              <th className="p-3">File</th>
              <th className="p-3">Format</th>
              <th className="p-3">Size</th>
              <th className="p-3">Status</th>
              <th className="p-3">Uploaded</th>
            </tr>
          </thead>
          <tbody>
            {files?.map((f) => (
              <tr key={f.id} className="border-t border-border">
                <td className="p-3 font-mono text-xs">{f.original_filename}</td>
                <td className="p-3">{f.confirmed_format ?? f.detected_format ?? "—"}</td>
                <td className="p-3">{formatBytes(f.size_bytes)}</td>
                <td className="p-3">
                  <StatusBadge status={f.status} />
                </td>
                <td className="p-3 text-xs text-muted-foreground">{new Date(f.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {files?.length === 0 && (
              <tr>
                <td colSpan={5} className="p-6 text-center text-sm text-muted-foreground">
                  No uploads yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
