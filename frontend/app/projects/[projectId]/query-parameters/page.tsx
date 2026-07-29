"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface ParamRow {
  parameter_name: string;
  total_requests: number;
  unique_urls: number;
  crawler_families: string[];
  status_code_distribution: Record<string, number>;
  first_seen: string | null;
  last_seen: string | null;
  percentage_of_total_requests: number;
}

const columns: ColumnDef<ParamRow>[] = [
  { key: "parameter_name", label: "Parameter" },
  { key: "total_requests", label: "Requests", numeric: true },
  { key: "unique_urls", label: "Unique URLs", numeric: true },
  { key: "percentage_of_total_requests", label: "% of requests", numeric: true, render: (r) => `${r.percentage_of_total_requests}%` },
  { key: "crawler_families", label: "Crawler families", render: (r) => r.crawler_families.join(", ") || "—" },
  { key: "last_seen", label: "Last seen", render: (r) => (r.last_seen ? new Date(r.last_seen).toLocaleDateString() : "—") },
];

export default function QueryParametersPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data, isLoading } = useQuery({
    queryKey: ["query-parameter-report", projectId, q],
    queryFn: () => apiFetch<ParamRow[]>(`/projects/${projectId}/reports/query-parameters`, { query: q }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Query parameters</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && <SimpleTable columns={columns} rows={data} initialSortKey="total_requests" emptyMessage="No query parameters seen in this date range." />}
    </AppShell>
  );
}
