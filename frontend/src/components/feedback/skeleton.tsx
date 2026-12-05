import { cn } from "@/lib/cn";

export interface SkeletonProps {
  className?: string;
  variant?: "line" | "card" | "circle";
}

export function Skeleton({ className, variant = "line" }: SkeletonProps) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "skeleton-shimmer",
        variant === "line" && "h-4 w-full rounded-[var(--radius-sm)]",
        variant === "card" && "h-32 w-full rounded-[var(--radius-lg)]",
        variant === "circle" && "h-10 w-10 rounded-full",
        className,
      )}
    />
  );
}
