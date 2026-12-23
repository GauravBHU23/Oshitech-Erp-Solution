import type { Role } from "./types";

export interface PortalInfo {
  slug: string;
  title: string;
  subtitle: string;
  emailPlaceholder: string;
  icon: string;
  roles: Role[];
  tone: string;
  photo: string;
}

export const PORTALS: PortalInfo[] = [
  { slug: "accounts", title: "Accounts Portal", subtitle: "Record fees and download collection reports", emailPlaceholder: "accounts@school.com", icon: "wallet", roles: ["accountant"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/school-admin.jpg" },
  { slug: "school-admin", title: "School Admin Portal", subtitle: "Manage your school's setup, people and academics", emailPlaceholder: "admin@school.com", icon: "settings", roles: ["school_admin"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/school-admin.jpg" },
  { slug: "super-admin", title: "Super Admin Portal", subtitle: "Manage school workspaces and platform activity", emailPlaceholder: "admin@admin.com", icon: "shield", roles: ["super_admin"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/super-admin.jpg" },
  { slug: "teacher", title: "Teacher Portal", subtitle: "Your classes, students and marks entry", emailPlaceholder: "teacher@teacher.com", icon: "teacher", roles: ["teacher"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/teacher.jpg" },
  { slug: "student", title: "Student Portal", subtitle: "Your profile, exams, admit cards and results", emailPlaceholder: "student@student.com", icon: "student", roles: ["student"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/student.jpg" },
  { slug: "parent", title: "Parent Portal", subtitle: "Linked children’s school, attendance, fee and exam information", emailPlaceholder: "parent@example.com", icon: "users", roles: ["parent"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/parent-family.png" },
  { slug: "stre-admin", title: "STRE Exam Portal", subtitle: "STRE talent exam registrations, payments and admit cards", emailPlaceholder: "exam@stre.com", icon: "award", roles: ["stre_admin"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/stre-admin.jpg" },
  { slug: "exam-controller", title: "Exam Controller Portal", subtitle: "Exam schedules, admit cards and results", emailPlaceholder: "examcontroller@examcontroller.com", icon: "ticket", roles: ["exam_controller"], tone: "bg-indigo-50 text-indigo-600", photo: "/images/portals/exam-controller.jpg" },
];

export const portalBySlug = (slug: string) =>
  PORTALS.find((portal) => portal.slug === slug) ??
  (slug === "admin" ? PORTALS.find((portal) => portal.slug === "school-admin") : undefined);
