import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center px-6 py-16">
      <div className="w-full max-w-md rounded-2xl border border-border-subtle bg-surface p-8 text-center shadow-[0_1px_2px_rgba(24,24,27,0.04)]">
        <p className="font-mono text-xs font-medium uppercase tracking-wider text-foreground-muted">
          404
        </p>
        <h1 className="mt-2 text-xl font-semibold text-foreground">
          Page not found
        </h1>
        <p className="mt-2 text-sm text-foreground-secondary">
          The page you are looking for does not exist or has been moved.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex h-10 items-center justify-center rounded-lg bg-accent-ink px-5 text-sm font-medium text-white transition-colors hover:bg-zinc-800"
        >
          Back to home
        </Link>
      </div>
    </main>
  );
}
