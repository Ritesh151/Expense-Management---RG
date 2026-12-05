import { Loader2 } from "lucide-react";
import { cn } from "@/lib/cn";

export interface LoadingIndicatorProps {
  label?: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const sizeClasses = {
  sm: "h-4 w-4",
  md: "h-5 w-5",
  lg: "h-7 w-7",
};

export function LoadingIndicator({
  label = "Loading...",
  size = "md",
  className,
}: LoadingIndicatorProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("inline-flex items-center gap-2.5 text-text-secondary", className)}
    >
      <Loader2
        className={cn("animate-spin text-accent-primary", sizeClasses[size])}
        aria-hidden="true"
      />
      <span className="text-small font-medium">{label}</span>
    </div>
  );
}
