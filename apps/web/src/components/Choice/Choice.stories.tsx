import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { Checkbox } from "./Checkbox";
import { RadioGroup } from "./RadioGroup";
import { Switch } from "./Switch";

const meta = {
  title: "Forms/Checkbox, radio, switch",
  component: Checkbox,
  args: { label: "Include handouts in the export" },
  decorators: [
    (Story) => (
      <div className="catalogue-stack">
        <Story />
      </div>
    ),
  ],
} satisfies Meta<typeof Checkbox>;

export default meta;
type Story = StoryObj<typeof meta>;

export const CheckboxUnchecked: Story = {};
export const CheckboxChecked: Story = { args: { defaultChecked: true } };
export const CheckboxWithHint: Story = {
  args: { defaultChecked: true, hint: "One PDF per lesson, in the handouts folder of the ZIP." },
};
export const CheckboxHover: Story = { tags: ["hover"] };
export const CheckboxFocusVisible: Story = { tags: ["focus"], args: { defaultChecked: true } };
export const CheckboxDisabled: Story = {
  render: () => (
    <>
      <Checkbox label="Include slide decks" disabled />
      <Checkbox label="Include videos" disabled defaultChecked />
    </>
  ),
};

const formats = [
  { value: "short", label: "Short lessons", hint: "5 to 8 minutes each" },
  { value: "standard", label: "Standard lessons", hint: "10 to 15 minutes each" },
  { value: "deep", label: "Deep dives", hint: "20 minutes or more" },
];

function Radios(props: { error?: string; disabled?: boolean; initial?: string }) {
  const [value, setValue] = useState(props.initial);
  return (
    <RadioGroup
      legend="Lesson length"
      name="length"
      required
      options={formats}
      value={value}
      onChange={setValue}
      error={props.error}
      disabled={props.disabled}
    />
  );
}

export const RadioDefault: Story = { render: () => <Radios initial="standard" /> };
export const RadioFocusVisible: Story = { tags: ["focus"], render: () => <Radios initial="short" /> };
export const RadioError: Story = { render: () => <Radios error="Choose a lesson length. It sets the duration of each lesson." /> };
export const RadioDisabled: Story = { render: () => <Radios initial="standard" disabled /> };

export const SwitchOff: Story = {
  render: () => <Switch label="Email me when a run finishes" hint="Applies straight away." />,
};
export const SwitchOn: Story = {
  render: () => <Switch label="Email me when a run finishes" defaultChecked />,
};
export const SwitchFocusVisible: Story = {
  tags: ["focus"],
  render: () => <Switch label="Email me when a run finishes" defaultChecked />,
};
export const SwitchDisabled: Story = {
  render: () => <Switch label="Email me when a run finishes" disabled />,
};
