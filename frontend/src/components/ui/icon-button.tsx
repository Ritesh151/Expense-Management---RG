"use client";

import * as React from "react";
import { cn } from "@/lib/cn";
import type { ButtonVariant } from "@/components/ui/button";

export interface IconButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  "aria-label": string;
  variant?: ButtonVariant;
  size?: "sm" | "md" | "lg";
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-accent-primary text-white hover:bg-accent-primary-hover border border-transparent",
  secondary:
    "bg-bg-surface text-text-primary border border-border-default hover:border-border-strong hover:bg-bg-ivory",
  ghost:
    "bg-transparent text-text-secondary hover:text-text-primary hover:bg-bg-secondary border border-transparent",
  danger:
    "bg-expense-bg text-expense hover:opacity-90 border border-transparent",
};

const sizeClasses = {
  sm: "h-8 w-8 rounded-[var(--radius-sm)]",
  md: "h-10 w-10 rounded-[var(--radius-sm)]",
  lg: "h-11 w-11 rounded-[var(--radius-md)]",
};

export const IconButton = React.forwardRef<HTMLButtonElement, IconButtonProps>(
  (
    {
      className,
      variant = "ghost",
      size = "md",
      type = "button",
      children,
      ...props
    },
    ref,
  ) => {
    return (
      <button
        ref={ref}
        type={type}
        className={cn(
          "inline-flex shrink-0 items-center justify-center transition-all duration-150 active:scale-[0.96] disabled:pointer-events-none disabled:opacity-50",
          variantClasses[variant],
          sizeClasses[size],
          className,
        )}
        {...props}
      >
        {children}
      </button>
    );
  },
);

IconButton.displayName = "IconButton";
