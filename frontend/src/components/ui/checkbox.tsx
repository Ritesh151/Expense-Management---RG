"use client";

import * as React from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/cn";

export interface CheckboxProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  label?: string;
}

export const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(
  ({ className, label, id, checked, defaultChecked, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id ?? generatedId;

    return (
      <label
        htmlFor={inputId}
        className={cn(
          "inline-flex cursor-pointer items-center gap-2.5 select-none",
          props.disabled ? "cursor-not-allowed opacity-50" : "",
          className,
        )}
      >
        <span className="relative flex h-4 w-4 items-center justify-center">
          <input
            ref={ref}
            id={inputId}
            type="checkbox"
            checked={checked}
            defaultChecked={defaultChecked}
            className="peer sr-only"
            {...props}
          />
          <span className="h-4 w-4 rounded-[4px] border border-border-strong bg-bg-surface transition-colors peer-checked:border-accent-primary peer-checked:bg-accent-primary peer-focus-visible:ring-2 peer-focus-visible:ring-accent-primary peer-focus-visible:ring-offset-2" />
          <Check
            className="pointer-events-none absolute h-3 w-3 text-white opacity-0 transition-opacity peer-checked:opacity-100"
            strokeWidth={3}
            aria-hidden="true"
          />
        </span>
        {label ? (
          <span className="text-small text-text-primary">{label}</span>
        ) : null}
      </label>
    );
  },
);

Checkbox.displayName = "Checkbox";
