import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { FilterBar, toApiDateRange, type Filters } from "./filter-bar";

describe("toApiDateRange", () => {
  it("converts local dates to UTC-bounded ISO strings", () => {
    const result = toApiDateRange({ date_from: "2026-07-01", date_to: "2026-07-28" });
    expect(result.date_from).toBe("2026-07-01T00:00:00Z");
    expect(result.date_to).toBe("2026-07-28T23:59:59Z");
  });

  it("passes through undefined dates unchanged", () => {
    const result = toApiDateRange({});
    expect(result.date_from).toBeUndefined();
    expect(result.date_to).toBeUndefined();
  });

  it("carries crawler_category and status_group through", () => {
    const result = toApiDateRange({ crawler_category: "search_engine", status_group: "4xx" });
    expect(result.crawler_category).toBe("search_engine");
    expect(result.status_group).toBe("4xx");
  });
});

describe("FilterBar", () => {
  it("calls onChange with an updated crawler_category when the select changes", () => {
    const onChange = vi.fn();
    const filters: Filters = { date_from: "2026-07-01", date_to: "2026-07-28" };
    render(<FilterBar filters={filters} onChange={onChange} />);

    fireEvent.change(screen.getByDisplayValue("All categories"), { target: { value: "ai_crawler" } });

    expect(onChange).toHaveBeenCalledWith({ ...filters, crawler_category: "ai_crawler" });
  });

  it("calls onChange with an updated date_from", () => {
    const onChange = vi.fn();
    const filters: Filters = { date_from: "2026-07-01", date_to: "2026-07-28" };
    const { container } = render(<FilterBar filters={filters} onChange={onChange} />);
    const dateInputs = container.querySelectorAll('input[type="date"]');

    fireEvent.change(dateInputs[0]!, { target: { value: "2026-07-15" } });

    expect(onChange).toHaveBeenCalledWith({ ...filters, date_from: "2026-07-15" });
  });
});
