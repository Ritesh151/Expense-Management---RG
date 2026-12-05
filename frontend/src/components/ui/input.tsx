"use client";

import * as React from "react";
import { cn } from "@/lib/cn";

export interface InputProps
  extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  helperText?: string;
  error?: string;
  leftElement?: React.ReactNode;
  rightElement?: React.ReactNode;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  (
    {
      className,
      label,
      helperText,
      error,
      leftElement,
      rightElement,
      id,
      ...props
    },
    ref,
  ) => {
    const generatedId = React.useId();
    const inputId = id ?? generatedId;
    const errorId = error ? `${inputId}-error` : undefined;
    const helperId = helperText && !error ? `${inputId}-helper` : undefined;

    return (
      <div className="flex flex-col gap-1.5">
        {label ? (
          <label
            htmlFor={inputId}
            className="text-small font-medium text-text-primary"
          >
            {label}
          </label>
        ) : null}
        <div className="relative flex items-center">
          {leftElement ? (
            <span className="pointer-events-none absolute left-3 text-text-muted">
              {leftElement}
            </span>
          ) : null}
          <input
            ref={ref}
            id={inputId}
            aria-invalid={Boolean(error) || undefined}
            aria-describedby={errorId ?? helperId}
            className={cn(
              "h-10 w-full rounded-[var(--radius-sm)] border bg-bg-surface px-3 text-sm text-text-primary placeholder:text-text-muted transition-colors duration-150 focus:border-accent-primary focus:outline-none disabled:cursor-not-allowed disabled:bg-bg-secondary disabled:opacity-60",
              error ? "border-expense" : "border-border-default hover:border-border-strong",
              leftElement ? "pl-9" : "",
              rightElement ? "pr-9" : "",
              className,
            )}
            {...props}
          />
          {rightElement ? (
            <span className="absolute right-3 text-text-muted">
              {rightElement}
            </span>
          ) : null}
        </div>
        {error ? (
          <p id={errorId} className="text-caption text-expense" role="alert">
            {error}
          </p>
        ) : helperText ? (
          <p id={helperId} className="text-caption text-text-secondary">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  },
);

Input.displayName = "Input";
