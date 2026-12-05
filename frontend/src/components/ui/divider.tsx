import { cn } from "@/lib/cn";

export interface DividerProps {
  orientation?: "horizontal" | "vertical";
  label?: string;
  className?: string;
}

export function Divider({
  orientation = "horizontal",
  label,
  className,
}: DividerProps) {
  if (orientation === "vertical") {
    return (
      <div
        role="separator"
        aria-orientation="vertical"
        className={cn("h-full w-px bg-border-default", className)}
      />
    );
  }

  if (label) {
    return (
      <div
        role="separator"
        aria-orientation="horizontal"
        className={cn("flex items-center gap-3", className)}
      >
        <span className="h-px flex-1 bg-border-default" />
        <span className="text-caption text-text-muted">{label}</span>
        <span className="h-px flex-1 bg-border-default" />
      </div>
    );
  }

  return (
    <hr
      role="separator"
      className={cn("h-px w-full border-0 bg-border-default", className)}
    />
  );
}
