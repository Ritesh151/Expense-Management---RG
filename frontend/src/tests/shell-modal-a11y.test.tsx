import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";
import { screen, waitFor } from "@testing-library/dom";
import userEvent from "@testing-library/user-event";
import { ConfirmationDialog } from "@/components/feedback/confirmation-dialog";
import { Drawer } from "@/components/feedback/drawer";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingIndicator } from "@/components/feedback/loading-indicator";
import { Modal } from "@/components/feedback/modal";
import { AppSidebar } from "@/components/layout/app-sidebar";
import { useToast } from "@/hooks/use-toast";
import { MotionProvider } from "@/providers/motion-provider";
import { I18nProvider } from "@/providers/i18n-provider";
import { ToastProvider } from "@/providers/toast-provider";

function ToastTrigger() {
  const { pushToast } = useToast();
  return (
    <button
      type="button"
      onClick={() =>
        pushToast({
          title: "Saved",
          description: "Demo preference updated",
          variant: "success",
        })
      }
    >
      Trigger Toast
    </button>
  );
}

describe("Shell, Feedback, Keyboard Accessibility, and Motion", () => {
  it("supports Modal Escape key dismissal and accessible dialog attributes", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    render(
      <MotionProvider>
        <Modal open title="Edit Budget" onClose={onClose}>
          <p>Modal content</p>
        </Modal>
      </MotionProvider>,
    );

    const dialog = screen.getByRole("dialog", { name: "Edit Budget" });
    expect(dialog).toHaveAttribute("aria-modal", "true");

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders ConfirmationDialog, Drawer, LoadingIndicator, and ErrorState", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onRetry = vi.fn();

    render(
      <MotionProvider>
        <ConfirmationDialog
          open
          onClose={vi.fn()}
          onConfirm={onConfirm}
          title="Confirm Action"
          description="Proceed with preview?"
          confirmLabel="Yes, proceed"
        />
        <Drawer open onClose={vi.fn()} title="Navigation">
          <p>Drawer links</p>
        </Drawer>
        <LoadingIndicator label="Loading data..." />
        <ErrorState onRetry={onRetry} />
      </MotionProvider>,
    );

    await user.click(screen.getByRole("button", { name: "Yes, proceed" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("supports AppSidebar collapse toggle and active navigation state", async () => {
    const user = userEvent.setup();
    const onToggle = vi.fn();
    const onSelect = vi.fn();

    render(
      <I18nProvider>
        <MotionProvider>
          <AppSidebar
            activeNavId="overview"
            onSelectNav={onSelect}
            collapsed={false}
            onToggleCollapse={onToggle}
          />
        </MotionProvider>
      </I18nProvider>,
    );

    const overviewBtn = screen.getByRole("button", { name: "Overview" });
    expect(overviewBtn).toHaveAttribute("aria-current", "page");

    const collapseBtn = screen.getByRole("button", { name: "Collapse sidebar" });
    expect(collapseBtn).toHaveAttribute("aria-expanded", "true");
    await user.click(collapseBtn);
    expect(onToggle).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Budgets" }));
    expect(onSelect).toHaveBeenCalled();
  });

  it("shows and dismisses Toast notifications", async () => {
    const user = userEvent.setup();

    render(
      <MotionProvider>
        <ToastProvider>
          <ToastTrigger />
        </ToastProvider>
      </MotionProvider>,
    );

    await user.click(screen.getByRole("button", { name: "Trigger Toast" }));
    expect(screen.getByText("Saved")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Dismiss notification" }));
    await waitFor(() => {
      expect(screen.queryByText("Saved")).not.toBeInTheDocument();
    });
  });
});
