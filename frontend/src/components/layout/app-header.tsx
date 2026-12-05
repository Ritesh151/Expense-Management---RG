"use client";

import * as React from "react";
import Link from "next/link";
import {
  Bell,
  ChevronRight,
  LogOut,
  Menu,
  Search,
  ShieldCheck,
  User,
} from "lucide-react";
import { Avatar } from "@/components/ui/avatar";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { LanguageSelector } from "@/components/ui/language-selector";
import { useI18n } from "@/hooks/use-i18n";
import { useToast } from "@/hooks/use-toast";

export interface AppHeaderProps {
  pageTitle: string;
  breadcrumb?: string;
  userName?: string;
  userRole?: string;
  onOpenMobileMenu: () => void;
  onLogout?: () => void;
}

export function AppHeader({
  pageTitle,
  breadcrumb = "Workspace",
  userName = "Alex Morgan",
  userRole = "USER",
  onOpenMobileMenu,
  onLogout,
}: AppHeaderProps) {
  const [profileOpen, setProfileOpen] = React.useState(false);
  const [searchQuery, setSearchQuery] = React.useState("");
  const menuRef = React.useRef<HTMLDivElement>(null);
  const { pushToast } = useToast();
  const { t } = useI18n();

  React.useEffect(() => {
    if (!profileOpen) return;
    const handleOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setProfileOpen(false);
      }
    };
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setProfileOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [profileOpen]);

  const firstName = userName.trim().split(/\s+/)[0] ?? userName;

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-border-default bg-bg-surface/90 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <IconButton
          aria-label={t("nav.openMenu")}
          className="lg:hidden"
          onClick={onOpenMobileMenu}
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </IconButton>

        <div className="min-w-0">
          <nav
            aria-label="Breadcrumb"
            className="hidden items-center gap-1 text-caption text-text-muted sm:flex"
          >
            <span>{breadcrumb}</span>
            <ChevronRight className="h-3 w-3" aria-hidden="true" />
            <span className="text-text-secondary">{pageTitle}</span>
          </nav>
          <p className="truncate text-small font-semibold text-text-primary sm:text-base">
            {pageTitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <div className="hidden w-56 md:block lg:w-64">
          <Input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t("nav.searchWorkspace")}
            aria-label={t("nav.searchWorkspace")}
            leftElement={<Search className="h-4 w-4" aria-hidden="true" />}
            className="h-9 bg-bg-ivory"
          />
        </div>

        <LanguageSelector />

        <IconButton
          aria-label={t("nav.notifications")}
          variant="secondary"
          size="sm"
          className="relative h-9 w-9"
          onClick={() =>
            pushToast({
              title: t("nav.notifications"),
              description: t("nav.notificationsHint"),
              variant: "info",
            })
          }
        >
          <Bell className="h-4 w-4" aria-hidden="true" />
          <span
            aria-hidden="true"
            className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-accent-primary"
          />
        </IconButton>

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            aria-label={t("nav.openProfileMenu")}
            aria-expanded={profileOpen}
            aria-haspopup="menu"
            onClick={() => setProfileOpen((prev) => !prev)}
            className="flex items-center gap-2 rounded-full border border-border-default bg-bg-ivory p-1 pr-2.5 transition-colors hover:border-border-strong"
          >
            <Avatar name={userName} size="sm" />
            <span className="hidden text-caption font-medium text-text-primary sm:inline">
              {firstName}
            </span>
          </button>

          {profileOpen ? (
            <div
              role="menu"
              aria-label="Profile menu"
              className="absolute right-0 mt-2 w-52 rounded-[var(--radius-md)] border border-border-default bg-bg-surface p-1.5 shadow-[var(--shadow-md)]"
            >
              <div className="border-b border-border-default px-2.5 py-2">
                <p className="truncate text-small font-medium text-text-primary">
                  {userName}
                </p>
                <p className="text-caption text-text-muted">{userRole}</p>
              </div>
              <Link
                href="/profile"
                role="menuitem"
                onClick={() => setProfileOpen(false)}
                className="mt-1 flex w-full items-center gap-2 rounded-[var(--radius-sm)] px-2.5 py-2 text-small text-text-secondary hover:bg-bg-secondary hover:text-text-primary"
              >
                <User className="h-4 w-4" aria-hidden="true" />
                <span>{t("nav.profile")}</span>
              </Link>
              <Link
                href="/security/sessions"
                role="menuitem"
                onClick={() => setProfileOpen(false)}
                className="flex w-full items-center gap-2 rounded-[var(--radius-sm)] px-2.5 py-2 text-small text-text-secondary hover:bg-bg-secondary hover:text-text-primary"
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                <span>{t("nav.sessions")}</span>
              </Link>
              {onLogout ? (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setProfileOpen(false);
                    onLogout();
                  }}
                  className="mt-1 flex w-full items-center gap-2 border-t border-border-default px-2.5 py-2 pt-2 text-small text-expense hover:bg-expense-bg"
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  <span>{t("nav.signOut")}</span>
                </button>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>
    </header>
  );
}
