import type { Meta, StoryObj } from "@storybook/react-vite";
import { useRef, useState } from "react";

import { Button } from "../Button/Button";
import { TextArea } from "../Field/TextArea";
import { icons } from "../icons";
import { Dialog } from "./Dialog";

const meta = {
  title: "Feedback/Dialog",
  component: Dialog,
  tags: ["overlay"],
  parameters: { layout: "fullscreen" },
  args: {
    open: true,
    onClose: () => undefined,
    title: "Start generation?",
    description: "ONEBE writes the curriculum, lessons and assessments from the plan. It takes about 20 minutes, and you can leave this page while it runs.",
    actions: null,
  },
} satisfies Meta<typeof Dialog>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Confirm: Story = {
  args: {
    actions: (
      <>
        <Button variant="quiet">Cancel</Button>
        <Button variant="primary" icon={icons.generate}>
          Start generation
        </Button>
      </>
    ),
  },
};

function Destructive() {
  const cancel = useRef<HTMLButtonElement>(null);
  return (
    <Dialog
      open
      onClose={() => undefined}
      title="Delete assessment item 3?"
      description="The item and its answer key are removed from this course. The version history keeps a copy."
      initialFocusRef={cancel}
      actions={
        <>
          <Button ref={cancel} variant="quiet">
            Cancel
          </Button>
          <Button variant="danger" icon={icons.delete}>
            Delete item
          </Button>
        </>
      }
    />
  );
}

export const DestructiveConfirm: Story = { render: () => <Destructive /> };

export const WithForm: Story = {
  args: {
    size: "md",
    title: "Request changes",
    description: "The designer sees your comment on the course overview and in QA and review.",
    children: <TextArea label="What should change" required hint="Name the lesson or item, and what is wrong." />,
    actions: (
      <>
        <Button variant="quiet">Cancel</Button>
        <Button variant="primary">Request changes</Button>
      </>
    ),
  },
};

function Demo() {
  const [open, setOpen] = useState(false);
  return (
    <div className="catalogue-pad">
      <Button
        variant="danger"
        icon={icons.delete}
        onClick={() => {
          setOpen(true);
        }}
      >
        Delete item
      </Button>
      <Dialog
        open={open}
        onClose={() => {
          setOpen(false);
        }}
        title="Delete assessment item 3?"
        description="The item and its answer key are removed from this course."
        actions={
          <>
            <Button
              variant="quiet"
              onClick={() => {
                setOpen(false);
              }}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={() => {
                setOpen(false);
              }}
            >
              Delete item
            </Button>
          </>
        }
      />
    </div>
  );
}

/** Try it: Tab stays inside, Esc closes, focus returns to the button. */
export const Interactive: Story = { render: () => <Demo /> };
