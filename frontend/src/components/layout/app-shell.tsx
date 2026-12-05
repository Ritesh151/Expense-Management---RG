"use client";

import * as React from "react";
import { usePathname, useRouter } from "next/navigation";
import { AmbientBackdrop } from "@/components/motion/ambient-backdrop";
import { Drawer } from "@/components/feedback/drawer";
import { AppHeader } from "@/components/layout/app-header";
import { AppSidebar, SidebarNavList } from "@/components/layout/app-sidebar";
import { APP_NAV_ITEMS, type NavItem } from "@/constants/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useI18n } from "@/hooks/use-i18n";
import { useToast } from "@/hooks/use-toast";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const { pushToast } = useToast();
  const { t } = useI18n();

  const [sidebarCollapsed, setSidebarCollapsed] = React.useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = React.useState(false);

  const activeItem =
    APP_NAV_ITEMS.find(
      (item) => pathname === item.href || pathname.startsWith(`${item.href}/`),
    ) ?? APP_NAV_ITEMS[0];

  const handleSelectNav = (item: NavItem) => {
    setMobileDrawerOpen(false);
    if (item.href.startsWith("/")) {
      router.push(item.href);
      return;
    }
    pushToast({
      title: `${item.label} Preview`,
      description:
        "This financial module will be connected in upcoming phases.",
      variant: "info",
    });
  };

  const handleLogout = async () => {
    await logout();
    pushToast({
      title: t("nav.signedOutTitle"),
      description: t("nav.signedOutDescription"),
      variant: "info",
    });
    router.push("/login");
  };

  return (
    <div className="relative flex min-h-screen w-full bg-bg-main text-text-primary">
      <AmbientBackdrop />

      <AppSidebar
        activeNavId={activeItem?.id ?? "overview"}
        onSelectNav={handleSelectNav}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        userName={user?.full_name ?? "Alex Morgan"}
        userRole={user?.role ?? "USER"}
      />

      <Drawer
        open={mobileDrawerOpen}
        onClose={() => setMobileDrawerOpen(false)}
        title={t("common.appName")}
      >
        <SidebarNavList
          activeNavId={activeItem?.id ?? "overview"}
          onSelectNav={handleSelectNav}
        />
      </Drawer>

      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <AppHeader
          pageTitle={activeItem ? t(activeItem.titleKey) : t("nav.overview")}
          breadcrumb={t("nav.workspace")}
          userName={user?.full_name ?? "Alex Morgan"}
          userRole={user?.role ?? "USER"}
          onOpenMobileMenu={() => setMobileDrawerOpen(true)}
          onLogout={() => void handleLogout()}
        />
        <main className="flex-1">{children}</main>
      </div>
    </div>
  );
}
