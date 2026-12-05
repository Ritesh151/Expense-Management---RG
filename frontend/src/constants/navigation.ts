import type { LucideIcon } from "lucide-react";
import {
  ArrowDownLeft,
  ArrowLeftRight,
  ArrowUpRight,
  BarChart3,
  CalendarClock,
  FileText,
  Landmark,
  LayoutDashboard,
  PieChart,
  ShieldCheck,
  Tags,
  User,
} from "lucide-react";
import type { TranslationKey } from "@/i18n";

export interface NavItem {
  id: string;
  label: string;
  titleKey: TranslationKey;
  href: string;
  icon: LucideIcon;
  section: "main" | "system";
}

export const APP_NAV_ITEMS: NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    titleKey: "nav.overview",
    href: "/dashboard",
    icon: LayoutDashboard,
    section: "main",
  },
  {
    id: "transactions",
    label: "Transactions",
    titleKey: "nav.transactions",
    href: "/transactions",
    icon: ArrowLeftRight,
    section: "main",
  },
  {
    id: "income",
    label: "Income",
    titleKey: "nav.income",
    href: "/income",
    icon: ArrowDownLeft,
    section: "main",
  },
  {
    id: "expenses",
    label: "Expenses",
    titleKey: "nav.expenses",
    href: "/expenses",
    icon: ArrowUpRight,
    section: "main",
  },
  {
    id: "budgets",
    label: "Budgets",
    titleKey: "nav.budgets",
    href: "/budgets",
    icon: PieChart,
    section: "main",
  },
  {
    id: "recurring",
    label: "Recurring",
    titleKey: "nav.recurring",
    href: "/recurring",
    icon: CalendarClock,
    section: "main",
  },
  {
    id: "categories",
    label: "Categories",
    titleKey: "nav.categories",
    href: "/categories",
    icon: Tags,
    section: "main",
  },
  {
    id: "accounts",
    label: "Accounts",
    titleKey: "nav.accounts",
    href: "/accounts",
    icon: Landmark,
    section: "main",
  },
  {
    id: "analytics",
    label: "Analytics",
    titleKey: "nav.analytics",
    href: "/analytics",
    icon: BarChart3,
    section: "main",
  },
  {
    id: "reports",
    label: "Reports",
    titleKey: "nav.reports",
    href: "/reports",
    icon: FileText,
    section: "main",
  },
  {
    id: "profile",
    label: "Profile",
    titleKey: "nav.profile",
    href: "/profile",
    icon: User,
    section: "system",
  },
  {
    id: "sessions",
    label: "Sessions",
    titleKey: "nav.sessions",
    href: "/security/sessions",
    icon: ShieldCheck,
    section: "system",
  },
];
