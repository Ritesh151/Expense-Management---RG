import Link from "next/link";
import { Wallet } from "lucide-react";
import { AmbientBackdrop } from "@/components/motion/ambient-backdrop";
import { PageTransition } from "@/components/motion/page-transition";

export function AuthCardShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center bg-bg-main px-4 py-12">
      <AmbientBackdrop />
      <PageTransition className="relative z-10 w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <Link
            href="/"
            className="mb-3 flex h-11 w-11 items-center justify-center rounded-[var(--radius-md)] bg-accent-primary text-white shadow-sm transition-transform hover:scale-105"
            aria-label="Expense Manager Home"
          >
            <Wallet className="h-5 w-5" aria-hidden="true" />
          </Link>
          <p className="text-caption uppercase tracking-wider text-text-muted">
            Expense Manager
          </p>
          <h1 className="text-h1 mt-1 text-text-primary">{title}</h1>
          <p className="mt-1 text-small text-text-secondary">{subtitle}</p>
        </div>

        <div className="rounded-[var(--radius-lg)] border border-border-default bg-bg-surface p-6 shadow-[var(--shadow-sm)] sm:p-8">
          {children}
        </div>

        {footer ? (
          <div className="mt-5 text-center text-small text-text-secondary">
            {footer}
          </div>
        ) : null}
      </PageTransition>
    </div>
  );
}
