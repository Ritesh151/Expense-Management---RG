"use client";

import dynamic from "next/dynamic";
import { Skeleton } from "@/components/feedback/skeleton";

export const LazyIncomeExpenseBarChart = dynamic(
  () =>
    import("@/components/charts/chart-primitives").then(
      (mod) => mod.IncomeExpenseBarChart,
    ),
  {
    ssr: false,
    loading: () => <Skeleton variant="card" className="h-[260px]" />,
  },
);

export const LazySpendingTrendAreaChart = dynamic(
  () =>
    import("@/components/charts/chart-primitives").then(
      (mod) => mod.SpendingTrendAreaChart,
    ),
  {
    ssr: false,
    loading: () => <Skeleton variant="card" className="h-[260px]" />,
  },
);

export const LazySavingsLineChart = dynamic(
  () =>
    import("@/components/charts/chart-primitives").then(
      (mod) => mod.SavingsLineChart,
    ),
  {
    ssr: false,
    loading: () => <Skeleton variant="card" className="h-[240px]" />,
  },
);

export const LazyCategoryDonutChart = dynamic(
  () =>
    import("@/components/charts/chart-primitives").then(
      (mod) => mod.CategoryDonutChart,
    ),
  {
    ssr: false,
    loading: () => <Skeleton variant="card" className="h-[260px]" />,
  },
);
