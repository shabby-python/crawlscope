import { cn } from "@/lib/utils";
import type { UploadStatus } from "@/types";

const STYLES: Record<string, string> = {
  uploaded: "bg-muted text-muted-foreground",
  waiting: "bg-muted text-muted-foreground",
  processing: "bg-primary/15 text-primary",
  completed: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400",
  completed_with_warnings: "bg-amber-500/15 text-amber-600 dark:text-amber-400",
  failed: "bg-destructive/15 text-destructive",
  cancelled: "bg-muted text-muted-foreground",
};

const LABELS: Record<string, string> = {
  uploaded: "Uploaded",
  waiting: "Waiting",
  processing: "Processing",
  completed: "Completed",
  completed_with_warnings: "Completed with warnings",
  failed: "Failed",
  cancelled: "Cancelled",
};

export function StatusBadge({ status }: { status: UploadStatus | string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium",
        STYLES[status] ?? "bg-muted text-muted-foreground"
      )}
    >
      {LABELS[status] ?? status}
    </span>
  );
}
