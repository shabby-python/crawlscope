"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import type { Organization } from "@/types";
import { AppShell } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function OrganizationsPage() {
  const queryClient = useQueryClient();
  const { data: organizations, isLoading } = useQuery({
    queryKey: ["organizations"],
    queryFn: () => apiFetch<Organization[]>("/organizations"),
  });
  const [name, setName] = useState("");

  const createOrg = useMutation({
    mutationFn: (orgName: string) =>
      apiFetch<Organization>("/organizations", { method: "POST", body: { name: orgName } }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      setName("");
    },
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (name.trim()) createOrg.mutate(name.trim());
  }

  return (
    <AppShell>
      <h1 className="text-lg font-semibold">Your organizations</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        Organizations group projects and members. Pick one to see its projects, or create a new one.
      </p>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
        {organizations?.length === 0 && !isLoading && (
          <p className="text-sm text-muted-foreground">No organizations yet — create your first one below.</p>
        )}
        {organizations?.map((org) => (
          <Link key={org.id} href={`/organizations/${org.id}`}>
            <Card className="transition-colors hover:border-primary">
              <CardHeader>
                <CardTitle className="text-base font-medium text-foreground">{org.name}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">Role: {org.role}</CardContent>
            </Card>
          </Link>
        ))}
      </div>

      <Card className="mt-8 max-w-md">
        <CardHeader>
          <CardTitle className="text-foreground">Create organization</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="flex items-end gap-2">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="orgName">Name</Label>
              <Input id="orgName" value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <Button type="submit" disabled={createOrg.isPending}>
              {createOrg.isPending ? "Creating…" : "Create"}
            </Button>
          </form>
          {createOrg.isError && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              Could not create organization. Please try again.
            </p>
          )}
        </CardContent>
      </Card>
    </AppShell>
  );
}
