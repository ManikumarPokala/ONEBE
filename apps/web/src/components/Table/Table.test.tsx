import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Table, type TableColumn } from "./Table";

interface Row {
  id: string;
  title: string;
  lessons: number;
}

const rows: Row[] = [
  { id: "a", title: "Zone reading", lessons: 10 },
  { id: "b", title: "Comms", lessons: 6 },
  { id: "c", title: "Rotations", lessons: 12 },
];

const columns: TableColumn<Row>[] = [
  { key: "title", header: "Course", cell: (row) => row.title, sortValue: (row) => row.title },
  { key: "lessons", header: "Lessons", cell: (row) => row.lessons, sortValue: (row) => row.lessons, numeric: true },
  { key: "id", header: "Id", cell: (row) => row.id },
];

function firstColumn() {
  return screen
    .getAllByRole("row")
    .slice(1)
    .map((row) => within(row).getAllByRole("cell")[0]?.textContent);
}

describe("Table", () => {
  it("sorts by a column and reflects it in aria-sort", async () => {
    const user = userEvent.setup();
    render(<Table caption="Courses" columns={columns} rows={rows} rowKey={(row) => row.id} empty={<p>None</p>} />);
    const course = screen.getByRole("columnheader", { name: /Course/ });
    const lessons = screen.getByRole("columnheader", { name: /Lessons/ });
    expect(course).toHaveAttribute("aria-sort", "none");
    expect(screen.getByRole("columnheader", { name: "Id" })).not.toHaveAttribute("aria-sort");

    await user.click(within(course).getByRole("button"));
    expect(course).toHaveAttribute("aria-sort", "ascending");
    expect(firstColumn()).toEqual(["Comms", "Rotations", "Zone reading"]);

    await user.click(within(course).getByRole("button"));
    expect(course).toHaveAttribute("aria-sort", "descending");
    expect(firstColumn()).toEqual(["Zone reading", "Rotations", "Comms"]);

    await user.click(within(lessons).getByRole("button"));
    expect(lessons).toHaveAttribute("aria-sort", "ascending");
    expect(course).toHaveAttribute("aria-sort", "none");
    expect(firstColumn()).toEqual(["Comms", "Zone reading", "Rotations"]);
  });

  it("shows the empty state when there are no rows", () => {
    render(
      <Table caption="Courses" columns={columns} rows={[]} rowKey={(row) => row.id} empty={<p>No courses yet</p>} />,
    );
    expect(screen.getByText("No courses yet")).toBeInTheDocument();
  });

  it("marks itself busy while loading", () => {
    render(
      <Table caption="Courses" columns={columns} rows={rows} rowKey={(row) => row.id} state="loading" empty={null} />,
    );
    const table = screen.getByRole("table", { name: /Courses/ });
    expect(table).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByText("Zone reading")).not.toBeInTheDocument();
  });

  it("explains an error and offers Try again", async () => {
    const user = userEvent.setup();
    const retry = vi.fn();
    render(
      <Table
        caption="Courses"
        columns={columns}
        rows={rows}
        rowKey={(row) => row.id}
        state="error"
        errorMessage="We couldn't load the courses."
        onRetry={retry}
        empty={null}
      />,
    );
    expect(screen.getByText("We couldn't load the courses.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledOnce();
  });
});
