/** Mirrors frontend/src/lib/portals.ts — one role per portal. Mobile ships
 * Student/Parent/Teacher/Admin portals first (per the approved scope). */
export interface PortalInfo {
  slug: string;
  title: string;
  role: string;
  emailPlaceholder: string;
  requiresAuthenticatorCode: boolean;
}

export const PORTALS: PortalInfo[] = [
  { slug: "student", title: "Student Login", role: "student", emailPlaceholder: "student@student.com", requiresAuthenticatorCode: false },
  { slug: "parent", title: "Parent Login", role: "parent", emailPlaceholder: "parent@example.com", requiresAuthenticatorCode: false },
  { slug: "teacher", title: "Teacher Login", role: "teacher", emailPlaceholder: "teacher@teacher.com", requiresAuthenticatorCode: false },
  { slug: "school-admin", title: "School Admin Login", role: "school_admin", emailPlaceholder: "admin@school.com", requiresAuthenticatorCode: true },
  { slug: "super-admin", title: "Super Admin Login", role: "super_admin", emailPlaceholder: "admin@admin.com", requiresAuthenticatorCode: true },
];

export function portalBySlug(slug: string): PortalInfo | undefined {
  return PORTALS.find((portal) => portal.slug === slug);
}
