import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "../AppShell/AppShell";
import { icons } from "../icons";
import { IconButton } from "./IconButton";
import { MemoryRouter } from "react-router";

describe("IconButton", () => {
  it("is named by its label and calls onClick", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<IconButton icon={icons.edit} label="Edit lesson" onClick={onClick} />);
    await user.click(screen.getByRole("button", { name: "Edit lesson" }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("while pending: shows a spinner, says so, ignores clicks and keeps focus", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const { rerender } = render(<IconButton icon={icons.signOut} label="Sign out" variant="secondary" onClick={onClick} />);
    const button = screen.getByRole("button", { name: "Sign out" });
    await user.tab();
    expect(button).toHaveFocus();

    rerender(<IconButton icon={icons.signOut} label="Sign out" variant="secondary" pending onClick={onClick} />);
    expect(button).toHaveFocus();
    expect(button).not.toBeDisabled();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button.querySelector(".onebe-spinner")).not.toBeNull();
    await user.keyboard("{Enter}");
    await user.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("the compact Sign out in the top bar follows the pending rule (not native disabled)", () => {
    render(
      <MemoryRouter>
        <AppShell nav={[]} account={{ name: "Dev Admin", roles: ["Admin"] }} onSignOut={() => undefined} signOutPending>
          <p>Content</p>
        </AppShell>
      </MemoryRouter>,
    );
    // jsdom loads no CSS, so the labelled, icon-only and drawer Sign out buttons are all present.
    const signOuts = screen.getAllByRole("button", { name: "Sign out", hidden: true });
    expect(signOuts.length).toBeGreaterThanOrEqual(2);
    for (const button of signOuts) {
      expect(button).not.toBeDisabled();
      expect(button).toHaveAttribute("aria-busy", "true");
    }
  });
});
