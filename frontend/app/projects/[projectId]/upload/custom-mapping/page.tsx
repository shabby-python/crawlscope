"use client";

import { useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiFetch, ApiError } from "@/lib/api-client";
import type { UploadFileSummary } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const FIELDS = [
  { key: "client_ip", label: "Client IP position", required: true },
  { key: "timestamp", label: "Timestamp position", required: true },
  { key: "http_method", label: "HTTP method position" },
  { key: "url", label: "URL / path position", required: true },
  { key: "status_code", label: "Status code position" },
  { key: "response_bytes", label: "Response size position" },
  { key: "referrer", label: "Referrer position" },
  { key: "user_agent", label: "User agent position" },
  { key: "response_time_ms", label: "Response time position" },
  { key: "hostname", label: "Hostname position" },
];

interface ParsedPreviewRow {
  client_ip: string;
  timestamp_utc: string | null;
  raw_path: string;
  status_code: number | null;
  user_agent: string | null;
}

export default function CustomMappingPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const uploadFileId = searchParams.get("uploadFileId");

  const { data: uploadFile } = useQuery({
    queryKey: ["upload-file", uploadFileId],
    queryFn: () => apiFetch<UploadFileSummary>(`/upload-files/${uploadFileId}`),
    enabled: !!uploadFileId,
  });

  const [name, setName] = useState("Custom format");
  const [delimiter, setDelimiter] = useState(" ");
  const [timestampFormat, setTimestampFormat] = useState("%d/%b/%Y:%H:%M:%S %z");
  const [positions, setPositions] = useState<Record<string, string>>({});
  const [preview, setPreview] = useState<{ parsed: ParsedPreviewRow[]; errors: { line_number: number; reason: string }[] } | null>(
    null
  );
  const [error, setError] = useState<string | null>(null);

  const sampleLines = uploadFile?.detection_sample ?? [];

  function fieldPositions() {
    const out: Record<string, number> = {};
    for (const f of FIELDS) {
      const v = positions[f.key];
      if (v !== undefined && v !== "") out[f.key] = parseInt(v, 10);
    }
    return out;
  }

  const testMapping = useMutation({
    mutationFn: () =>
      apiFetch<{ parsed: ParsedPreviewRow[]; errors: { line_number: number; reason: string }[] }>(
        "/custom-mappings/test",
        {
          method: "POST",
          body: {
            sample_lines: sampleLines,
            delimiter,
            timestamp_format: timestampFormat,
            field_positions: fieldPositions(),
          },
        }
      ),
    onSuccess: (data) => setPreview(data),
  });

  const saveAndStart = useMutation({
    mutationFn: async () => {
      const mapping = await apiFetch<{ id: string }>(`/projects/${projectId}/custom-mappings`, {
        method: "POST",
        body: { name, delimiter, timestamp_format: timestampFormat, field_positions: fieldPositions() },
      });
      await apiFetch(`/upload-files/${uploadFileId}/confirm-format`, {
        method: "POST",
        body: { custom_mapping_id: mapping.id },
      });
    },
    onSuccess: () => router.push(`/projects/${projectId}/upload`),
    onError: (err) => setError(err instanceof ApiError ? err.message : "Could not save mapping."),
  });

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="text-lg font-semibold">Custom log format mapping</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        Define how to read {uploadFile?.original_filename ?? "this file"} field by field, test it against a sample,
        then save it for reuse on future uploads in this project.
      </p>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Mapping definition</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="mappingName">Mapping name</Label>
              <Input id="mappingName" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="delimiter">Field delimiter</Label>
                <Input id="delimiter" value={delimiter} onChange={(e) => setDelimiter(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="tsFormat">Timestamp format</Label>
                <Input
                  id="tsFormat"
                  value={timestampFormat}
                  onChange={(e) => setTimestampFormat(e.target.value)}
                  placeholder="%d/%b/%Y:%H:%M:%S %z, or epoch / epoch_ms"
                />
              </div>
            </div>
            <p className="text-xs text-muted-foreground">
              Positions are 0-indexed after splitting each line by the delimiter above.
            </p>
            <div className="grid grid-cols-2 gap-3">
              {FIELDS.map((f) => (
                <div key={f.key} className="space-y-1.5">
                  <Label htmlFor={f.key}>
                    {f.label}
                    {f.required && " *"}
                  </Label>
                  <Input
                    id={f.key}
                    type="number"
                    min={0}
                    value={positions[f.key] ?? ""}
                    onChange={(e) => setPositions({ ...positions, [f.key]: e.target.value })}
                  />
                </div>
              ))}
            </div>
            <div className="flex gap-2 pt-2">
              <Button variant="outline" onClick={() => testMapping.mutate()} disabled={testMapping.isPending || !sampleLines.length}>
                {testMapping.isPending ? "Testing…" : "Test mapping"}
              </Button>
              <Button onClick={() => saveAndStart.mutate()} disabled={saveAndStart.isPending}>
                {saveAndStart.isPending ? "Saving…" : "Save mapping & start processing"}
              </Button>
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Preview ({sampleLines.length} lines)</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="max-h-48 overflow-auto rounded-md border border-border bg-muted/30 p-2 font-mono text-[11px] leading-relaxed">
              {sampleLines.map((line, i) => (
                <div key={i} className="truncate">
                  {line}
                </div>
              ))}
            </div>

            {preview && (
              <div className="mt-4 space-y-2">
                <p className="text-xs font-medium text-muted-foreground">
                  {preview.parsed.length} parsed, {preview.errors.length} errors
                </p>
                <div className="max-h-64 overflow-auto rounded-md border border-border">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-border text-left text-muted-foreground">
                        <th className="p-1.5">IP</th>
                        <th className="p-1.5">Timestamp</th>
                        <th className="p-1.5">Path</th>
                        <th className="p-1.5">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {preview.parsed.slice(0, 20).map((row, i) => (
                        <tr key={i} className="border-b border-border/50">
                          <td className="p-1.5 font-mono">{row.client_ip}</td>
                          <td className="p-1.5 font-mono">{row.timestamp_utc ?? "—"}</td>
                          <td className="p-1.5 font-mono">{row.raw_path}</td>
                          <td className="p-1.5">{row.status_code ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {preview.errors.length > 0 && (
                  <ul className="text-xs text-destructive">
                    {preview.errors.slice(0, 5).map((e, i) => (
                      <li key={i}>
                        Line {e.line_number}: {e.reason}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
