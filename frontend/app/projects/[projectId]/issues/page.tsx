"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

interface Issue {
  id: string;
  issue_type: string;
  severity: string;
  confidence: string;
  title: string;
  description: string;
  why_it_matters: string;
  recommended_action: string;
  affected_url_count: number;
  estimated_requests_affected: number;
  first_detected_at: string | null;
  last_detected_at: string | null;
  status: string;
  user_notes: string | null;
}

const SEVERITY_STYLES: Record<string, string> = {
  critical: "border-l-4 border-l-destructive",
  high: "border-l-4 border-l-orange-500",
  medium: "border-l-4 border-l-amber-500",
  low: "border-l-4 border-l-muted-foreground",
  informational: "border-l-4 border-l-primary",
};

export default function IssuesPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("open");

  const { data: issues, isLoading } = useQuery({
    queryKey: ["issues", projectId, statusFilter],
    queryFn: () => apiFetch<Issue[]>(`/projects/${projectId}/issues`, { query: { status: statusFilter || undefined } }),
  });

  const updateStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => apiFetch(`/issues/${id}`, { method: "PATCH", body: { status } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["issues", projectId] }),
  });

  const recompute = useMutation({
    mutationFn: () => apiFetch(`/projects/${projectId}/issues/recompute`, { method: "POST" }),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-lg font-semibold">Issues</h1>
        <Button variant="outline" onClick={() => recompute.mutate()} disabled={recompute.isPending}>
          {recompute.isPending ? "Scheduling…" : "Recompute now"}
        </Button>
      </div>

      <div className="mb-4 flex gap-1">
        {["open", "investigating", "resolved", "ignored", ""].map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={`rounded-md px-3 py-1.5 text-xs capitalize ${statusFilter === s ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"}`}
          >
            {s || "All"}
          </button>
        ))}
      </div>

      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {issues?.length === 0 && <p className="text-sm text-muted-foreground">No issues found for this filter.</p>}

      <div className="space-y-3">
        {issues?.map((issue) => (
          <Card key={issue.id} className={SEVERITY_STYLES[issue.severity]}>
            <CardContent className="pt-4">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <div className="mb-1 flex items-center gap-2 text-xs">
                    <span className="rounded-full bg-muted px-2 py-0.5 font-medium uppercase">{issue.severity}</span>
                    <span className="text-muted-foreground">confidence: {issue.confidence}</span>
                  </div>
                  <h3 className="font-medium">{issue.title}</h3>
                  <p className="mt-1 text-sm text-muted-foreground">{issue.description}</p>
                  <p className="mt-2 text-xs"><strong>Why it matters:</strong> {issue.why_it_matters}</p>
                  <p className="mt-1 text-xs"><strong>Recommended action:</strong> {issue.recommended_action}</p>
                  <p className="mt-2 text-xs text-muted-foreground">
                    {issue.affected_url_count > 0 && `${issue.affected_url_count} URLs affected · `}
                    {issue.estimated_requests_affected > 0 && `~${issue.estimated_requests_affected.toLocaleString()} requests · `}
                    last detected {issue.last_detected_at ? new Date(issue.last_detected_at).toLocaleDateString() : "—"}
                  </p>
                </div>
                <select
                  className="h-8 shrink-0 rounded-md border border-border bg-background px-2 text-xs"
                  value={issue.status}
                  onChange={(e) => updateStatus.mutate({ id: issue.id, status: e.target.value })}
                >
                  <option value="open">Open</option>
                  <option value="investigating">Investigating</option>
                  <option value="resolved">Resolved</option>
                  <option value="ignored">Ignored</option>
                </select>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </AppShell>
  );
}
