import type { Meta, StoryObj } from "@storybook/react-vite";

import { BoardSchematic, type SchematicMap } from "./BoardSchematic";

const map: SchematicMap = {
  title: "Ridge path against the direct line",
  zones: [
    { id: "circle", label: "Next circle", style: "safe", polygon: [[0.05, 0.12], [0.36, 0.08], [0.42, 0.5], [0.3, 0.86], [0.06, 0.8]] },
    { id: "compound", label: "Compound", style: "building", polygon: [[0.5, 0.3], [0.62, 0.3], [0.62, 0.48], [0.5, 0.48]] },
    { id: "fight", style: "danger", polygon: [[0.46, 0.22], [0.66, 0.22], [0.7, 0.56], [0.46, 0.58]] },
    { id: "ridge", label: "Ridge", style: "cover", polygon: [[0.38, 0.78], [0.86, 0.7], [0.88, 0.78], [0.4, 0.88]] },
  ],
  markers: [
    { id: "squad", at: [0.9, 0.42], role: "ally", label: "Your squad" },
    { id: "enemy_a", at: [0.53, 0.34], role: "enemy" },
    { id: "enemy_b", at: [0.64, 0.52], role: "enemy", label: "Fight" },
    { id: "target", at: [0.24, 0.5], role: "objective" },
  ],
  paths: [
    { id: "direct", style: "line_of_sight", points: [[0.9, 0.42], [0.25, 0.5]], label: "Direct line" },
    { id: "ridge_path", style: "rotation", points: [[0.9, 0.42], [0.86, 0.64], [0.62, 0.7], [0.4, 0.72], [0.27, 0.54]], label: "Ridge path" },
  ],
};

const meta = {
  title: "Data/Board schematic",
  component: BoardSchematic,
  args: {
    map,
    description:
      "Your squad, a teal circle on the east edge, takes the ridge path south and round to the target ring in the next circle, avoiding two enemy triangles fighting in the compound on the direct line.",
  },
  decorators: [
    (Story) => (
      <div className="catalogue-wide">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof BoardSchematic>;

export default meta;
type Story = StoryObj<typeof meta>;

/** A generic layout drawn from a scene's `tactical_map` spec. Sides differ by shape and colour. */
export const RotationPath: Story = {};

/** Every marker and path style, for review. */
export const Legend: Story = {
  args: {
    description: "Every marker and path style: ally circle, enemy triangle, target ring, item square, point of interest diamond, and five path styles.",
    map: {
      zones: [
        { id: "water", label: "Water", style: "water", polygon: [[0.05, 0.6], [0.3, 0.6], [0.3, 0.92], [0.05, 0.92]] },
        { id: "target_area", label: "Target area", style: "objective", polygon: [[0.7, 0.1], [0.95, 0.1], [0.95, 0.4], [0.7, 0.4]] },
      ],
      markers: [
        { id: "a", at: [0.1, 0.15], role: "ally", label: "Ally" },
        { id: "e", at: [0.1, 0.35], role: "enemy", label: "Enemy" },
        { id: "o", at: [0.82, 0.25], role: "objective" },
        { id: "i", at: [0.45, 0.85], role: "item", label: "Item" },
        { id: "p", at: [0.65, 0.85], role: "point_of_interest", label: "Point of interest" },
      ],
      paths: [
        { id: "r", style: "rotation", points: [[0.3, 0.15], [0.6, 0.15]], label: "Rotation" },
        { id: "m", style: "movement", points: [[0.3, 0.3], [0.6, 0.3]], label: "Movement" },
        { id: "rt", style: "retreat", points: [[0.6, 0.45], [0.3, 0.45]], label: "Retreat" },
        { id: "l", style: "line_of_sight", points: [[0.35, 0.6], [0.6, 0.6]], label: "Line of sight" },
        { id: "t", style: "throwable", points: [[0.35, 0.72], [0.47, 0.66], [0.6, 0.72]], label: "Throwable" },
      ],
    },
  },
};
