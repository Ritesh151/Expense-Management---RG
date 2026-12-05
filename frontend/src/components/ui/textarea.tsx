"use client";

import * as React from "react";
import { cn } from "@/lib/cn";

export interface TextareaProps
  extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  helperText?: string;
  error?: string;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, label, helperText, error, id, rows = 3, ...props }, ref) => {
    const generatedId = React.useId();
    const textareaId = id ?? generatedId;

    return (
      <div className="flex flex-col gap-1.5">
        {label ? (
          <label
            htmlFor={textareaId}
            className="text-small font-medium text-text-primary"
          >
            {label}
          </label>
        ) : null}
        <textarea
          ref={ref}
          id={textareaId}
          rows={rows}
          aria-invalid={Boolean(error) || undefined}
          className={cn(
            "w-full rounded-[var(--radius-sm)] border bg-bg-surface px-3 py-2 text-sm text-text-primary placeholder:text-text-muted transition-colors duration-150 focus:border-accent-primary focus:outline-none disabled:cursor-not-allowed disabled:bg-bg-secondary disabled:opacity-60",
            error ? "border-expense" : "border-border-default hover:border-border-strong",
            className,
          )}
          {...props}
        />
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

Textarea.displayName = "Textarea";
