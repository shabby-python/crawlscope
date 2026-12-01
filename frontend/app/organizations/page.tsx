"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

// Organization/project pickers were removed: the app opens straight on Upload.
export default function RedirectHome() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/");
  }, [router]);
  return null;
}
