import type {
  DemoBudget,
  DemoCashFlowPoint,
  DemoCategorySlice,
  DemoTransaction,
} from "@/types/dashboard";

/**
 * Deterministic demonstration data for Phase 3 UI/UX & Motion preview.
 * Not connected to any backend or database.
 */
export const DEMO_SUMMARY_STATS = {
  totalBalance: 24850.4,
  monthlyIncome: 6850.0,
  monthlyExpenses: 3920.6,
  monthlySavings: 2929.4,
} as const;

export const DEMO_CASH_FLOW: DemoCashFlowPoint[] = [
  { month: "Jul", income: 6200, expenses: 3840, savings: 2360 },
  { month: "Aug", income: 6450, expenses: 4120, savings: 2330 },
  { month: "Sep", income: 6300, expenses: 3690, savings: 2610 },
  { month: "Oct", income: 6700, expenses: 4050, savings: 2650 },
  { month: "Nov", income: 6600, expenses: 3780, savings: 2820 },
  { month: "Dec", income: 6850, expenses: 3920.6, savings: 2929.4 },
];

export const DEMO_CATEGORY_DISTRIBUTION: DemoCategorySlice[] = [
  { name: "Housing", value: 1650, color: "#577A62" },
  { name: "Groceries", value: 780, color: "#718BA8" },
  { name: "Dining", value: 490, color: "#C69A50" },
  { name: "Transport", value: 420, color: "#B96B65" },
  { name: "Utilities", value: 580.6, color: "#A3A49D" },
];

export const DEMO_BUDGETS: DemoBudget[] = [
  { id: "b1", category: "Groceries", spent: 780, limit: 900 },
  { id: "b2", category: "Dining Out", spent: 490, limit: 550 },
  { id: "b3", category: "Transport", spent: 420, limit: 400 },
  { id: "b4", category: "Utilities", spent: 580.6, limit: 800 },
];

export const DEMO_TRANSACTIONS: DemoTransaction[] = [
  {
    id: "tx-1",
    title: "Monthly Salary Deposit",
    accountName: "Primary Checking",
    category: "Salary",
    categoryTone: "income",
    date: "2026-12-01",
    amount: 5600.0,
    type: "income",
  },
  {
    id: "tx-2",
    title: "Whole Foods Market",
    accountName: "Everyday Card",
    category: "Groceries",
    categoryTone: "info",
    date: "2026-12-03",
    amount: 142.8,
    type: "expense",
  },
  {
    id: "tx-3",
    title: "Design Retainer Payout",
    accountName: "Business Savings",
    category: "Freelance",
    categoryTone: "accent",
    date: "2026-12-04",
    amount: 1250.0,
    type: "income",
  },
  {
    id: "tx-4",
    title: "City Electric & Fiber",
    accountName: "Primary Checking",
    category: "Utilities",
    categoryTone: "neutral",
    date: "2026-12-04",
    amount: 168.5,
    type: "expense",
  },
  {
    id: "tx-5",
    title: "Corner Roasters Coffee",
    accountName: "Cash Wallet",
    category: "Dining Out",
    categoryTone: "warning",
    date: "2026-12-05",
    amount: 18.4,
    type: "expense",
  },
];
