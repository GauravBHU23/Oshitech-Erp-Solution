"use client";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import TeacherDirectory from "@/components/TeacherDirectory";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

export default function TeachersPage() {
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <TeacherDirectory />

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
