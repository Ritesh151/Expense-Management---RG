"use client";

import * as React from "react";
import { AnimatePresence, motion } from "motion/react";
import { X } from "lucide-react";
import { drawerVariants, modalBackdropVariants } from "@/lib/motion";
import { IconButton } from "@/components/ui/icon-button";
import { cn } from "@/lib/cn";

export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  className?: string;
}

export function Drawer({
  open,
  onClose,
  title,
  children,
  className,
}: DrawerProps) {
  const titleId = React.useId();

  React.useEffect(() => {
    if (!open) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open ? (
        <div className="fixed inset-0 z-50 flex">
          <motion.div
            variants={modalBackdropVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            onClick={onClose}
            aria-hidden="true"
            className="fixed inset-0 bg-text-primary/25 backdrop-blur-[2px]"
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            variants={drawerVariants}
            initial="hidden"
            animate="visible"
            exit="exit"
            className={cn(
              "relative z-10 flex h-full w-72 max-w-[85vw] flex-col border-r border-border-default bg-bg-surface p-5 shadow-[var(--shadow-lg)]",
              className,
            )}
          >
            <div className="flex items-center justify-between border-b border-border-default pb-4">
              <h2 id={titleId} className="text-h3 text-text-primary">
                {title}
              </h2>
              <IconButton
                aria-label="Close navigation drawer"
                size="sm"
                onClick={onClose}
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </IconButton>
            </div>
            <div className="mt-4 flex-1 overflow-y-auto">{children}</div>
          </motion.aside>
        </div>
      ) : null}
    </AnimatePresence>
  );
}
