import type { Meta, StoryObj } from "@storybook/react-vite";

import { icons } from "../icons";
import { Tabs } from "./Tabs";

const panel = (text: string) => <p className="catalogue-caption">{text}</p>;

const meta = {
  title: "Navigation/Tabs",
  component: Tabs,
  args: {
    label: "Settings sections",
    tabs: [
      { id: "users", label: "Users", content: panel("Invite people and set their roles.") },
      { id: "packs", label: "Game packs", content: panel("Enable game packs and see their patch versions.") },
      { id: "models", label: "Models and cost", content: panel("Cost this month against the budget.") },
    ],
  },
} satisfies Meta<typeof Tabs>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const SecondSelected: Story = { args: { defaultSelectedId: "packs" } };
export const WithIcons: Story = {
  args: {
    label: "Lesson parts",
    tabs: [
      { id: "text", label: "Lesson", icon: icons.lesson, content: panel("Lesson text with sources.") },
      { id: "quiz", label: "Assessment", icon: icons.assessment, content: panel("Questions mapped to objectives.") },
      { id: "video", label: "Video", icon: icons.video, content: panel("Storyboard and scenes.") },
    ],
  },
};
export const WithDisabledTab: Story = {
  args: {
    label: "Lesson parts",
    tabs: [
      { id: "text", label: "Lesson", content: panel("Lesson text with sources.") },
      { id: "quiz", label: "Assessment", content: panel("Questions mapped to objectives.") },
      { id: "video", label: "Video", disabled: true, content: panel("Available after media generation.") },
    ],
  },
};
export const TabHover: Story = { tags: ["hover"], args: { defaultSelectedId: "models" } };
export const FocusVisible: Story = { tags: ["focus"] };
