"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading || !user) return;
    router.replace("/organizations");
  }, [user, loading, router]);

  return (
    <div className="flex h-screen items-center justify-center text-muted-foreground text-sm">
      Loading CrawlScope…
    </div>
  );
}
