"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status-badge";

const EXPORT_TYPES = [
  { value: "log_events", label: "Filtered log events" },
  { value: "url_report", label: "URL report" },
  { value: "directory_report", label: "Directory report" },
  { value: "crawler_report", label: "Crawler report" },
  { value: "verification_failures", label: "Verification failures" },
  { value: "status_code_issues", label: "Status-code issues" },
  { value: "crawl_waste_findings", label: "Crawl-waste findings" },
  { value: "query_parameter_report", label: "Query-parameter report" },
  { value: "slow_urls", label: "Slow URLs" },
  { value: "sitemap_comparison", label: "Sitemap comparison" },
  { value: "detected_issues", label: "Detected issues" },
];

interface ExportRow {
  id: string;
  export_type: string;
  status: string;
  row_count: number | null;
  error_message: string | null;
  created_at: string;
}

export default function ExportsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();
  const [exportType, setExportType] = useState(EXPORT_TYPES[0]?.value ?? "log_events");

  const { data: exports } = useQuery({
    queryKey: ["exports", projectId],
    queryFn: () => apiFetch<ExportRow[]>(`/projects/${projectId}/exports`),
    refetchInterval: (q) => (q.state.data?.some((e) => e.status === "pending" || e.status === "processing") ? 2000 : false),
  });

  const createExport = useMutation({
    mutationFn: () => apiFetch(`/projects/${projectId}/exports`, { method: "POST", body: { export_type: exportType, filters: {} } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["exports", projectId] }),
  });

  async function download(id: string) {
    const token = window.localStorage.getItem("crawlscope_token");
    const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
    const res = await fetch(`${base}/exports/${id}/download`, { headers: { Authorization: `Bearer ${token}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Exports</h1>

      <div className="mb-6 flex items-end gap-2">
        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Export type</label>
          <select
            className="h-9 rounded-md border border-border bg-background px-3 text-sm"
            value={exportType}
            onChange={(e) => setExportType(e.target.value)}
          >
            {EXPORT_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </div>
        <Button onClick={() => createExport.mutate()} disabled={createExport.isPending}>
          {createExport.isPending ? "Requesting…" : "Generate export"}
        </Button>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-sm">
          <thead className="bg-muted/40 text-left text-xs text-muted-foreground">
            <tr>
              <th className="p-3">Type</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Rows</th>
              <th className="p-3">Requested</th>
              <th className="p-3"></th>
            </tr>
          </thead>
          <tbody>
            {exports?.map((e) => (
              <tr key={e.id} className="border-t border-border">
                <td className="p-3">{EXPORT_TYPES.find((t) => t.value === e.export_type)?.label ?? e.export_type}</td>
                <td className="p-3">
                  <StatusBadge status={e.status} />
                </td>
                <td className="p-3 text-right">{e.row_count?.toLocaleString() ?? "—"}</td>
                <td className="p-3 text-xs text-muted-foreground">{new Date(e.created_at).toLocaleString()}</td>
                <td className="p-3">
                  {e.status === "completed" && (
                    <Button size="sm" variant="outline" onClick={() => download(e.id)}>
                      Download
                    </Button>
                  )}
                  {e.status === "failed" && <span className="text-xs text-destructive">{e.error_message}</span>}
                </td>
              </tr>
            ))}
            {exports?.length === 0 && (
              <tr>
                <td colSpan={5} className="p-6 text-center text-sm text-muted-foreground">
                  No exports yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
