"use client";
import Link from "next/link";
import type { ComponentProps } from "react";
import { isStreLinkVisible, useStreVisibility } from "@/lib/streVisibility";

/** A link to Admit card / Result / Candidate portal that disappears while the exam cell has it switched off. */
export default function StreGatedLink(props: ComponentProps<typeof Link> & { href: string }) {
  const visibility = useStreVisibility();
  if (!isStreLinkVisible(props.href, visibility)) return null;
  return <Link {...props} />;
}
