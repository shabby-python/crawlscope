"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { FilterBar, toApiDateRange, useFilters } from "@/components/layout/filter-bar";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";
import { cn } from "@/lib/utils";

interface BotRow {
  name: string;
  family: string | null;
  category: string | null;
  total_requests: number;
  first_seen: string | null;
  last_seen: string | null;
  verified_count: number;
  verified_percentage: number;
  status_summary: string;
  top_paths: { path: string; requests: number }[];
  top_path_concentration_percentage: number;
  recommendation: string;
  recommendation_reason: string;
}

interface CategoryBlock {
  label: string;
  total_requests: number;
  bots: BotRow[];
}

interface KeyPage {
  path: string;
  requests: number;
  status_summary: string;
}

interface UnusualPattern {
  bot: string;
  category: string | null;
  total_requests: number;
  concentration_percentage: number;
  top_path: string | null;
  message: string;
}

interface BrokenUrl {
  path: string;
  requests: number;
  bots: string[];
}

interface InsightsResponse {
  ai_bots_active: boolean;
  total_bot_requests: number;
  ai_bot_requests: number;
  categories: Record<string, CategoryBlock>;
  key_pages_by_ai_bots: KeyPage[];
  unusual_patterns: UnusualPattern[];
  broken_urls_hit_by_ai_bots: BrokenUrl[];
  broken_urls_hit_by_any_bot: BrokenUrl[];
}

const RECOMMENDATION_STYLES: Record<string, string> = {
  keep_allowed: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400",
  monitor: "bg-amber-500/15 text-amber-600 dark:text-amber-400",
  consider_blocking: "bg-orange-500/15 text-orange-600 dark:text-orange-400",
  block: "bg-destructive/15 text-destructive",
};

const RECOMMENDATION_LABELS: Record<string, string> = {
  keep_allowed: "Keep allowed",
  monitor: "Monitor",
  consider_blocking: "Consider blocking",
  block: "Block",
};

function RecommendationBadge({ value }: { value: string }) {
  return (
    <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium", RECOMMENDATION_STYLES[value] ?? "bg-muted text-muted-foreground")}>
      {RECOMMENDATION_LABELS[value] ?? value}
    </span>
  );
}

function shortDate(iso: string | null) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function botColumns(): ColumnDef<BotRow>[] {
  return [
    { key: "name", label: "Bot", render: (r) => <span className="font-mono text-xs">{r.name}</span> },
    { key: "total_requests", label: "Requests", numeric: true, render: (r) => r.total_requests.toLocaleString() },
    { key: "first_seen", label: "First seen", render: (r) => shortDate(r.first_seen) },
    { key: "last_seen", label: "Last seen", render: (r) => shortDate(r.last_seen) },
    { key: "status_summary", label: "Status summary", render: (r) => <span className="text-xs text-muted-foreground">{r.status_summary || "—"}</span> },
    {
      key: "recommendation",
      label: "Recommendation",
      render: (r) => (
        <div className="space-y-1">
          <RecommendationBadge value={r.recommendation} />
          <p className="text-xs text-muted-foreground">{r.recommendation_reason}</p>
        </div>
      ),
    },
  ];
}

