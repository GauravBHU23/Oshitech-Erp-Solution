"use client";
import { useParams } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { navFor } from "@/lib/nav";
import { resources } from "@/lib/resources";
import ResourcePage from "@/components/ResourcePage";
import PortalDeadEnd from "@/components/PortalDeadEnd";

export default function ManagePage() {
  const { resource: resourceKey } = useParams<{ resource: string }>();
  const { user } = useAuth();
  const resource = resources[resourceKey];
  if (!resource)
    return <PortalDeadEnd icon="lock" title="Page not found" message="This page doesn't exist. It may have moved, or the link may be incorrect." />;
  if (!user) return null;
  // UI level check (asli enforcement backend karta hai)
  if (user.role !== "super_admin" && !navFor(user.role).some((i) => i.href === `/manage/${resource.key}`))
    return <PortalDeadEnd icon="shield" title="You don't have access to this page" message="Your account role doesn't include this section. If you think this is a mistake, contact your school admin." />;
  return <ResourcePage key={resource.key} resource={resource} />;
}
