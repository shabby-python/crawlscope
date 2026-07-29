"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface StatusRow {
  normalized_url: string;
  status_code: number;
  request_count: number;
  first_occurrence: string | null;
  last_occurrence: string | null;
  affected_crawler_families: string[];
}

const columns: ColumnDef<StatusRow>[] = [
  { key: "normalized_url", label: "URL" },
  { key: "status_code", label: "Status", numeric: true },
  { key: "request_count", label: "Requests", numeric: true },
  { key: "affected_crawler_families", label: "Crawler families", render: (r) => r.affected_crawler_families.join(", ") || "—" },
  { key: "first_occurrence", label: "First seen", render: (r) => (r.first_occurrence ? new Date(r.first_occurrence).toLocaleDateString() : "—") },
  { key: "last_occurrence", label: "Last seen", render: (r) => (r.last_occurrence ? new Date(r.last_occurrence).toLocaleDateString() : "—") },
];

const GROUPS = [
  { value: "", label: "All" },
  { value: "3xx", label: "Redirects (3xx)" },
  { value: "4xx", label: "Not found (4xx)" },
  { value: "5xx", label: "Server errors (5xx)" },
];

export default function StatusCodesPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);
  const [group, setGroup] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["status-code-report", projectId, q, group],
    queryFn: () =>
      apiFetch<StatusRow[]>(`/projects/${projectId}/reports/status-codes`, {
        query: { ...q, status_group: group || undefined },
      }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Status codes</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      <div className="mb-4 flex gap-1">
        {GROUPS.map((g) => (
          <button
            key={g.value}
            onClick={() => setGroup(g.value)}
            className={`rounded-md px-3 py-1.5 text-xs ${group === g.value ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"}`}
          >
            {g.label}
          </button>
        ))}
      </div>
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && <SimpleTable columns={columns} rows={data} initialSortKey="request_count" emptyMessage="No matching status codes in this date range." />}
    </AppShell>
  );
}
