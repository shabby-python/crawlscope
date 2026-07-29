"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface ResponseTimeReport {
  p50: number | null;
  p75: number | null;
  p90: number | null;
  p95: number | null;
  p99: number | null;
  average: number | null;
  slowest_urls: { normalized_url: string; avg_response_time_ms: number; requests: number }[];
  slowest_directories: { directory: string; avg_response_time_ms: number; requests: number }[];
  by_crawler: { crawler_name: string; avg_response_time_ms: number }[];
}

const urlColumns: ColumnDef<{ normalized_url: string; avg_response_time_ms: number; requests: number }>[] = [
  { key: "normalized_url", label: "URL" },
  { key: "avg_response_time_ms", label: "Avg RT (ms)", numeric: true },
  { key: "requests", label: "Requests", numeric: true },
];

const dirColumns: ColumnDef<{ directory: string; avg_response_time_ms: number; requests: number }>[] = [
  { key: "directory", label: "Directory" },
  { key: "avg_response_time_ms", label: "Avg RT (ms)", numeric: true },
  { key: "requests", label: "Requests", numeric: true },
];

const crawlerColumns: ColumnDef<{ crawler_name: string; avg_response_time_ms: number }>[] = [
  { key: "crawler_name", label: "Crawler" },
  { key: "avg_response_time_ms", label: "Avg RT (ms)", numeric: true },
];

export default function ResponseTimesPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data, isLoading } = useQuery({
    queryKey: ["response-time-report", projectId, q],
    queryFn: () => apiFetch<ResponseTimeReport>(`/projects/${projectId}/reports/response-times`, { query: q }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Response times</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && (
        <>
          <div className="mb-6 grid grid-cols-3 gap-3 sm:grid-cols-6">
            {(["average", "p50", "p75", "p90", "p95", "p99"] as const).map((k) => (
              <div key={k} className="rounded-lg border border-border bg-card p-3">
                <div className="text-xs uppercase text-muted-foreground">{k}</div>
                <div className="text-xl font-semibold">{data[k] != null ? `${data[k]}ms` : "—"}</div>
              </div>
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <h2 className="mb-2 text-sm font-medium">Slowest URLs</h2>
              <SimpleTable columns={urlColumns} rows={data.slowest_urls} initialSortKey="avg_response_time_ms" />
            </div>
            <div>
              <h2 className="mb-2 text-sm font-medium">Slowest directories</h2>
              <SimpleTable columns={dirColumns} rows={data.slowest_directories} initialSortKey="avg_response_time_ms" />
            </div>
          </div>
          <div className="mt-6">
            <h2 className="mb-2 text-sm font-medium">Response time by crawler</h2>
            <SimpleTable columns={crawlerColumns} rows={data.by_crawler} initialSortKey="avg_response_time_ms" />
          </div>
        </>
      )}
    </AppShell>
  );
}
