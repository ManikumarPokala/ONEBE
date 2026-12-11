import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Tabs } from "./Tabs";

const tabs = [
  { id: "users", label: "Users", content: <p>Users panel</p> },
  { id: "packs", label: "Game packs", content: <p>Game packs panel</p> },
  { id: "video", label: "Video", disabled: true, content: <p>Video panel</p> },
  { id: "models", label: "Models and cost", content: <p>Models panel</p> },
];

describe("Tabs (WAI-ARIA tabs pattern)", () => {
  it("has one tab stop and links each tab to its panel", () => {
    render(<Tabs label="Settings sections" tabs={tabs} />);
    expect(screen.getByRole("tablist", { name: "Settings sections" })).toBeInTheDocument();
    const users = screen.getByRole("tab", { name: "Users" });
    expect(users).toHaveAttribute("aria-selected", "true");
    expect(users).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: "Game packs" })).toHaveAttribute("tabindex", "-1");
    expect(screen.getByRole("tabpanel", { name: "Users" })).toHaveTextContent("Users panel");
  });

  it("moves and selects with the arrow keys, skipping disabled tabs and wrapping", async () => {
    const user = userEvent.setup();
    render(<Tabs label="Settings sections" tabs={tabs} />);
    await user.tab();
    expect(screen.getByRole("tab", { name: "Users" })).toHaveFocus();

    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Game packs" })).toHaveFocus();
    expect(screen.getByRole("tab", { name: "Game packs" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Game packs panel");

    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Models and cost" })).toHaveFocus();

    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Users" })).toHaveFocus();

    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "Models and cost" })).toHaveFocus();
  });

  it("jumps to the ends with Home and End", async () => {
    const user = userEvent.setup();
    render(<Tabs label="Settings sections" tabs={tabs} defaultSelectedId="packs" />);
    await user.tab();
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Models and cost" })).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{Home}");
    expect(screen.getByRole("tab", { name: "Users" })).toHaveAttribute("aria-selected", "true");
  });
});
