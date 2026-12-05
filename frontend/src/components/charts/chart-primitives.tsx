"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatCurrency } from "@/lib/format";
import type { DemoCashFlowPoint, DemoCategorySlice } from "@/types/dashboard";

const AXIS_TICK_STYLE = {
  fill: "#777970",
  fontSize: 12,
};

const TOOLTIP_STYLE = {
  backgroundColor: "#FFFFFF",
  borderColor: "#EAE8E1",
  borderRadius: "10px",
  boxShadow: "0 4px 16px rgba(36, 39, 34, 0.08)",
  fontSize: "12px",
  color: "#242722",
};

function currencyTick(value: number): string {
  if (Math.abs(value) >= 1000) {
    return `$${(value / 1000).toFixed(1)}k`;
  }
  return `$${value}`;
}

export function IncomeExpenseBarChart({
  data,
  height = 260,
}: {
  data: DemoCashFlowPoint[];
  height?: number;
}) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} barGap={6}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EAE8E1" />
          <XAxis
            dataKey="month"
            axisLine={false}
            tickLine={false}
            tick={AXIS_TICK_STYLE}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tick={AXIS_TICK_STYLE}
            tickFormatter={currencyTick}
            width={48}
          />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => formatCurrency(Number(val ?? 0))}
          />
          <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <Bar
            dataKey="income"
            name="Income"
            fill="#548466"
            radius={[6, 6, 0, 0]}
            maxBarSize={28}
            animationDuration={650}
          />
          <Bar
            dataKey="expenses"
            name="Expenses"
            fill="#B96B65"
            radius={[6, 6, 0, 0]}
            maxBarSize={28}
            animationDuration={650}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SpendingTrendAreaChart({
  data,
  height = 260,
}: {
  data: DemoCashFlowPoint[];
  height?: number;
}) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id="expenseAreaFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#B96B65" stopOpacity={0.22} />
              <stop offset="95%" stopColor="#B96B65" stopOpacity={0.01} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EAE8E1" />
          <XAxis
            dataKey="month"
            axisLine={false}
            tickLine={false}
            tick={AXIS_TICK_STYLE}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tick={AXIS_TICK_STYLE}
            tickFormatter={currencyTick}
            width={48}
          />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => formatCurrency(Number(val ?? 0))}
          />
          <Area
            type="monotone"
            dataKey="expenses"
            name="Monthly Spending"
            stroke="#B96B65"
            strokeWidth={2}
            fill="url(#expenseAreaFill)"
            animationDuration={700}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SavingsLineChart({
  data,
  height = 240,
}: {
  data: DemoCashFlowPoint[];
  height?: number;
}) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EAE8E1" />
          <XAxis
            dataKey="month"
            axisLine={false}
            tickLine={false}
            tick={AXIS_TICK_STYLE}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tick={AXIS_TICK_STYLE}
            tickFormatter={currencyTick}
            width={48}
          />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => formatCurrency(Number(val ?? 0))}
          />
          <Line
            type="monotone"
            dataKey="savings"
            name="Net Savings"
            stroke="#577A62"
            strokeWidth={2.5}
            dot={{ r: 3.5, fill: "#577A62" }}
            activeDot={{ r: 5 }}
            animationDuration={700}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CategoryDonutChart({
  data,
  height = 260,
}: {
  data: DemoCategorySlice[];
  height?: number;
}) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="46%"
            innerRadius={56}
            outerRadius={84}
            paddingAngle={3}
            animationDuration={650}
          >
            {data.map((slice) => (
              <Cell key={slice.name} fill={slice.color} stroke="#FFFFFF" strokeWidth={2} />
            ))}
          </Pie>
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(val) => formatCurrency(Number(val ?? 0))}
          />
          <Legend wrapperStyle={{ fontSize: "12px" }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
