"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface DirRow {
  directory: string;
  total_requests: number;
  unique_urls: number;
  most_common_crawler: string | null;
  avg_response_time_ms: number | null;
  query_parameter_percentage: number;
  last_crawled: string | null;
}

const columns: ColumnDef<DirRow>[] = [
  { key: "directory", label: "Directory" },
  { key: "total_requests", label: "Requests", numeric: true },
  { key: "unique_urls", label: "Unique URLs", numeric: true },
  { key: "most_common_crawler", label: "Top crawler", render: (r) => r.most_common_crawler ?? "—" },
  { key: "avg_response_time_ms", label: "Avg RT (ms)", numeric: true, render: (r) => r.avg_response_time_ms ?? "—" },
  { key: "query_parameter_percentage", label: "% with params", numeric: true, render: (r) => `${r.query_parameter_percentage}%` },
  { key: "last_crawled", label: "Last crawled", render: (r) => (r.last_crawled ? new Date(r.last_crawled).toLocaleDateString() : "—") },
];

export default function DirectoriesPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data, isLoading } = useQuery({
    queryKey: ["directory-report", projectId, q],
    queryFn: () => apiFetch<DirRow[]>(`/projects/${projectId}/reports/directories`, { query: q }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Directories</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && <SimpleTable columns={columns} rows={data} initialSortKey="total_requests" emptyMessage="No directory activity in this date range." />}
    </AppShell>
  );
}
