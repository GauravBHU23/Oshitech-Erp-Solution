import type { Metadata, Viewport } from "next";
import { AuthProvider } from "@/lib/auth";
import FormValidationGuard from "@/components/FormValidationGuard";
import { PwaRegister } from "@/components/PwaInstall";
import HindiTranslationLayer from "@/components/HindiTranslationLayer";
import Toaster from "@/components/Toaster";
import GoogleAnalytics from "@/components/GoogleAnalytics";
import "./globals.css";

export const metadata: Metadata = {
  title: "Oshitech Education ERP | One connected school workspace",
  description: "Manage academics, teachers, students, attendance, ID cards and examinations in one connected, role based education ERP.",
  applicationName: "Oshitech ERP",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, title: "Oshitech ERP", statusBarStyle: "default" },
  icons: {
    icon: [{ url: "/icons/favicon-32.png", sizes: "32x32", type: "image/png" }, { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    apple: [{ url: "/icons/apple-touch-icon.png", sizes: "180x180" }],
  },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#4f46e5",
};

// Apply preferences before first paint to avoid a flash when reopening the app.
const THEME_SCRIPT = `(function(){
  // A refresh always opens the page at the top, not at the old scroll position (often the footer).
  try { if ("scrollRestoration" in history) history.scrollRestoration = "manual"; } catch (e) {}
  var root=document.documentElement;
  root.dataset.theme="light";
  try {
    if(localStorage.getItem("oshitech:theme")==="dark") root.dataset.theme="dark";
    if(localStorage.getItem("oshitech:language")==="hi") root.lang="hi";
  } catch(e) {}
  window.addEventListener("storage",function(event){
    if(event.key!=="oshitech:theme") return;
    root.dataset.theme=event.newValue==="dark"?"dark":"light";
    window.dispatchEvent(new Event("oshitech:theme-change"));
  });
})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <AuthProvider><FormValidationGuard /><PwaRegister /><HindiTranslationLayer />{children}<Toaster /><GoogleAnalytics /></AuthProvider>
      </body>
    </html>
  );
}
