"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface CrawlerRow {
  crawler_name: string;
  crawler_family: string;
  crawler_category: string;
  total_requests: number;
  unique_urls: number;
  avg_response_time_ms: number | null;
  verified_count: number;
  verified_percentage: number;
  error_count: number;
  error_rate_percentage: number;
  last_seen: string | null;
}

const columns: ColumnDef<CrawlerRow>[] = [
  { key: "crawler_name", label: "Crawler" },
  { key: "crawler_family", label: "Family" },
  { key: "crawler_category", label: "Category" },
  { key: "total_requests", label: "Requests", numeric: true },
  { key: "unique_urls", label: "Unique URLs", numeric: true },
  { key: "avg_response_time_ms", label: "Avg RT (ms)", numeric: true, render: (r) => r.avg_response_time_ms ?? "—" },
  { key: "verified_percentage", label: "Verified %", numeric: true, render: (r) => `${r.verified_percentage}%` },
  { key: "error_rate_percentage", label: "Error rate", numeric: true, render: (r) => `${r.error_rate_percentage}%` },
  { key: "last_seen", label: "Last seen", render: (r) => (r.last_seen ? new Date(r.last_seen).toLocaleDateString() : "—") },
];

export default function CrawlersPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data, isLoading } = useQuery({
    queryKey: ["crawler-report", projectId, q],
    queryFn: () => apiFetch<CrawlerRow[]>(`/projects/${projectId}/reports/crawlers`, { query: q }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Crawlers</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && <SimpleTable columns={columns} rows={data} initialSortKey="total_requests" emptyMessage="No crawler activity in this date range." />}
    </AppShell>
  );
}
