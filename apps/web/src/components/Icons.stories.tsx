import type { Meta, StoryObj } from "@storybook/react-vite";

import { icons, type IconName } from "./icons";
import { Icon } from "./internal/Icon";

const meta = {
  title: "Foundations/Icons",
  parameters: { layout: "padded" },
} satisfies Meta;

export default meta;
type Story = StoryObj<typeof meta>;

const names = Object.keys(icons) as IconName[];

/** The icon map (components/icons.ts): one Lucide icon per meaning, 2 px stroke. */
export const IconMap: Story = {
  render: () => (
    <ul className="catalogue-icons" aria-label="Icon map">
      {names.map((name) => (
        <li key={name}>
          <Icon icon={icons[name]} />
          <code>{name}</code>
        </li>
      ))}
    </ul>
  ),
};

/** 16 inline with small text, 20 in controls and navigation, 24 in empty states. */
export const Sizes: Story = {
  render: () => (
    <div className="catalogue-row">
      <Icon icon={icons.courses} size="sm" />
      <Icon icon={icons.courses} size="md" />
      <Icon icon={icons.courses} size="lg" />
    </div>
  ),
};
