"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const SERIES_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#4a3aa7", "#e34948"];

function StatTile({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value}</div>
      {sub && <div className="mt-1 text-xs text-muted-foreground">{sub}</div>}
    </div>
  );
}

export default function DashboardPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data: summary } = useQuery({
    queryKey: ["dashboard-summary", projectId, q],
    queryFn: () => apiFetch<any>(`/projects/${projectId}/dashboard/summary`, { query: q }),
  });

  const { data: timeseries } = useQuery({
    queryKey: ["dashboard-timeseries", projectId, q],
    queryFn: () =>
      apiFetch<any>(`/projects/${projectId}/dashboard/timeseries`, { query: { ...q, split: "bot_vs_human" } }),
  });

  const { data: familyBreakdown } = useQuery({
    queryKey: ["dashboard-breakdown-family", projectId, q],
    queryFn: () => apiFetch<any>(`/projects/${projectId}/dashboard/breakdown`, { query: { ...q, dimension: "crawler_family" } }),
  });

  const { data: categoryBreakdown } = useQuery({
    queryKey: ["dashboard-breakdown-category", projectId, q],
    queryFn: () => apiFetch<any>(`/projects/${projectId}/dashboard/breakdown`, { query: { ...q, dimension: "crawler_category" } }),
  });

  const { data: hourBreakdown } = useQuery({
    queryKey: ["dashboard-breakdown-hour", projectId, q],
    queryFn: () => apiFetch<any>(`/projects/${projectId}/dashboard/breakdown`, { query: { ...q, dimension: "hour_of_day" } }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Dashboard</h1>
      <FilterBar filters={filters} onChange={setFilters} />

      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          <StatTile label="Total requests" value={summary.total_requests.toLocaleString()} />
          <StatTile label="Crawler requests" value={summary.total_crawler_requests.toLocaleString()} />
          <StatTile label="Verified crawlers" value={summary.verified_crawler_requests.toLocaleString()} />
          <StatTile label="Claimed, unverified" value={summary.claimed_but_unverified_requests.toLocaleString()} />
          <StatTile label="Unique crawled URLs" value={summary.unique_crawled_urls.toLocaleString()} />
          <StatTile label="Unique crawler IPs" value={summary.unique_crawler_ips.toLocaleString()} />
          <StatTile label="Avg response time" value={summary.avg_response_time_ms ? `${summary.avg_response_time_ms}ms` : "—"} />
          <StatTile label="Median response time" value={summary.median_response_time_ms ? `${summary.median_response_time_ms}ms` : "—"} />
          <StatTile label="2xx / 3xx / 4xx / 5xx" value={`${summary.pct_2xx}% / ${summary.pct_3xx}% / ${summary.pct_4xx}% / ${summary.pct_5xx}%`} />
          <StatTile label="URLs first discovered" value={summary.urls_first_discovered.toLocaleString()} />
          <StatTile label="Est. wasted crawl %" value={`${summary.estimated_wasted_crawl_percentage}%`} sub="Estimate, not proven" />
          <StatTile label="Sitemap URLs never crawled" value={summary.sitemap_urls_never_crawled.toLocaleString()} />
        </div>
      )}

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Requests over time — bot vs. human</CardTitle>
          </CardHeader>
          <CardContent style={{ height: 260 }}>
            {timeseries && (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={timeseries.data}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="bot" stroke={SERIES_COLORS[0]} strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="human" stroke={SERIES_COLORS[6]} strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Requests by crawler family</CardTitle>
          </CardHeader>
          <CardContent style={{ height: 260 }}>
            {familyBreakdown && (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={familyBreakdown.data} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="key" tick={{ fontSize: 11 }} width={100} />
                  <Tooltip />
                  <Bar dataKey="count" fill={SERIES_COLORS[0]} radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Requests by crawler category</CardTitle>
          </CardHeader>
          <CardContent style={{ height: 260 }}>
            {categoryBreakdown && (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categoryBreakdown.data}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="key" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill={SERIES_COLORS[1]} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Crawl activity by hour of day</CardTitle>
          </CardHeader>
          <CardContent style={{ height: 260 }}>
            {hourBreakdown && (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={[...hourBreakdown.data].sort((a: any, b: any) => Number(a.key) - Number(b.key))}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="key" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill={SERIES_COLORS[2]} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
