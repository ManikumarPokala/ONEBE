import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { icons } from "../icons";
import { Button } from "./Button";

describe("Button", () => {
  it("is a plain button by default, with a decorative icon", () => {
    render(<Button icon={icons.download}>Download ZIP</Button>);
    const button = screen.getByRole("button", { name: "Download ZIP" });
    expect(button).toHaveAttribute("type", "button");
    expect(button.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("while pending: says so, ignores clicks, does not submit, and keeps focus", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const onSubmit = vi.fn((event: SubmitEvent) => {
      event.preventDefault();
    });
    render(
      <form
        onSubmit={(event) => {
          onSubmit(event.nativeEvent);
        }}
      >
        <Button type="submit" variant="primary" pending pendingLabel="Signing in…" onClick={onClick}>
          Sign in
        </Button>
      </form>,
    );
    const button = screen.getByRole("button", { name: "Signing in…" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).not.toBeDisabled();

    await user.click(button);
    expect(onClick).not.toHaveBeenCalled();
    expect(onSubmit).not.toHaveBeenCalled();
    expect(button).toHaveFocus();
  });

  it("calls onClick when not pending", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Sign in</Button>);
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(onClick).toHaveBeenCalledOnce();
  });
});
