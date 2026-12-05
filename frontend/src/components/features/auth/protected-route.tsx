"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { LoadingIndicator } from "@/components/feedback/loading-indicator";
import { useAuth } from "@/hooks/use-auth";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  React.useEffect(() => {
    if (!isLoading && !user) {
      router.replace("/login");
    }
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg-main">
        <LoadingIndicator label="Verifying session..." size="md" />
      </div>
    );
  }

  return <>{children}</>;
}
