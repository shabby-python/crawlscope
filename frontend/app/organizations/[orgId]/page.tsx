"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import type { Project } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const TIMEZONES = ["UTC", "America/New_York", "America/Los_Angeles", "Europe/London", "Asia/Kolkata"];

export default function OrganizationProjectsPage() {
  const { orgId } = useParams<{ orgId: string }>();
  const queryClient = useQueryClient();

  const { data: projects, isLoading } = useQuery({
    queryKey: ["projects", orgId],
    queryFn: () => apiFetch<Project[]>("/projects", { query: { organization_id: orgId } }),
  });

  const [form, setForm] = useState({
    name: "",
    domain: "",
    preferred_protocol: "https",
    preferred_hostname: "",
    timezone: "UTC",
    sitemap_url: "",
    robots_txt_url: "",
  });

  const createProject = useMutation({
    mutationFn: () =>
      apiFetch<Project>("/projects", {
        method: "POST",
        body: {
          organization_id: orgId,
          name: form.name,
          domain: form.domain,
          preferred_protocol: form.preferred_protocol,
          preferred_hostname: form.preferred_hostname || null,
          timezone: form.timezone,
          sitemap_url: form.sitemap_url || null,
          robots_txt_url: form.robots_txt_url || null,
        },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects", orgId] });
      setForm({ ...form, name: "", domain: "", sitemap_url: "", robots_txt_url: "" });
    },
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (form.name.trim() && form.domain.trim()) createProject.mutate();
  }

  return (
    <AppShell>
      <Link href="/organizations" className="text-xs text-muted-foreground hover:underline">
        ← All organizations
      </Link>
      <h1 className="mt-2 text-lg font-semibold">Projects</h1>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
        {projects?.length === 0 && !isLoading && (
          <p className="text-sm text-muted-foreground">No projects yet — create one below.</p>
        )}
        {projects?.map((p) => (
          <Link key={p.id} href={`/projects/${p.id}`}>
            <Card className="transition-colors hover:border-primary">
              <CardHeader>
                <CardTitle className="text-base font-medium text-foreground">{p.name}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {p.preferred_protocol}://{p.domain}
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>

      <Card className="mt-8 max-w-lg">
        <CardHeader>
          <CardTitle className="text-foreground">Create project</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="name">Project name</Label>
              <Input
                id="name"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="domain">Website domain</Label>
              <Input
                id="domain"
                required
                placeholder="example.com"
                value={form.domain}
                onChange={(e) => setForm({ ...form, domain: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="protocol">Preferred protocol</Label>
                <select
                  id="protocol"
                  className="h-9 w-full rounded-md border border-border bg-background px-3 text-sm"
                  value={form.preferred_protocol}
                  onChange={(e) => setForm({ ...form, preferred_protocol: e.target.value })}
                >
                  <option value="https">https</option>
                  <option value="http">http</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="timezone">Timezone</Label>
                <select
                  id="timezone"
                  className="h-9 w-full rounded-md border border-border bg-background px-3 text-sm"
                  value={form.timezone}
                  onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                >
                  {TIMEZONES.map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="hostname">Preferred hostname (optional)</Label>
              <Input
                id="hostname"
                placeholder="www.example.com"
                value={form.preferred_hostname}
                onChange={(e) => setForm({ ...form, preferred_hostname: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sitemap">Sitemap URL (optional)</Label>
              <Input
                id="sitemap"
                placeholder="https://example.com/sitemap.xml"
                value={form.sitemap_url}
                onChange={(e) => setForm({ ...form, sitemap_url: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="robots">robots.txt URL (optional)</Label>
              <Input
                id="robots"
                placeholder="https://example.com/robots.txt"
                value={form.robots_txt_url}
                onChange={(e) => setForm({ ...form, robots_txt_url: e.target.value })}
              />
            </div>
            <Button type="submit" disabled={createProject.isPending}>
              {createProject.isPending ? "Creating…" : "Create project"}
            </Button>
            {createProject.isError && (
              <p role="alert" className="text-sm text-destructive">
                Could not create project. Please try again.
              </p>
            )}
          </form>
        </CardContent>
      </Card>
    </AppShell>
  );
}
