import { notFound } from "next/navigation";
import RegistrationForm from "@/components/RegistrationForm";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";

export default async function RegisterPortalPage({ params }: { params: Promise<{ role: string }> }) {
  const { role } = await params;
  if (role !== "student" && role !== "teacher") notFound();
  return (
    <>
      <div className="contents no-print"><SiteHeader /></div>
      <RegistrationForm portal={role} />
      <div className="no-print"><MarketingFooter /></div>
    </>
  );
}
