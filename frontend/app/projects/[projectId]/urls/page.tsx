"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface UrlRow {
  normalized_url: string;
  total_requests: number;
  first_crawled: string | null;
  last_crawled: string | null;
  unique_crawler_families: number;
  most_frequent_crawler: string | null;
  avg_response_time_ms: number | null;
  median_response_time_ms: number | null;
  avg_days_between_crawls: number | null;
  max_crawl_gap_days: number | null;
  in_sitemap: boolean;
}

const columns: ColumnDef<UrlRow>[] = [
  { key: "normalized_url", label: "URL" },
  { key: "total_requests", label: "Requests", numeric: true },
  { key: "most_frequent_crawler", label: "Top crawler", render: (r) => r.most_frequent_crawler ?? "—" },
  { key: "unique_crawler_families", label: "Families", numeric: true },
  { key: "avg_response_time_ms", label: "Avg RT (ms)", numeric: true, render: (r) => r.avg_response_time_ms ?? "—" },
  { key: "avg_days_between_crawls", label: "Avg gap (days)", numeric: true, render: (r) => r.avg_days_between_crawls ?? "—" },
  { key: "max_crawl_gap_days", label: "Max gap (days)", numeric: true, render: (r) => r.max_crawl_gap_days ?? "—" },
  { key: "in_sitemap", label: "In sitemap", render: (r) => (r.in_sitemap ? "Yes" : "No") },
  { key: "last_crawled", label: "Last crawled", render: (r) => (r.last_crawled ? new Date(r.last_crawled).toLocaleDateString() : "—") },
];

const VIEWS = [
  { key: "urls", label: "Most crawled" },
  { key: "urls/least-crawled", label: "Least crawled" },
  { key: "urls/recently-discovered", label: "Recently discovered" },
];

export default function UrlsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);
  const [view, setView] = useState(VIEWS[0]?.key ?? "urls");

  const { data, isLoading } = useQuery({
    queryKey: ["url-report", projectId, q, view],
    queryFn: () => apiFetch<UrlRow[]>(`/projects/${projectId}/reports/${view}`, { query: q }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">URLs</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      <div className="mb-4 flex gap-1">
        {VIEWS.map((v) => (
          <button
            key={v.key}
            onClick={() => setView(v.key)}
            className={`rounded-md px-3 py-1.5 text-xs ${view === v.key ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"}`}
          >
            {v.label}
          </button>
        ))}
      </div>
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && <SimpleTable columns={columns} rows={data} initialSortKey="total_requests" emptyMessage="No URLs crawled in this date range." />}
    </AppShell>
  );
}
