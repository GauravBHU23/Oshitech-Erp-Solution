import { redirect } from "next/navigation";

export default async function StreAdmitCardPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  redirect(`/stre/admit-card#token=${encodeURIComponent(token)}`);
}
