import { cn } from "@/lib/cn";

export interface ResponsiveGridProps {
  children: React.ReactNode;
  cols?: 1 | 2 | 3 | 4;
  className?: string;
}

const colClasses: Record<1 | 2 | 3 | 4, string> = {
  1: "grid-cols-1",
  2: "grid-cols-1 md:grid-cols-2",
  3: "grid-cols-1 md:grid-cols-2 xl:grid-cols-3",
  4: "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4",
};

export function ResponsiveGrid({
  children,
  cols = 4,
  className,
}: ResponsiveGridProps) {
  return (
    <div className={cn("grid gap-4 sm:gap-5", colClasses[cols], className)}>
      {children}
    </div>
  );
}
