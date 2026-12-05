"use client";

import * as React from "react";
import { motion } from "motion/react";
import { ChevronLeft, ChevronRight, Wallet } from "lucide-react";
import { APP_NAV_ITEMS, type NavItem } from "@/constants/navigation";
import { Avatar } from "@/components/ui/avatar";
import { IconButton } from "@/components/ui/icon-button";
import { useI18n } from "@/hooks/use-i18n";
import { SPRING_SNAPPY } from "@/lib/motion";
import { cn } from "@/lib/cn";

export interface AppSidebarProps {
  activeNavId: string;
  onSelectNav: (item: NavItem) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  userName?: string;
  userRole?: string;
}

export function SidebarNavList({
  activeNavId,
  onSelectNav,
  collapsed = false,
}: {
  activeNavId: string;
  onSelectNav: (item: NavItem) => void;
  collapsed?: boolean;
}) {
  const { t } = useI18n();
  const mainItems = APP_NAV_ITEMS.filter((i) => i.section === "main");
  const systemItems = APP_NAV_ITEMS.filter((i) => i.section === "system");

  const renderItem = (item: NavItem) => {
    const Icon = item.icon;
    const isActive = activeNavId === item.id;
    const label = t(item.titleKey);

    return (
      <li key={item.id}>
        <button
          type="button"
          onClick={() => onSelectNav(item)}
          aria-current={isActive ? "page" : undefined}
          title={collapsed ? label : undefined}
          className={cn(
            "relative flex w-full items-center gap-3 rounded-[var(--radius-sm)] px-3 py-2.5 text-small font-medium transition-colors duration-150",
            isActive
              ? "text-accent-primary"
              : "text-text-secondary hover:bg-bg-secondary/70 hover:text-text-primary",
            collapsed ? "justify-center px-2" : "",
          )}
        >
          {isActive ? (
            <motion.span
              layoutId="sidebar-active-pill"
              transition={SPRING_SNAPPY}
              aria-hidden="true"
              className="absolute inset-0 rounded-[var(--radius-sm)] bg-accent-soft-green"
            />
          ) : null}
          <Icon className="relative z-10 h-4 w-4 shrink-0" aria-hidden="true" />
          {!collapsed ? (
            <span className="relative z-10 truncate">{label}</span>
          ) : (
            <span className="sr-only">{label}</span>
          )}
        </button>
      </li>
    );
  };

  return (
    <nav aria-label="Primary navigation" className="flex flex-1 flex-col justify-between gap-6">
      <ul className="flex flex-col gap-1">{mainItems.map(renderItem)}</ul>
      <ul className="flex flex-col gap-1 border-t border-border-default pt-3">
        {systemItems.map(renderItem)}
      </ul>
    </nav>
  );
}

export function AppSidebar({
  activeNavId,
  onSelectNav,
  collapsed,
  onToggleCollapse,
  userName = "Alex Morgan",
  userRole = "Personal",
}: AppSidebarProps) {
  const { t } = useI18n();
  return (
    <aside
      aria-label="Application sidebar"
      className={cn(
        "hidden shrink-0 flex-col border-r border-border-default bg-bg-surface transition-[width] duration-200 ease-out lg:flex",
        collapsed ? "w-[74px]" : "w-[248px]",
      )}
    >
      {/* Brand Header */}
      <div
        className={cn(
          "flex h-16 items-center border-b border-border-default px-4",
          collapsed ? "justify-center" : "justify-between",
        )}
      >
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-sm)] bg-accent-primary text-white shadow-xs">
            <Wallet className="h-4 w-4" aria-hidden="true" />
          </div>
          {!collapsed ? (
            <div className="min-w-0">
              <p className="truncate text-small font-semibold text-text-primary">
                {t("common.appName")}
              </p>
              <p className="truncate text-[11px] text-text-muted">
                Personal Finance
              </p>
            </div>
          ) : null}
        </div>

        {!collapsed ? (
          <IconButton
            aria-label="Collapse sidebar"
            aria-expanded={!collapsed}
            size="sm"
            onClick={onToggleCollapse}
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </IconButton>
        ) : null}
      </div>

      {collapsed ? (
        <div className="flex justify-center border-b border-border-default py-2">
          <IconButton
            aria-label="Expand sidebar"
            aria-expanded={!collapsed}
            size="sm"
            onClick={onToggleCollapse}
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </IconButton>
        </div>
      ) : null}

      {/* Navigation */}
      <div className="flex flex-1 flex-col overflow-y-auto px-3 py-4">
        <SidebarNavList
          activeNavId={activeNavId}
          onSelectNav={onSelectNav}
          collapsed={collapsed}
        />
      </div>

      {/* User Profile Footer */}
      <div className="border-t border-border-default p-3">
        <div
          className={cn(
            "flex items-center gap-3 rounded-[var(--radius-sm)] p-1.5",
            collapsed ? "justify-center" : "",
          )}
        >
          <Avatar name={userName} size="sm" />
          {!collapsed ? (
            <div className="min-w-0 flex-1">
              <p className="truncate text-small font-medium text-text-primary">
                {userName}
              </p>
              <p className="truncate text-caption text-text-muted">
                {userRole}
              </p>
            </div>
          ) : null}
        </div>
      </div>
    </aside>
  );
}
