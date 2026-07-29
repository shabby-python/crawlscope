"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface WasteReport {
  total_bot_requests: number;
  estimated_waste_percentage: number;
  weighted_total: number;
  categories: Record<string, number>;
  note: string;
}

const CATEGORY_LABELS: Record<string, string> = {
  tracking_parameter: "Tracking parameters",
  faceted_navigation: "Faceted navigation / sorting",
  pagination: "Pagination",
  internal_search: "Internal search",
  session_id: "Session identifiers",
  repeated_redirect: "Repeated redirects",
  repeated_error: "Repeated errors (404/5xx)",
  duplicate_variant: "Duplicate URL variants",
  robots_blocked: "Robots.txt-blocked URLs crawled",
};

export default function CrawlWastePage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data, isLoading } = useQuery({
    queryKey: ["crawl-waste", projectId, q],
    queryFn: () => apiFetch<WasteReport>(`/projects/${projectId}/reports/crawl-waste`, { query: q }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Crawl waste</h1>
      <FilterBar filters={filters} onChange={setFilters} />
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {data && (
        <>
          <div className="mb-4 grid gap-3 sm:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Total bot requests</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-foreground">{data.total_bot_requests.toLocaleString()}</CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Estimated wasted %</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-foreground">{data.estimated_waste_percentage}%</CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Weighted wasted requests</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-semibold text-foreground">{data.weighted_total.toLocaleString()}</CardContent>
            </Card>
          </div>
          <p className="mb-4 rounded-md border border-border bg-muted/30 p-3 text-xs text-muted-foreground">{data.note}</p>
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full text-sm">
              <thead className="bg-muted/40 text-left text-xs text-muted-foreground">
                <tr>
                  <th className="p-3">Category</th>
                  <th className="p-3 text-right">Requests</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.categories).map(([key, count]) => (
                  <tr key={key} className="border-t border-border">
                    <td className="p-3">{CATEGORY_LABELS[key] ?? key}</td>
                    <td className="p-3 text-right">{count.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-muted-foreground">
            Category weights can be adjusted per project in Settings — a category can be zeroed out if it doesn&apos;t represent
            waste for your site.
          </p>
        </>
      )}
    </AppShell>
  );
}
