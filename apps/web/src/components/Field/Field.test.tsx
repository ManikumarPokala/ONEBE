import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { RadioGroup } from "../Choice/RadioGroup";
import { Select } from "./Select";
import { TextArea } from "./TextArea";
import { TextField } from "./TextField";

describe("Form fields", () => {
  it("label the control and mark required in words", () => {
    render(<TextField label="Course title" required />);
    const input = screen.getByRole("textbox", { name: "Course title (required)" });
    expect(input).toBeRequired();
    expect(input).not.toHaveAttribute("aria-invalid");
    expect(input).not.toHaveAttribute("aria-describedby");
  });

  it("link the hint and the error with aria-describedby and mark the control invalid", () => {
    render(
      <TextField
        label="Course title"
        hint="Up to 80 characters."
        error="Enter a course title. It names the course in the export package."
      />,
    );
    const input = screen.getByRole("textbox", { name: "Course title" });
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription(
      "Up to 80 characters. Enter a course title. It names the course in the export package.",
    );
  });

  it("link errors on a select and a text area too", () => {
    render(
      <>
        <Select label="Game" options={[{ value: "bgmi", label: "BGMI" }]} error="Choose a game." />
        <TextArea label="Comment" error="Add a comment." />
      </>,
    );
    expect(screen.getByRole("combobox", { name: "Game" })).toHaveAccessibleDescription("Choose a game.");
    expect(screen.getByRole("textbox", { name: "Comment" })).toHaveAccessibleDescription("Add a comment.");
  });

  it("link a radio group's error to the group", () => {
    render(
      <RadioGroup
        legend="Lesson length"
        name="length"
        value={undefined}
        onChange={() => undefined}
        options={[{ value: "short", label: "Short lessons" }]}
        error="Choose a lesson length."
      />,
    );
    expect(screen.getByRole("group", { name: "Lesson length" })).toHaveAccessibleDescription("Choose a lesson length.");
  });
});
