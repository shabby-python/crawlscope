"use client";

import { useRef, useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";

interface SitemapImportRow {
  id: string;
  source_url: string | null;
  source_type: string;
  is_index: boolean;
  status: string;
  total_urls: number;
  created_at: string;
}

interface SitemapUrlRow {
  normalized_url: string;
  last_crawled_at: string | null;
  crawl_count: number;
  most_frequent_crawler: string | null;
  last_status_code: number | null;
}

const urlCols: ColumnDef<SitemapUrlRow>[] = [
  { key: "normalized_url", label: "URL" },
  { key: "crawl_count", label: "Crawl count", numeric: true },
  { key: "most_frequent_crawler", label: "Top crawler", render: (r) => r.most_frequent_crawler ?? "—" },
  { key: "last_status_code", label: "Last status", render: (r) => r.last_status_code ?? "—" },
  { key: "last_crawled_at", label: "Last crawled", render: (r) => (r.last_crawled_at ? new Date(r.last_crawled_at).toLocaleDateString() : "Never") },
];

export default function SitemapsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();
  const [sitemapUrl, setSitemapUrl] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const { data: imports } = useQuery({
    queryKey: ["sitemap-imports", projectId],
    queryFn: () => apiFetch<SitemapImportRow[]>(`/projects/${projectId}/sitemaps`),
  });

  const { data: comparison } = useQuery({
    queryKey: ["sitemap-comparison", projectId],
    queryFn: () => apiFetch<any>(`/projects/${projectId}/sitemaps/comparison`),
  });

  const fetchSitemap = useMutation({
    mutationFn: () => apiFetch(`/projects/${projectId}/sitemaps/fetch`, { method: "POST", query: { url: sitemapUrl } }),
    onSuccess: () => {
      setSitemapUrl("");
      queryClient.invalidateQueries({ queryKey: ["sitemap-imports", projectId] });
    },
  });

  const uploadSitemap = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch(`/projects/${projectId}/sitemaps/upload`, { method: "POST", body: fd, isFormData: true });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sitemap-imports", projectId] });
      queryClient.invalidateQueries({ queryKey: ["sitemap-comparison", projectId] });
    },
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Sitemaps</h1>

      <div className="mb-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Import from URL</CardTitle>
          </CardHeader>
          <CardContent className="flex gap-2">
            <Input placeholder="https://example.com/sitemap.xml" value={sitemapUrl} onChange={(e) => setSitemapUrl(e.target.value)} />
            <Button onClick={() => fetchSitemap.mutate()} disabled={!sitemapUrl || fetchSitemap.isPending}>
              {fetchSitemap.isPending ? "Scheduling…" : "Import"}
            </Button>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Upload sitemap file</CardTitle>
          </CardHeader>
          <CardContent>
            <input
              ref={fileRef}
              type="file"
              accept=".xml"
              className="hidden"
              onChange={(e) => e.target.files?.[0] && uploadSitemap.mutate(e.target.files[0])}
            />
            <Button variant="outline" onClick={() => fileRef.current?.click()} disabled={uploadSitemap.isPending}>
              {uploadSitemap.isPending ? "Uploading…" : "Choose sitemap.xml"}
            </Button>
          </CardContent>
        </Card>
      </div>

      {imports && imports.length > 0 && (
        <div className="mb-6 overflow-x-auto rounded-lg border border-border">
          <table className="w-full text-sm">
            <thead className="bg-muted/40 text-left text-xs text-muted-foreground">
              <tr>
                <th className="p-3">Source</th>
                <th className="p-3">Status</th>
                <th className="p-3 text-right">URLs</th>
                <th className="p-3">Imported</th>
              </tr>
            </thead>
            <tbody>
              {imports.map((imp) => (
                <tr key={imp.id} className="border-t border-border">
                  <td className="p-3 font-mono text-xs">{imp.source_url ?? "(uploaded file)"}</td>
                  <td className="p-3">{imp.status}</td>
                  <td className="p-3 text-right">{imp.total_urls}</td>
                  <td className="p-3 text-xs text-muted-foreground">{new Date(imp.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {comparison && (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg border border-border bg-card p-3">
              <div className="text-xs text-muted-foreground">Total sitemap URLs</div>
              <div className="text-xl font-semibold">{comparison.total_sitemap_urls}</div>
            </div>
            <div className="rounded-lg border border-border bg-card p-3">
              <div className="text-xs text-muted-foreground">Crawled</div>
              <div className="text-xl font-semibold">{comparison.crawled_count}</div>
            </div>
            <div className="rounded-lg border border-border bg-card p-3">
              <div className="text-xs text-muted-foreground">Never crawled</div>
              <div className="text-xl font-semibold">{comparison.never_crawled_count}</div>
            </div>
            <div className="rounded-lg border border-border bg-card p-3">
              <div className="text-xs text-muted-foreground">Returning errors</div>
              <div className="text-xl font-semibold">{comparison.error_count}</div>
            </div>
          </div>

          <h2 className="mb-2 text-sm font-medium">Sitemap URLs never crawled</h2>
          <SimpleTable columns={urlCols} rows={comparison.never_crawled} emptyMessage="All sitemap URLs have been crawled." />

          <h2 className="mb-2 mt-6 text-sm font-medium">Sitemap URLs returning errors</h2>
          <SimpleTable columns={urlCols} rows={comparison.returning_errors} emptyMessage="No sitemap URLs are returning errors." />
        </>
      )}
    </AppShell>
  );
}
