"use client";

import * as React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/cn";

export interface SelectOption {
  label: string;
  value: string;
  disabled?: boolean;
}

export interface SelectProps
  extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  options: SelectOption[];
  helperText?: string;
  error?: string;
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, label, options, helperText, error, id, ...props }, ref) => {
    const generatedId = React.useId();
    const selectId = id ?? generatedId;

    return (
      <div className="flex flex-col gap-1.5">
        {label ? (
          <label
            htmlFor={selectId}
            className="text-small font-medium text-text-primary"
          >
            {label}
          </label>
        ) : null}
        <div className="relative">
          <select
            ref={ref}
            id={selectId}
            aria-invalid={Boolean(error) || undefined}
            className={cn(
              "h-10 w-full appearance-none rounded-[var(--radius-sm)] border bg-bg-surface pl-3 pr-9 text-sm text-text-primary transition-colors duration-150 focus:border-accent-primary focus:outline-none disabled:cursor-not-allowed disabled:bg-bg-secondary disabled:opacity-60",
              error ? "border-expense" : "border-border-default hover:border-border-strong",
              className,
            )}
            {...props}
          >
            {options.map((opt) => (
              <option key={opt.value} value={opt.value} disabled={opt.disabled}>
                {opt.label}
              </option>
            ))}
          </select>
          <ChevronDown
            className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted"
            aria-hidden="true"
          />
        </div>
        {error ? (
          <p className="text-caption text-expense" role="alert">
            {error}
          </p>
        ) : helperText ? (
          <p className="text-caption text-text-secondary">{helperText}</p>
        ) : null}
      </div>
    );
  },
);

Select.displayName = "Select";
