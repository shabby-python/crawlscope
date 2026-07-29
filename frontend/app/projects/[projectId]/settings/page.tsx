"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import type { ProjectSettings } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { ProjectTabs } from "@/components/layout/project-tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function SettingsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const queryClient = useQueryClient();

  const { data: settings } = useQuery({
    queryKey: ["project-settings", projectId],
    queryFn: () => apiFetch<ProjectSettings>(`/projects/${projectId}/settings`),
  });

  const [form, setForm] = useState<ProjectSettings | null>(null);
  useEffect(() => {
    if (settings) setForm(settings);
  }, [settings]);

  const save = useMutation({
    mutationFn: () => apiFetch(`/projects/${projectId}/settings`, { method: "PATCH", body: form }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["project-settings", projectId] }),
  });

  if (!form) {
    return (
      <AppShell>
        <ProjectTabs projectId={projectId} />
        <p className="text-sm text-muted-foreground">Loading…</p>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <ProjectTabs projectId={projectId} />
      <h1 className="mb-4 text-lg font-semibold">Project settings</h1>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">URL normalization</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.force_https} onChange={(e) => setForm({ ...form, force_https: e.target.checked })} />
              Force HTTPS
            </label>
            <div className="space-y-1.5">
              <Label>www handling</Label>
              <select
                className="h-9 w-full rounded-md border border-border bg-background px-3 text-sm"
                value={form.force_www}
                onChange={(e) => setForm({ ...form, force_www: e.target.value as ProjectSettings["force_www"] })}
              >
                <option value="strip">Strip www.</option>
                <option value="force">Force www.</option>
                <option value="ignore">Leave as-is</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.strip_trailing_slash}
                onChange={(e) => setForm({ ...form, strip_trailing_slash: e.target.checked })}
              />
              Strip trailing slash
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.lowercase_host} onChange={(e) => setForm({ ...form, lowercase_host: e.target.checked })} />
              Lowercase hostname
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.sort_query_params}
                onChange={(e) => setForm({ ...form, sort_query_params: e.target.checked })}
              />
              Sort query parameters
            </label>
            <div className="space-y-1.5">
              <Label>Tracking parameters (comma-separated)</Label>
              <Input
                value={form.tracking_parameters.join(", ")}
                onChange={(e) => setForm({ ...form, tracking_parameters: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) })}
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Response-time thresholds (ms)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="space-y-1.5">
              <Label>Good</Label>
              <Input
                type="number"
                value={form.response_time_good_ms}
                onChange={(e) => setForm({ ...form, response_time_good_ms: Number(e.target.value) })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Needs attention</Label>
              <Input
                type="number"
                value={form.response_time_attention_ms}
                onChange={(e) => setForm({ ...form, response_time_attention_ms: Number(e.target.value) })}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Slow</Label>
              <Input
                type="number"
                value={form.response_time_slow_ms}
                onChange={(e) => setForm({ ...form, response_time_slow_ms: Number(e.target.value) })}
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Bot verification &amp; data retention</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.bot_verification_enabled}
                onChange={(e) => setForm({ ...form, bot_verification_enabled: e.target.checked })}
              />
              Enable bot verification (FCrDNS)
            </label>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label>DNS cache (hours)</Label>
                <Input type="number" value={form.dns_cache_hours} onChange={(e) => setForm({ ...form, dns_cache_hours: Number(e.target.value) })} />
              </div>
              <div className="space-y-1.5">
                <Label>Default date range (days)</Label>
                <Input
                  type="number"
                  value={form.default_date_range_days}
                  onChange={(e) => setForm({ ...form, default_date_range_days: Number(e.target.value) })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Raw file retention (days)</Label>
                <Input
                  type="number"
                  value={form.raw_file_retention_days}
                  onChange={(e) => setForm({ ...form, raw_file_retention_days: Number(e.target.value) })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Parsed-event retention (days)</Label>
                <Input
                  type="number"
                  value={form.parsed_event_retention_days}
                  onChange={(e) => setForm({ ...form, parsed_event_retention_days: Number(e.target.value) })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Export retention (days)</Label>
                <Input
                  type="number"
                  value={form.export_retention_days}
                  onChange={(e) => setForm({ ...form, export_retention_days: Number(e.target.value) })}
                />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-foreground">Crawl-waste rule weights</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {Object.entries(form.crawl_waste_rules).map(([key, value]) => (
              <div key={key} className="flex items-center justify-between gap-3">
                <Label className="text-xs font-normal capitalize">{key.replace(/_/g, " ")}</Label>
                <Input
                  type="number"
                  step="0.1"
                  className="w-24"
                  value={value}
                  onChange={(e) =>
                    setForm({ ...form, crawl_waste_rules: { ...form.crawl_waste_rules, [key]: Number(e.target.value) } })
                  }
                />
              </div>
            ))}
            <p className="pt-1 text-xs text-muted-foreground">0 = ignore this category entirely, 1 = count it fully.</p>
          </CardContent>
        </Card>
      </div>

      <div className="mt-6">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save settings"}
        </Button>
        {save.isSuccess && <span className="ml-3 text-sm text-emerald-600">Saved.</span>}
      </div>
    </AppShell>
  );
}
