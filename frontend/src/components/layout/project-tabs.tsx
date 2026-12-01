"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { setLastProjectId } from "@/lib/last-project";

const TABS = [
  { href: "upload", label: "Upload" },
  { href: "upload-history", label: "Upload history" },
  { href: "dashboard", label: "Dashboard" },
  { href: "insights", label: "Insights" },
  { href: "log-explorer", label: "Log explorer" },
  { href: "crawlers", label: "Crawlers" },
  { href: "verification", label: "Verification" },
  { href: "urls", label: "URLs" },
  { href: "directories", label: "Directories" },
  { href: "crawl-waste", label: "Crawl waste" },
  { href: "status-codes", label: "Status codes" },
  { href: "response-times", label: "Response times" },
  { href: "query-parameters", label: "Query params" },
  { href: "sitemaps", label: "Sitemaps" },
  { href: "robots", label: "Robots.txt" },
  { href: "issues", label: "Issues" },
  { href: "exports", label: "Exports" },
  { href: "settings", label: "Settings" },
];

export function ProjectTabs({ projectId }: { projectId: string }) {
  const pathname = usePathname();
  useEffect(() => {
    setLastProjectId(projectId);
  }, [projectId]);
  return (
    <nav className="mb-6 flex gap-1 overflow-x-auto border-b border-border pb-px text-sm">
      {TABS.map((t) => {
        const href = `/projects/${projectId}/${t.href}`;
        const active = pathname === href;
        return (
          <Link
            key={t.href}
            href={href}
            className={`whitespace-nowrap border-b-2 px-3 py-2 ${
              active ? "border-primary font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {t.label}
          </Link>
        );
      })}
    </nav>
  );
}
