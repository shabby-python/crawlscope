import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SimpleTable, type ColumnDef } from "./simple-table";

interface Row {
  name: string;
  count: number;
}

const columns: ColumnDef<Row>[] = [
  { key: "name", label: "Name" },
  { key: "count", label: "Count", numeric: true },
];

const rows: Row[] = [
  { name: "Googlebot", count: 50 },
  { name: "Bingbot", count: 200 },
  { name: "AhrefsBot", count: 10 },
];

describe("SimpleTable", () => {
  it("renders all rows and columns", () => {
    render(<SimpleTable columns={columns} rows={rows} />);
    expect(screen.getByText("Googlebot")).toBeInTheDocument();
    expect(screen.getByText("Bingbot")).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
  });

  it("shows the empty message when there are no rows", () => {
    render(<SimpleTable columns={columns} rows={[]} emptyMessage="Nothing here." />);
    expect(screen.getByText("Nothing here.")).toBeInTheDocument();
  });

  it("sorts descending by default when a column header is clicked", () => {
    render(<SimpleTable columns={columns} rows={rows} />);
    fireEvent.click(screen.getByText(/Count/));
    const cells = screen.getAllByRole("row").slice(1); // skip header row
    expect(cells[0]).toHaveTextContent("Bingbot");
    expect(cells[0]).toHaveTextContent("200");
  });

  it("toggles sort direction on a second click", () => {
    render(<SimpleTable columns={columns} rows={rows} />);
    const header = screen.getByText(/Count/);
    fireEvent.click(header); // desc: Bingbot (200) first
    fireEvent.click(header); // asc: AhrefsBot (10) first
    const dataRows = screen.getAllByRole("row").slice(1);
    expect(dataRows[0]).toHaveTextContent("AhrefsBot");
  });

  it("applies an initial sort key on first render", () => {
    render(<SimpleTable columns={columns} rows={rows} initialSortKey="count" />);
    const dataRows = screen.getAllByRole("row").slice(1);
    expect(dataRows[0]).toHaveTextContent("Bingbot");
  });

  it("uses a custom render function when provided", () => {
    const customColumns: ColumnDef<Row>[] = [
      { key: "name", label: "Name", render: (r) => <strong data-testid="custom">{r.name.toUpperCase()}</strong> },
    ];
    render(<SimpleTable columns={customColumns} rows={rows} />);
    expect(screen.getAllByTestId("custom")[0]).toHaveTextContent("GOOGLEBOT");
  });
});
