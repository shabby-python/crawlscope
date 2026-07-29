"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import type { Project } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const NAV_ITEMS = [
  { href: "upload", label: "Upload logs", desc: "Upload access log files for parsing" },
  { href: "dashboard", label: "Dashboard", desc: "Crawl activity overview" },
  { href: "log-explorer", label: "Log explorer", desc: "Search and filter raw crawler requests" },
  { href: "crawlers", label: "Crawlers", desc: "Traffic and errors by crawler" },
  { href: "verification", label: "Bot verification", desc: "Confirmed vs. spoofed crawler traffic" },
  { href: "urls", label: "URLs", desc: "Per-URL crawl reports" },
  { href: "directories", label: "Directories", desc: "Crawl activity by directory" },
  { href: "crawl-waste", label: "Crawl waste", desc: "Estimated wasted crawl budget" },
  { href: "status-codes", label: "Status codes", desc: "Redirects and errors seen by crawlers" },
  { href: "response-times", label: "Response times", desc: "Server performance for crawler requests" },
  { href: "query-parameters", label: "Query parameters", desc: "Parameter-driven crawl activity" },
  { href: "sitemaps", label: "Sitemaps", desc: "Sitemap coverage vs. crawl activity" },
  { href: "robots", label: "Robots.txt", desc: "Rules vs. observed crawler requests" },
  { href: "issues", label: "Issues", desc: "Prioritized SEO findings" },
  { href: "exports", label: "Exports", desc: "CSV export history" },
  { href: "settings", label: "Settings", desc: "Normalization, thresholds, retention" },
];

export default function ProjectOverviewPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { data: project, isLoading } = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => apiFetch<Project>(`/projects/${projectId}`),
  });

  return (
    <AppShell>
      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {project && (
        <>
          <Link
            href={`/organizations/${project.organization_id}`}
            className="text-xs text-muted-foreground hover:underline"
          >
            ← All projects
          </Link>
          <h1 className="mt-2 text-lg font-semibold">{project.name}</h1>
          <p className="text-sm text-muted-foreground">
            {project.preferred_protocol}://{project.domain}
          </p>
        </>
      )}

      <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {NAV_ITEMS.map((item) => (
          <Link key={item.href} href={`/projects/${projectId}/${item.href}`}>
            <Card className="h-full transition-colors hover:border-primary">
              <CardHeader>
                <CardTitle className="text-base font-medium text-foreground">{item.label}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">{item.desc}</CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </AppShell>
  );
}
