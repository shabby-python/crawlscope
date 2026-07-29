"use client";

import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { SimpleTable, type ColumnDef } from "@/components/ui/simple-table";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status-badge";

interface VerificationRow {
  id: string;
  client_ip: string;
  claimed_crawler_name: string;
  status: string;
  reverse_dns_hostname: string | null;
  forward_dns_confirmed: boolean | null;
  checked_at: string | null;
  error_detail: string | null;
}

const columns: ColumnDef<VerificationRow>[] = [
  { key: "claimed_crawler_name", label: "Claimed bot" },
  { key: "client_ip", label: "IP" },
  {
    key: "status",
    label: "Result",
    render: (r) => (
      <span
        className={
          r.status === "verified"
            ? "text-emerald-600 dark:text-emerald-400"
            : r.status === "failed"
              ? "text-destructive"
              : "text-muted-foreground"
        }
      >
        {r.status}
      </span>
    ),
  },
  { key: "reverse_dns_hostname", label: "Reverse DNS hostname", render: (r) => r.reverse_dns_hostname ?? "—" },
  { key: "checked_at", label: "Checked at", render: (r) => (r.checked_at ? new Date(r.checked_at).toLocaleString() : "—") },
  { key: "error_detail", label: "Detail", render: (r) => r.error_detail ?? "—" },
];

export default function VerificationPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();

  const { data: summary } = useQuery({
    queryKey: ["verification-summary", projectId],
    queryFn: () => apiFetch<Record<string, number>>(`/projects/${projectId}/verification/summary`),
  });

  const { data: rows, isLoading } = useQuery({
    queryKey: ["verification-list", projectId],
    queryFn: () => apiFetch<VerificationRow[]>(`/projects/${projectId}/verification`),
  });

  const runVerification = useMutation({
    mutationFn: () => apiFetch(`/projects/${projectId}/verification/run`, { method: "POST" }),
    onSuccess: () => {
      setTimeout(() => {
        queryClient.invalidateQueries({ queryKey: ["verification-list", projectId] });
        queryClient.invalidateQueries({ queryKey: ["verification-summary", projectId] });
      }, 3000);
    },
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-lg font-semibold">Bot verification</h1>
        <Button onClick={() => runVerification.mutate()} disabled={runVerification.isPending}>
          {runVerification.isPending ? "Running…" : "Run verification now"}
        </Button>
      </div>
      <p className="mb-4 text-sm text-muted-foreground">
        Forward-confirmed reverse DNS (FCrDNS) results for crawlers that claim to be Googlebot, Bingbot, and other
        verification-supported bots. A &quot;failed&quot; result means the IP does not genuinely belong to the claimed crawler.
      </p>

      {summary && (
        <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-5">
          {["verified", "failed", "pending", "not_applicable", "lookup_error"].map((s) => (
            <div key={s} className="rounded-lg border border-border bg-card p-3">
              <div className="text-xs text-muted-foreground">{s}</div>
              <div className="text-xl font-semibold">{(summary[s] ?? 0).toLocaleString()}</div>
            </div>
          ))}
        </div>
      )}

      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {rows && <SimpleTable columns={columns} rows={rows} initialSortKey="checked_at" emptyMessage="No verification results yet." />}
    </AppShell>
  );
}
