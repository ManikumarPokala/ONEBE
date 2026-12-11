import type { Meta, StoryObj } from "@storybook/react-vite";

import { Button } from "../Button/Button";
import { icons } from "../icons";
import { ToastProvider } from "./ToastProvider";
import { useToast } from "./useToast";

/** Toasts stay put in the catalogue: the duration is long so screenshots are stable. */
const STILL = 24 * 60 * 60 * 1000;

const meta = {
  title: "Feedback/Toast",
  component: ToastProvider,
  tags: ["overlay"],
  args: { children: null, duration: STILL },
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof ToastProvider>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Success: Story = { args: { initialToasts: [{ message: "Course approved", tone: "success" }] } };
export const Info: Story = { args: { initialToasts: [{ message: "Generation started", tone: "info" }] } };
export const Warning: Story = {
  args: { initialToasts: [{ message: "Saved. Two claims still need a source.", tone: "warning" }] },
};
export const Danger: Story = { args: { initialToasts: [{ message: "Couldn't save the lesson", tone: "danger" }] } };
export const WithAction: Story = {
  args: {
    initialToasts: [
      { message: "Assessment item deleted", tone: "success", action: { label: "Undo", onClick: () => undefined } },
    ],
  },
};
export const Stack: Story = {
  args: {
    initialToasts: [
      { message: "Lesson regenerated", tone: "success" },
      { message: "Export started", tone: "info" },
    ],
  },
};
export const DismissFocusVisible: Story = {
  tags: ["focus"],
  args: { initialToasts: [{ message: "Course approved", tone: "success" }] },
};

function Trigger() {
  const toast = useToast();
  return (
    <div className="catalogue-row">
      <Button
        variant="primary"
        icon={icons.success}
        onClick={() => {
          toast.show({ message: "Course approved", tone: "success" });
        }}
      >
        Approve course
      </Button>
    </div>
  );
}

/** Try it: each click adds a toast that dismisses itself after 6 seconds unless hovered or focused. */
export const Interactive: Story = {
  args: { duration: 6000 },
  render: (args) => (
    <div className="catalogue-pad">
      <ToastProvider duration={args.duration}>
        <Trigger />
      </ToastProvider>
    </div>
  ),
};
