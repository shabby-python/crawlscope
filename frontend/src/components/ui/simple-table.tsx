"use client";

import { useState } from "react";

export interface ColumnDef<T> {
  key: string;
  label: string;
  render?: (row: T) => React.ReactNode;
  numeric?: boolean;
  sortValue?: (row: T) => string | number;
}

export function SimpleTable<T extends object>({
  columns,
  rows,
  emptyMessage = "No data.",
  initialSortKey,
}: {
  columns: ColumnDef<T>[];
  rows: T[];
  emptyMessage?: string;
  initialSortKey?: string;
}) {
  const [sortKey, setSortKey] = useState<string | null>(initialSortKey ?? null);
  const [sortDesc, setSortDesc] = useState(true);

  let sorted = rows;
  if (sortKey) {
    const col = columns.find((c) => c.key === sortKey);
    const getValue = col?.sortValue ?? ((row: T) => (row as Record<string, unknown>)[sortKey] as string | number);
    sorted = [...rows].sort((a, b) => {
      const va = getValue(a);
      const vb = getValue(b);
      if (va == null) return 1;
      if (vb == null) return -1;
      if (va < vb) return sortDesc ? 1 : -1;
      if (va > vb) return sortDesc ? -1 : 1;
      return 0;
    });
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead className="bg-muted/40 text-left text-xs text-muted-foreground">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className={`cursor-pointer select-none p-3 hover:text-foreground ${col.numeric ? "text-right" : ""}`}
                onClick={() => {
                  if (sortKey === col.key) setSortDesc(!sortDesc);
                  else {
                    setSortKey(col.key);
                    setSortDesc(true);
                  }
                }}
              >
                {col.label} {sortKey === col.key ? (sortDesc ? "↓" : "↑") : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row, i) => (
            <tr key={i} className="border-t border-border hover:bg-muted/20">
              {columns.map((col) => (
                <td key={col.key} className={`p-3 ${col.numeric ? "text-right font-variant-numeric-tabular" : ""}`}>
                  {col.render ? col.render(row) : String((row as Record<string, unknown>)[col.key] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
          {sorted.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="p-6 text-center text-sm text-muted-foreground">
                {emptyMessage}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
