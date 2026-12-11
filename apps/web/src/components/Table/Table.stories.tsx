import type { Meta, StoryObj } from "@storybook/react-vite";
import { Link } from "react-router";

import { Button } from "../Button/Button";
import { EmptyState } from "../EmptyState/EmptyState";
import { icons } from "../icons";
import { StatusBadge } from "../StatusBadge/StatusBadge";
import type { CourseStatus } from "../StatusBadge/courseStatus";
import { Table, type TableColumn } from "./Table";

interface CourseRow {
  id: string;
  title: string;
  game: string;
  status: CourseStatus;
  lessons: number;
  cost: number;
}

/** Fictional sample courses for the catalogue. */
const rows: CourseRow[] = [
  { id: "c1", title: "Rotations for new in-game leaders", game: "BGMI", status: "in_review", lessons: 12, cost: 3.42 },
  { id: "c2", title: "Utility basics for support players", game: "Valorant", status: "generating", lessons: 8, cost: 1.08 },
  { id: "c3", title: "Zone reading in the final circles", game: "Free Fire", status: "approved", lessons: 10, cost: 2.9 },
  { id: "c4", title: "Comms that win close rounds", game: "Valorant", status: "draft", lessons: 6, cost: 0.12 },
];

const usd = new Intl.NumberFormat("en-IN", { style: "currency", currency: "USD" });

const columns: TableColumn<CourseRow>[] = [
  {
    key: "title",
    header: "Course",
    cell: (row) => <Link to={"/courses/" + row.id}>{row.title}</Link>,
    sortValue: (row) => row.title,
  },
  { key: "game", header: "Game", cell: (row) => row.game, sortValue: (row) => row.game },
  { key: "status", header: "Status", cell: (row) => <StatusBadge status={row.status} /> },
  { key: "lessons", header: "Lessons", cell: (row) => row.lessons, sortValue: (row) => row.lessons, numeric: true },
  {
    key: "cost",
    header: "Cost so far",
    cell: (row) => usd.format(row.cost),
    sortValue: (row) => row.cost,
    numeric: true,
  },
];

const empty = (
  <EmptyState
    headingLevel={3}
    illustration="courses"
    title="No courses yet"
    description="Create your first course. ONEBE plans it from seven inputs, and you review the plan before anything is generated."
    action={
      <Button variant="primary" icon={icons.newCourse}>
        New course
      </Button>
    }
  />
);

const meta = {
  title: "Data/Table",
  component: Table<CourseRow>,
  args: {
    caption: "Courses",
    columns,
    rows,
    rowKey: (row: CourseRow) => row.id,
    empty,
  },
} satisfies Meta<typeof Table<CourseRow>>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const SortedByCost: Story = { args: { defaultSort: { key: "cost", direction: "descending" } } };
export const SortedByTitle: Story = { args: { defaultSort: { key: "title", direction: "ascending" } } };
export const SortHeaderHover: Story = { tags: ["hover"], args: { captionHidden: true } };
export const SortHeaderFocusVisible: Story = { tags: ["focus"], args: { captionHidden: true } };
export const Loading: Story = { args: { state: "loading" } };
export const Empty: Story = { args: { rows: [] } };
export const ErrorState: Story = {
  args: {
    state: "error",
    errorMessage: "We couldn't load the courses. Check your connection, then try again.",
    onRetry: () => undefined,
  },
};
