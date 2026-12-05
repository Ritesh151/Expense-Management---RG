export default function Loading() {
  return (
    <div
      className="flex flex-1 flex-col items-center justify-center bg-background px-6"
      role="status"
      aria-live="polite"
      aria-label="Loading Expense Manager"
    >
      <div className="flex flex-col items-center gap-4">
        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-accent-ink text-sm font-semibold text-white shadow-sm">
          EM
        </div>
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 animate-pulse rounded-full bg-accent-teal" />
          <p className="text-sm font-medium text-foreground-secondary">
            Loading Expense Manager...
          </p>
        </div>
      </div>
    </div>
  );
}
