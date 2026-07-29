"use client";

import { useState } from "react";

export interface Filters {
  date_from?: string;
  date_to?: string;
  crawler_category?: string;
  status_group?: string;
}

const CATEGORIES = [
  { value: "", label: "All categories" },
  { value: "search_engine", label: "Search engine" },
  { value: "ai_crawler", label: "AI crawler" },
  { value: "seo_crawler", label: "SEO crawler" },
  { value: "social_preview", label: "Social preview" },
  { value: "monitoring_bot", label: "Monitoring" },
  { value: "unknown_bot", label: "Unknown bot" },
];

const STATUS_GROUPS = [
  { value: "", label: "All statuses" },
  { value: "2xx", label: "2xx" },
  { value: "3xx", label: "3xx" },
  { value: "4xx", label: "4xx" },
  { value: "5xx", label: "5xx" },
];

export function useFilters() {
  // No default date range: uploaded log data can be from any period, and
  // silently defaulting to "last 28 days from today" hides all-real data
  // whenever the log predates that window. Show everything until the user
  // narrows it down.
  const [filters, setFilters] = useState<Filters>({});
  return { filters, setFilters };
}

export function FilterBar({ filters, onChange }: { filters: Filters; onChange: (f: Filters) => void }) {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2 rounded-lg border border-border bg-card p-3 text-sm">
      <label className="flex items-center gap-1.5 text-muted-foreground">
        From
        <input
          type="date"
          className="h-8 rounded-md border border-border bg-background px-2"
          value={filters.date_from ?? ""}
          onChange={(e) => onChange({ ...filters, date_from: e.target.value })}
        />
      </label>
      <label className="flex items-center gap-1.5 text-muted-foreground">
        To
        <input
          type="date"
          className="h-8 rounded-md border border-border bg-background px-2"
          value={filters.date_to ?? ""}
          onChange={(e) => onChange({ ...filters, date_to: e.target.value })}
        />
      </label>
      <select
        className="h-8 rounded-md border border-border bg-background px-2"
        value={filters.crawler_category ?? ""}
        onChange={(e) => onChange({ ...filters, crawler_category: e.target.value || undefined })}
      >
        {CATEGORIES.map((c) => (
          <option key={c.value} value={c.value}>
            {c.label}
          </option>
        ))}
      </select>
      <select
        className="h-8 rounded-md border border-border bg-background px-2"
        value={filters.status_group ?? ""}
        onChange={(e) => onChange({ ...filters, status_group: e.target.value || undefined })}
      >
        {STATUS_GROUPS.map((s) => (
          <option key={s.value} value={s.value}>
            {s.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export function toApiDateRange(filters: Filters) {
  return {
    date_from: filters.date_from ? `${filters.date_from}T00:00:00Z` : undefined,
    date_to: filters.date_to ? `${filters.date_to}T23:59:59Z` : undefined,
    crawler_category: filters.crawler_category,
    status_group: filters.status_group,
  };
}
