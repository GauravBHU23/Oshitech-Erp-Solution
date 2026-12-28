import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Web Team | Oshitech Education ERP",
  description: "Meet the team that designs, develops and maintains Oshitech Education ERP.",
};

export default function WebTeamLayout({ children }: { children: React.ReactNode }) {
  return children;
}
