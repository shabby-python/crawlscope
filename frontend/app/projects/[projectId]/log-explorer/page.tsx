"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

interface LogEventRow {
  id: string;
  timestamp_utc: string | null;
  client_ip: string;
  crawler_name: string | null;
  crawler_category: string | null;
  bot_verification_status: string;
  http_method: string | null;
  normalized_url: string;
  status_code: number | null;
  response_time_ms: number | null;
  user_agent: string | null;
}

export default function LogExplorerPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const [urlSearch, setUrlSearch] = useState("");
  const [ipSearch, setIpSearch] = useState("");
  const [regexMode, setRegexMode] = useState(false);
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const pageSize = 50;

  const { data, isLoading } = useQuery({
    queryKey: ["log-events", projectId, urlSearch, ipSearch, regexMode, page],
    queryFn: () =>
      apiFetch<{ data: LogEventRow[]; meta: { total: number } }>(`/projects/${projectId}/log-events`, {
        query: {
          page,
          page_size: pageSize,
          ...(urlSearch ? (regexMode ? { url_regex: urlSearch } : { url_search: urlSearch }) : {}),
          ...(ipSearch ? { client_ip: ipSearch } : {}),
        },
      }),
  });

  const { data: detail } = useQuery({
    queryKey: ["log-event-detail", selectedId],
    queryFn: () => apiFetch<any>(`/log-events/${selectedId}`),
    enabled: !!selectedId,
  });

  const totalPages = data ? Math.max(1, Math.ceil(data.meta.total / pageSize)) : 1;

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Log explorer</h1>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Input
          placeholder={regexMode ? "URL regex, e.g. ^/blog/.*" : "Search URL (substring)"}
          value={urlSearch}
          onChange={(e) => {
            setUrlSearch(e.target.value);
            setPage(1);
          }}
          className="w-64"
        />
        <label className="flex items-center gap-1 text-xs text-muted-foreground">
          <input type="checkbox" checked={regexMode} onChange={(e) => setRegexMode(e.target.checked)} />
          Regex
        </label>
        <Input
          placeholder="Search IP"
          value={ipSearch}
          onChange={(e) => {
            setIpSearch(e.target.value);
            setPage(1);
          }}
          className="w-40"
        />
        <span className="text-xs text-muted-foreground">{data?.meta.total.toLocaleString() ?? "…"} matching requests</span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full text-xs">
            <thead className="bg-muted/40 text-left text-muted-foreground">
              <tr>
                <th className="p-2">Time</th>
                <th className="p-2">IP</th>
                <th className="p-2">Crawler</th>
                <th className="p-2">Verified</th>
                <th className="p-2">Method</th>
                <th className="p-2">URL</th>
                <th className="p-2">Status</th>
                <th className="p-2">RT (ms)</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={8} className="p-6 text-center text-muted-foreground">
                    Loading…
                  </td>
                </tr>
              )}
              {data?.data.map((row) => (
                <tr
                  key={row.id}
                  className={`cursor-pointer border-t border-border hover:bg-muted/20 ${selectedId === row.id ? "bg-primary/5" : ""}`}
                  onClick={() => setSelectedId(row.id)}
                >
                  <td className="p-2 whitespace-nowrap">{row.timestamp_utc ? new Date(row.timestamp_utc).toLocaleString() : "—"}</td>
                  <td className="p-2 font-mono">{row.client_ip}</td>
                  <td className="p-2">{row.crawler_name ?? "—"}</td>
                  <td className="p-2">{row.bot_verification_status}</td>
                  <td className="p-2">{row.http_method}</td>
                  <td className="p-2 max-w-xs truncate font-mono" title={row.normalized_url}>
                    {row.normalized_url}
                  </td>
                  <td className="p-2">{row.status_code ?? "—"}</td>
                  <td className="p-2">{row.response_time_ms ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex items-center justify-between border-t border-border p-2 text-xs">
            <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              Previous
            </Button>
            <span>
              Page {page} of {totalPages}
            </span>
            <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>
              Next
            </Button>
          </div>
        </div>

        <div className="rounded-lg border border-border p-3 text-xs">
          <h2 className="mb-2 font-medium">Raw event detail</h2>
          {!selectedId && <p className="text-muted-foreground">Click a row to inspect it.</p>}
          {detail && (
            <dl className="space-y-1.5">
              {Object.entries(detail).map(([k, v]) => (
                <div key={k}>
                  <dt className="text-muted-foreground">{k}</dt>
                  <dd className="break-all font-mono">{v === null ? "—" : String(v)}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      </div>
    </AppShell>
  );
}
