import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusBadge } from "./status-badge";

describe("StatusBadge", () => {
  it("renders a human-readable label for a known status", () => {
    render(<StatusBadge status="completed_with_warnings" />);
    expect(screen.getByText("Completed with warnings")).toBeInTheDocument();
  });

  it("falls back to the raw status string for an unknown status", () => {
    render(<StatusBadge status="something_unexpected" />);
    expect(screen.getByText("something_unexpected")).toBeInTheDocument();
  });

  it("renders the processing state", () => {
    render(<StatusBadge status="processing" />);
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });
});
