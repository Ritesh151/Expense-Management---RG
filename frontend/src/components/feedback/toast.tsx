"use client";

import { motion } from "motion/react";
import { AlertCircle, CheckCircle2, Info, X, AlertTriangle } from "lucide-react";
import { toastVariants } from "@/lib/motion";
import { IconButton } from "@/components/ui/icon-button";
import { cn } from "@/lib/cn";

export type ToastVariant = "success" | "error" | "warning" | "info";

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  variant?: ToastVariant;
}

const iconMap: Record<ToastVariant, React.ReactNode> = {
  success: <CheckCircle2 className="h-4 w-4 text-income" aria-hidden="true" />,
  error: <AlertCircle className="h-4 w-4 text-expense" aria-hidden="true" />,
  warning: <AlertTriangle className="h-4 w-4 text-warning" aria-hidden="true" />,
  info: <Info className="h-4 w-4 text-info" aria-hidden="true" />,
};

export function Toast({
  toast,
  onDismiss,
}: {
  toast: ToastItem;
  onDismiss: (id: string) => void;
}) {
  const variant = toast.variant ?? "info";

  return (
    <motion.div
      layout
      variants={toastVariants}
      initial="hidden"
      animate="visible"
      exit="exit"
      role="status"
      aria-live="polite"
      className={cn(
        "pointer-events-auto flex w-80 max-w-[calc(100vw-2rem)] items-start gap-3 rounded-[var(--radius-md)] border border-border-default bg-bg-surface p-3.5 shadow-[var(--shadow-md)]",
      )}
    >
      <span className="mt-0.5 shrink-0">{iconMap[variant]}</span>
      <div className="min-w-0 flex-1">
        <p className="text-small font-medium text-text-primary">{toast.title}</p>
        {toast.description ? (
          <p className="mt-0.5 text-caption text-text-secondary">
            {toast.description}
          </p>
        ) : null}
      </div>
      <IconButton
        aria-label="Dismiss notification"
        size="sm"
        onClick={() => onDismiss(toast.id)}
      >
        <X className="h-3.5 w-3.5" aria-hidden="true" />
      </IconButton>
    </motion.div>
  );
}
