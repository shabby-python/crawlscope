"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { apiFetch } from "@/lib/api-client";
import { getLastProjectId } from "@/lib/last-project";
import type { Organization, Project } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

// The app opens straight on the Upload screen. Organizations and projects
// still exist in the backend, but are picked automatically: the last project
// used in this browser, else the newest one. Only when none exists yet does
// the user see a single "website domain" field to create one.
async function findDefaultProject(): Promise<Project | null> {
  const orgs = await apiFetch<Organization[]>("/organizations");
  const lists = await Promise.all(
    orgs.map((o) => apiFetch<Project[]>("/projects", { query: { organization_id: o.id } })),
  );
  const projects = lists.flat();
  if (projects.length === 0) return null;
  const last = getLastProjectId();
  return (
    projects.find((p) => p.id === last) ??
    [...projects].sort((a, b) => b.created_at.localeCompare(a.created_at))[0] ??
    null
  );
}

async function createDefaultProject(domain: string): Promise<Project> {
  const orgs = await apiFetch<Organization[]>("/organizations");
  const org =
    orgs[0] ?? (await apiFetch<Organization>("/organizations", { method: "POST", body: { name: "My workspace" } }));
  return apiFetch<Project>("/projects", {
    method: "POST",
    body: { organization_id: org.id, name: domain, domain, preferred_protocol: "https", timezone: "UTC" },
  });
}

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [needsProject, setNeedsProject] = useState(false);
  const [domain, setDomain] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (loading || !user) return;
    findDefaultProject()
      .then((p) => (p ? router.replace(`/projects/${p.id}/upload`) : setNeedsProject(true)))
      .catch(() => setError("Could not load your workspace. Please refresh the page."));
  }, [user, loading, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const clean = domain.trim().replace(/^https?:\/\//, "").replace(/\/.*$/, "");
    if (!clean) return;
    setBusy(true);
    setError(null);
    try {
      const project = await createDefaultProject(clean);
      router.replace(`/projects/${project.id}/upload`);
    } catch {
      setError("Could not set up the site. Please check the domain and try again.");
      setBusy(false);
    }
  }

  if (!needsProject) {
    return (
      <div className="flex h-screen items-center justify-center text-sm text-muted-foreground">
        {error ?? "Loading CrawlScope…"}
      </div>
    );
  }

  return (
    <AppShell>
      <Card className="mx-auto mt-10 max-w-md">
        <CardHeader>
          <CardTitle className="text-foreground">Which website are these logs from?</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="flex items-end gap-2">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="domain">Website domain</Label>
              <Input
                id="domain"
                required
                placeholder="example.com"
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={busy}>
              {busy ? "Setting up…" : "Continue"}
            </Button>
          </form>
          {error && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              {error}
            </p>
          )}
        </CardContent>
      </Card>
    </AppShell>
  );
}
