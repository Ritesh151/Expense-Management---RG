import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";
import { screen } from "@testing-library/dom";
import userEvent from "@testing-library/user-event";
import { Plus } from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Divider } from "@/components/ui/divider";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip } from "@/components/ui/tooltip";

describe("UI Foundation Components", () => {
  it("renders Button with loading and click handling", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();

    const { rerender } = render(<Button onClick={onClick}>Save</Button>);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(onClick).toHaveBeenCalledTimes(1);

    rerender(
      <Button isLoading onClick={onClick}>
        Save
      </Button>,
    );
    const btn = screen.getByRole("button", { name: "Save" });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute("aria-busy", "true");
  });

  it("renders IconButton with accessible label", () => {
    render(
      <IconButton aria-label="Add item">
        <Plus className="h-4 w-4" />
      </IconButton>,
    );
    expect(screen.getByRole("button", { name: "Add item" })).toBeInTheDocument();
  });

  it("renders Input, Textarea, and Select with accessible labels and errors", () => {
    render(
      <>
        <Input label="Title" error="Title is required" />
        <Textarea label="Notes" helperText="Optional details" />
        <Select
          label="Type"
          options={[
            { label: "Expense", value: "expense" },
            { label: "Income", value: "income" },
          ]}
        />
      </>,
    );

    expect(screen.getByLabelText("Title")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Title is required");
    expect(screen.getByLabelText("Notes")).toBeInTheDocument();
    expect(screen.getByLabelText("Type")).toHaveValue("expense");
  });

  it("toggles Checkbox and Switch accessibly", async () => {
    const user = userEvent.setup();
    const onSwitchChange = vi.fn();

    render(
      <>
        <Checkbox label="Include in net worth" />
        <Switch
          checked={false}
          onCheckedChange={onSwitchChange}
          label="Budget alerts"
        />
      </>,
    );

    const checkbox = screen.getByLabelText("Include in net worth");
    await user.click(checkbox);
    expect(checkbox).toBeChecked();

    const sw = screen.getByRole("switch", { name: "Budget alerts" });
    expect(sw).toHaveAttribute("aria-checked", "false");
    await user.click(sw);
    expect(onSwitchChange).toHaveBeenCalledWith(true);
  });

  it("renders Badge, Avatar initials, Tooltip, and Divider", async () => {
    const user = userEvent.setup();

    render(
      <>
        <Badge variant="income">Active</Badge>
        <Avatar name="Alex Morgan" />
        <Tooltip content="More info">
          <button type="button">Hover me</button>
        </Tooltip>
        <Divider label="Or" />
      </>,
    );

    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Alex Morgan" })).toHaveTextContent("AM");
    expect(screen.getByRole("separator")).toBeInTheDocument();

    await user.hover(screen.getByRole("button", { name: "Hover me" }));
    expect(screen.getByRole("tooltip")).toHaveTextContent("More info");
  });
});
