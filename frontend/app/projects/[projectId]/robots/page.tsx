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

interface BlockedRow {
  path: string;
  crawler_name: string | null;
  hits: number;
  last_seen: string | null;
}

const columns: ColumnDef<BlockedRow>[] = [
  { key: "path", label: "Path" },
  { key: "crawler_name", label: "Crawler", render: (r) => r.crawler_name ?? "—" },
  { key: "hits", label: "Hits", numeric: true },
  { key: "last_seen", label: "Last seen", render: (r) => (r.last_seen ? new Date(r.last_seen).toLocaleDateString() : "—") },
];

export default function RobotsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();
  const [robotsUrl, setRobotsUrl] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const { data: imports } = useQuery({
    queryKey: ["robots-imports", projectId],
    queryFn: () => apiFetch<any[]>(`/projects/${projectId}/robots`),
  });

  const { data: issues } = useQuery({
    queryKey: ["robots-issues", projectId],
    queryFn: () => apiFetch<{ note: string; blocked_requests: BlockedRow[] }>(`/projects/${projectId}/robots/issues`),
  });

  const fetchRobots = useMutation({
    mutationFn: () => apiFetch(`/projects/${projectId}/robots/fetch`, { method: "POST", query: { url: robotsUrl } }),
    onSuccess: () => {
      setRobotsUrl("");
      queryClient.invalidateQueries({ queryKey: ["robots-imports", projectId] });
      queryClient.invalidateQueries({ queryKey: ["robots-issues", projectId] });
    },
  });

  const uploadRobots = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch(`/projects/${projectId}/robots/upload`, { method: "POST", body: fd, isFormData: true });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["robots-imports", projectId] });
      queryClient.invalidateQueries({ queryKey: ["robots-issues", projectId] });
    },
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Robots.txt</h1>

      <div className="mb-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Import from URL</CardTitle>
          </CardHeader>
          <CardContent className="flex gap-2">
            <Input placeholder="https://example.com/robots.txt" value={robotsUrl} onChange={(e) => setRobotsUrl(e.target.value)} />
            <Button onClick={() => fetchRobots.mutate()} disabled={!robotsUrl || fetchRobots.isPending}>
              {fetchRobots.isPending ? "Importing…" : "Import"}
            </Button>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Upload robots.txt</CardTitle>
          </CardHeader>
          <CardContent>
            <input
              ref={fileRef}
              type="file"
              accept=".txt"
              className="hidden"
              onChange={(e) => e.target.files?.[0] && uploadRobots.mutate(e.target.files[0])}
            />
            <Button variant="outline" onClick={() => fileRef.current?.click()} disabled={uploadRobots.isPending}>
              {uploadRobots.isPending ? "Uploading…" : "Choose robots.txt"}
            </Button>
          </CardContent>
        </Card>
      </div>

      {imports && imports.length > 0 && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle className="text-foreground">Parsed rules (latest import)</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="max-h-64 overflow-auto rounded-md bg-muted/30 p-3 text-xs">
              {JSON.stringify(imports[0].parsed_rules, null, 2)}
            </pre>
          </CardContent>
        </Card>
      )}

      <h2 className="mb-2 text-sm font-medium">Crawler requests to disallowed paths</h2>
      {issues && <p className="mb-2 text-xs text-muted-foreground">{issues.note}</p>}
      {issues && <SimpleTable columns={columns} rows={issues.blocked_requests} initialSortKey="hits" emptyMessage="No disallowed-path requests found." />}
    </AppShell>
  );
}
