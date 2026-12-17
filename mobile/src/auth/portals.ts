/** Each mobile dashboard has a matching login role. */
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
  { slug: "accountant", title: "Accountant Login", role: "accountant", emailPlaceholder: "accountant@school.com", requiresAuthenticatorCode: false },
  { slug: "exam-controller", title: "Exam Controller Login", role: "exam_controller", emailPlaceholder: "exams@school.com", requiresAuthenticatorCode: false },
  { slug: "school-admin", title: "School Admin Login", role: "school_admin", emailPlaceholder: "admin@school.com", requiresAuthenticatorCode: true },
  { slug: "super-admin", title: "Super Admin Login", role: "super_admin", emailPlaceholder: "admin@admin.com", requiresAuthenticatorCode: true },
  { slug: "stre-admin", title: "Upcoming Exam Admin Login", role: "stre_admin", emailPlaceholder: "exam@stre.com", requiresAuthenticatorCode: false },
];

export function portalBySlug(slug: string): PortalInfo | undefined {
  return PORTALS.find((portal) => portal.slug === slug);
}
