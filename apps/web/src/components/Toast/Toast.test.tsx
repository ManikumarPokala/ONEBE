import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { vi } from "vitest";

import { Button } from "../Button/Button";
import { ToastProvider } from "./ToastProvider";
import { useToast } from "./useToast";

function Trigger({ withAction = false }: { withAction?: boolean }) {
  const toast = useToast();
  return (
    <Button
      onClick={() => {
        toast.show({
          message: "Course approved",
          action: withAction ? { label: "Undo", onClick: () => undefined } : undefined,
        });
      }}
    >
      Approve course
    </Button>
  );
}

function setup(withAction = false) {
  render(
    <ToastProvider duration={6000}>
      <Trigger withAction={withAction} />
    </ToastProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Approve course" }));
  return screen.getByText("Course approved").closest("li") as HTMLElement;
}

describe("Toast", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("appears in a polite live region and dismisses itself after 6 seconds", () => {
    setup();
    expect(screen.getByRole("region", { name: "Notifications" })).toBeInTheDocument();
    expect(screen.getByText("Course approved").closest("[aria-live]")).toHaveAttribute("aria-live", "polite");
    act(() => {
      vi.advanceTimersByTime(5900);
    });
    expect(screen.getByText("Course approved")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(screen.queryByText("Course approved")).not.toBeInTheDocument();
  });

  it("pauses while hovered and resumes with the time that was left", () => {
    const toast = setup();
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    fireEvent.pointerEnter(toast);
    act(() => {
      vi.advanceTimersByTime(20_000);
    });
    expect(screen.getByText("Course approved")).toBeInTheDocument();

    fireEvent.pointerLeave(toast);
    act(() => {
      vi.advanceTimersByTime(1900);
    });
    expect(screen.getByText("Course approved")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(screen.queryByText("Course approved")).not.toBeInTheDocument();
  });

  it("pauses while focus is inside it", () => {
    setup();
    const dismiss = screen.getByRole("button", { name: "Dismiss notification" });
    act(() => {
      dismiss.focus();
    });
    act(() => {
      vi.advanceTimersByTime(20_000);
    });
    expect(screen.getByText("Course approved")).toBeInTheDocument();

    act(() => {
      dismiss.blur();
    });
    act(() => {
      vi.advanceTimersByTime(6100);
    });
    expect(screen.queryByText("Course approved")).not.toBeInTheDocument();
  });

  it("stays until dismissed when it has an action", () => {
    setup(true);
    act(() => {
      vi.advanceTimersByTime(60_000);
    });
    expect(screen.getByText("Course approved")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Dismiss notification" }));
    expect(screen.queryByText("Course approved")).not.toBeInTheDocument();
  });

  it("moves focus to the next toast, then back to the trigger, when dismissed from the keyboard", () => {
    setup(true);
    const trigger = screen.getByRole("button", { name: "Approve course" });
    fireEvent.click(trigger);
    const [first, second] = screen.getAllByRole("button", { name: "Dismiss notification" }) as [HTMLElement, HTMLElement];
    act(() => {
      trigger.focus();
    });
    act(() => {
      first.focus();
    });
    fireEvent.click(first);
    expect(screen.getAllByText("Course approved")).toHaveLength(1);
    expect(second.closest("li")).toContainElement(document.activeElement as HTMLElement);

    act(() => {
      second.focus();
    });
    fireEvent.click(second);
    expect(screen.queryByText("Course approved")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });
});
