import type { Meta, StoryObj } from "@storybook/react-vite";

import { Select } from "./Select";
import { TextArea } from "./TextArea";
import { TextField } from "./TextField";

const meta = {
  title: "Forms/Text field, select, text area",
  component: TextField,
  args: { label: "Course title" },
  decorators: [
    (Story) => (
      <div className="catalogue-stack">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof TextField>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const WithHint: Story = { args: { hint: "Shown on the course overview and in the export package." } };
export const Required: Story = { args: { required: true, hint: "Up to 80 characters." } };
export const Filled: Story = { args: { defaultValue: "Rotations for new in-game leaders" } };
export const Placeholder: Story = { args: { label: "Search courses", type: "search", placeholder: "Title or game" } };
export const FocusVisible: Story = { tags: ["focus"], args: { defaultValue: "Rotations for new in-game leaders" } };
export const Hover: Story = { tags: ["hover"] };
export const Disabled: Story = { args: { disabled: true, defaultValue: "Rotations for new in-game leaders" } };
export const ErrorState: Story = {
  args: {
    required: true,
    defaultValue: "",
    error: "Enter a course title. It names the course in the export package.",
  },
};

const games = [
  { value: "bgmi", label: "BGMI" },
  { value: "free-fire", label: "Free Fire" },
  { value: "valorant", label: "Valorant" },
];

export const SelectDefault: Story = {
  render: () => <Select label="Game" options={games} defaultValue="bgmi" hint="Only enabled game packs are listed." />,
};
export const SelectPlaceholder: Story = {
  render: () => <Select label="Game" required options={games} placeholder="Choose a game" defaultValue="" />,
};
export const SelectFocusVisible: Story = {
  tags: ["focus"],
  render: () => <Select label="Game" options={games} defaultValue="valorant" />,
};
export const SelectError: Story = {
  render: () => (
    <Select
      label="Game"
      required
      options={games}
      placeholder="Choose a game"
      defaultValue=""
      error="Choose a game. The course content depends on it."
    />
  ),
};
export const SelectDisabled: Story = {
  render: () => <Select label="Game" options={games} defaultValue="bgmi" disabled />,
};

export const TextAreaDefault: Story = {
  render: () => (
    <TextArea label="Instructions for regeneration" hint="Optional. Say what should change; everything else is kept." />
  ),
};
export const TextAreaError: Story = {
  render: () => (
    <TextArea
      label="Comment for the designer"
      required
      error="Add a comment. Requested changes need a reason the designer can act on."
    />
  ),
};
