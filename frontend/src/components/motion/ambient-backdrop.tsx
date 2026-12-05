import { cn } from "@/lib/cn";

export function AmbientBackdrop({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "pointer-events-none fixed inset-x-0 top-0 z-0 h-80 overflow-hidden",
        className,
      )}
    >
      <div
        className="animate-ambient-drift mx-auto h-72 w-[min(92vw,56rem)] -translate-y-24 rounded-full opacity-45 blur-3xl"
        style={{
          background:
            "radial-gradient(circle at 35% 40%, rgba(87, 122, 98, 0.16), rgba(198, 154, 80, 0.08) 55%, transparent 80%)",
        }}
      />
    </div>
  );
}