export default function InsightsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { filters, setFilters } = useFilters();
  const q = toApiDateRange(filters);

  const { data, isLoading } = useQuery({
    queryKey: ["insights", projectId, q],
    queryFn: () => apiFetch<InsightsResponse>(`/projects/${projectId}/insights`, { query: q }),
  });

  const categoryEntries = data ? Object.entries(data.categories) : [];

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-1 text-lg font-semibold">AI &amp; SEO insights</h1>
      <p className="mb-4 text-sm text-muted-foreground">
        A narrative read of who is crawling your site, what they&apos;re finding, and what to do about it.
      </p>
      <FilterBar filters={filters} onChange={setFilters} />

      {isLoading && <p className="text-sm text-muted-foreground">Analyzing crawl activity…</p>}

      {data && data.total_bot_requests === 0 && (
        <p className="rounded-lg border border-border bg-card p-6 text-sm text-muted-foreground">
          No bot/crawler activity found for the selected filters. Try widening the date range above.
        </p>
      )}

      {data && data.total_bot_requests > 0 && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-foreground">Summary</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm">
                {data.ai_bots_active ? (
                  <>
                    <strong>Yes</strong>, AI/search bots are actively accessing this site —{" "}
                    <strong>{data.ai_bot_requests.toLocaleString()}</strong> of{" "}
                    <strong>{data.total_bot_requests.toLocaleString()}</strong> total bot requests came from AI/LLM
                    crawlers.
                  </>
                ) : (
                  <>No AI/LLM crawler activity detected in this window, out of {data.total_bot_requests.toLocaleString()} total bot requests.</>
                )}
              </p>
            </CardContent>
          </Card>

          {data.key_pages_by_ai_bots.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-foreground">Key pages accessed by AI bots</CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleTable<KeyPage>
                  columns={[
                    { key: "path", label: "Page", render: (r) => <span className="font-mono text-xs">{r.path}</span> },
                    { key: "requests", label: "AI bot requests", numeric: true, render: (r) => r.requests.toLocaleString() },
                    { key: "status_summary", label: "Status notes", render: (r) => <span className="text-xs text-muted-foreground">{r.status_summary || "—"}</span> },
                  ]}
                  rows={data.key_pages_by_ai_bots}
                  initialSortKey="requests"
                />
              </CardContent>
            </Card>
          )}

          {categoryEntries.map(([key, cat]) => (
            <Card key={key}>
              <CardHeader>
                <CardTitle className="text-foreground">
                  {cat.label} <span className="ml-2 text-xs font-normal text-muted-foreground">{cat.total_requests.toLocaleString()} requests</span>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleTable<BotRow> columns={botColumns()} rows={cat.bots} initialSortKey="total_requests" />
              </CardContent>
            </Card>
          ))}

          {data.unusual_patterns.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-foreground">Unusual crawl patterns</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {data.unusual_patterns.map((p, i) => (
                  <div key={i} className="rounded-md border border-amber-500/30 bg-amber-500/5 p-3 text-sm">
                    <p className="font-medium">
                      {p.bot} — {p.total_requests.toLocaleString()} requests, {p.concentration_percentage}% on{" "}
                      <span className="font-mono text-xs">{p.top_path}</span>
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">{p.message}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {data.ai_bots_active && data.broken_urls_hit_by_ai_bots.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-foreground">Broken URLs hit by AI bots</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="mb-3 text-xs text-muted-foreground">
                  AI bots hitting 404s is a missed visibility opportunity. Add 301 redirects if an equivalent live page exists.
                </p>
                <SimpleTable<BrokenUrl>
                  columns={[
                    { key: "path", label: "Path", render: (r) => <span className="font-mono text-xs">{r.path}</span> },
                    { key: "requests", label: "404 hits", numeric: true, render: (r) => r.requests.toLocaleString() },
                    { key: "bots", label: "Bots", render: (r) => <span className="text-xs text-muted-foreground">{r.bots.join(", ")}</span> },
                  ]}
                  rows={data.broken_urls_hit_by_ai_bots}
                  initialSortKey="requests"
                />
              </CardContent>
            </Card>
          )}

          {data.broken_urls_hit_by_any_bot.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-foreground">Broken URLs hit by any bot</CardTitle>
              </CardHeader>
              <CardContent>
                <SimpleTable<BrokenUrl>
                  columns={[
                    { key: "path", label: "Path", render: (r) => <span className="font-mono text-xs">{r.path}</span> },
                    { key: "requests", label: "404 hits", numeric: true, render: (r) => r.requests.toLocaleString() },
                    { key: "bots", label: "Bots", render: (r) => <span className="text-xs text-muted-foreground">{r.bots.join(", ")}</span> },
                  ]}
                  rows={data.broken_urls_hit_by_any_bot}
                  initialSortKey="requests"
                />
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </AppShell>
  );
}
