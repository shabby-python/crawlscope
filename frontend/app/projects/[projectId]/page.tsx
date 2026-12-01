"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";

// The project overview grid was removed: a project opens on its Upload tab.
export default function ProjectOverviewPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const router = useRouter();
  useEffect(() => {
    router.replace(`/projects/${projectId}/upload`);
  }, [projectId, router]);
  return null;
}
