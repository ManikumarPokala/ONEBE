import type { Meta, StoryObj } from "@storybook/react-vite";

import { assets, COURSE_ID, designer, viewer } from "../fixtures";
import { withFrame } from "../storyFrame";
import { S11AssetLibrary } from "./S11AssetLibrary";

const courses = [
  { id: COURSE_ID, title: "Zone rotations for new squads" },
  { id: assets[7]?.course_id ?? "", title: "Clash Squad economy basics" },
];

const meta = {
  title: "Screens/S11 Asset library",
  component: S11AssetLibrary,
  tags: ["screen"],
  decorators: [withFrame],
  parameters: { layout: "fullscreen", route: "/assets", frame: { user: designer } },
  args: { state: "ready", assets, courses },
} satisfies Meta<typeof S11AssetLibrary>;

export default meta;
type Story = StoryObj<typeof meta>;

/** Until gap G11 closes: the library says media arrives with media generation, and where to go meanwhile. */
export const BeforeMediaListing: Story = { args: { listingAvailable: false } };

/** After Phase 5: every file, each with Preview and a link to where it is used. */
export const Populated: Story = {};

/** Filtered to one course's slide decks. */
export const Filtered: Story = { args: { filters: { course: COURSE_ID, kind: "slides", query: "" } } };

/** Filters match nothing: Clear filters. */
export const FilteredToNothing: Story = { args: { filters: { course: "", kind: "handout", query: "economy" } } };

/** No media generated for any course yet. */
export const Empty: Story = { args: { assets: [] } };

/** Viewer: the same list (assets are read-only for everyone). */
export const Viewer: Story = { parameters: { frame: { user: viewer } } };

/** Loading: skeleton rows. */
export const Loading: Story = { args: { state: "loading" } };

/** Error: Try again and back to courses. */
export const LoadError: Story = { args: { state: "error" } };
